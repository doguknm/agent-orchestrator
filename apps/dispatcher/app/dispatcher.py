import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.log_setup import log
from app.agent_routing import resolve_model, suggest_models_for_subtasks, ROUTING_TABLE, _normalize_role
from app.models import Job, Run, SSEEvent, AppSetting
from app.database import AsyncSessionLocal
from app.sse import sse_manager
from app.checkpoints import raise_checkpoint
from prompts.prompt_builder import build_prompt

FALLBACK_CHAIN = {
    "openai":       ["gemini", "anthropic"],
    "gemini":       ["openai", "anthropic"],
    "anthropic":    ["openai", "gemini"],
    "ollama":       ["openai"],
    "deepseek":     ["openai", "gemini"],
    "ollama-cloud": ["openai"],
}

LARGE_OUTPUT_ROLES = {"planner", "project_manager", "solution_designer", "database_architect"}

_TESTER_ROLES = frozenset({"unit_tester", "integration_tester"})
_PARSE_CHECKPOINT_EXCLUDED = frozenset({"planner", "project_manager", "token_inspector", "context_summarizer"})
STOPPABLE_ROLES = frozenset({
    "planner", "token_inspector", "database_architect",
    "backend_developer", "frontend_developer",
})

def _read_frontmatter_model(agent_path: str) -> str | None:
    import re
    try:
        text = open(agent_path, encoding="utf-8").read()
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
        if m:
            for line in m.group(1).splitlines():
                if line.strip().startswith("model:"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return None

async def _spawn_subtasks(subtask_list: dict, run_id: UUID, session: AsyncSession, run_id_str: str, run) -> None:
    subtasks = subtask_list.get("subtasks", [])
    if not subtasks:
        log.error(f"[PLANNER   ] run={run_id_str} planner returned no subtasks")
        return

    log.info(f"[PLANNER   ] run={run_id_str} creating {len(subtasks)} subtask job(s)")
    for st in subtasks:
        # manual mode: run.agent_models overrides; auto_route: use the model already confirmed by user
        # (which was stored as user_override before this call in /approve)
        user_override = None
        if run.agent_models:
            user_override = run.agent_models.get(_normalize_role(st["role"]))

        resolved = resolve_model(
            role=st["role"],
            complexity=st.get("complexity"),
            estimated_tokens=st.get("estimated_tokens"),
            user_override=user_override,
            preferred_provider=run.preferred_provider,
            frontmatter_default=st.get("model") or st.get("suggested_model"),
        )

        job = Job(
            run_id=run_id,
            index=st["index"],
            role=st["role"],
            model=resolved,
            description=st["description"],
            depends_on=st.get("depends_on", []),
            complexity=st.get("complexity"),
            estimated_tokens=st.get("estimated_tokens"),
            status="ready" if not st.get("depends_on") else "pending",
        )
        session.add(job)
        log.info(
            f"[PLANNER   ] run={run_id_str} job index={st['index']} "
            f"role={st['role']} model={resolved} depends_on={st.get('depends_on', [])}"
        )
    await session.commit()


async def _promote_ready_jobs(run_id: UUID, session: AsyncSession, run_id_str: str) -> None:
    result = await session.execute(select(Job).where(Job.run_id == run_id))
    all_jobs = result.scalars().all()
    completed_indexes = {j.index for j in all_jobs if j.status == "completed"}
    changed = 0
    for j in all_jobs:
        if j.status == "pending" and all(dep in completed_indexes for dep in j.depends_on):
            j.status = "ready"
            session.add(j)
            changed += 1
            log.info(f"[SCHEDULER ] run={run_id_str} job index={j.index} role={j.role} promoted to ready")
    if changed:
        await session.commit()


_EXCLUDED_ROLES = {"planner", "project_manager", "token_inspector"}

async def _maybe_complete_run(run_id: UUID, session: AsyncSession, run_id_str: str) -> None:
    result = await session.execute(select(Job).where(Job.run_id == run_id))
    all_jobs = result.scalars().all()
    # Exclude meta-jobs from the completion check.
    # token_inspector is advisory — its failure must never fail or prematurely complete the run.
    # superseded jobs are terminal (will never run again) and excluded from the pass/fail verdict.
    real_jobs = [j for j in all_jobs if j.role not in _EXCLUDED_ROLES]
    if not real_jobs:
        return
    terminal = {"completed", "failed", "superseded"}
    if all(j.status in terminal for j in real_jobs):
        run = await session.get(Run, run_id)
        # Never overwrite a human-gated state — the run is waiting for user input.
        if run.status in ("awaiting_approval", "awaiting_human_input", "awaiting_checkpoint"):
            return
        # superseded rows don't count toward the verdict — only live terminal jobs do
        live_jobs = [j for j in real_jobs if j.status != "superseded"]
        run.status = "completed" if live_jobs and all(j.status == "completed" for j in live_jobs) else "failed"
        run.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        session.add(run)
        await session.commit()
        await sse_manager.publish(run_id_str, "run_completed", {})
        log.info(f"[RUN_END   ] run={run_id_str} status={run.status}")


async def _handle_inspector_completion(
    job: Job, output: dict | None, session: AsyncSession, run_id_str: str
) -> None:
    """Emit planner_review and set run to awaiting_approval once the token_inspector finishes.

    Called on both success (output = parsed dict) and failure (output = None).
    Wrapped entirely in try/except — any error is logged and swallowed so the run
    is never silently blocked, though it may require a manual retry.
    """
    try:
        run = await session.get(Run, job.run_id)
        if run is None or run.routing_mode != "auto_route":
            return

        # Rebuild subtask model suggestions from the planner job's stored output
        planner_result = await session.execute(
            select(Job).where(Job.run_id == job.run_id, Job.role == "planner")
        )
        planner_job = planner_result.scalars().first()
        planner_output = (planner_job.output or {}) if planner_job else {}

        subtasks_with_suggestions = suggest_models_for_subtasks(
            planner_output.get("subtasks", []),
            run.preferred_provider,
        )

        # The inspector output IS the token_budget_report when parsing succeeded
        token_budget_report = None
        if output is not None and isinstance(output, dict) and output.get("type") == "token_budget_report":
            token_budget_report = output

        run.status = "awaiting_approval"
        session.add(run)
        await session.commit()

        await sse_manager.publish(run_id_str, "planner_review", {
            "subtasks": subtasks_with_suggestions,
            "token_budget_report": token_budget_report,
        })
        log.info(
            f"[REVIEW    ] run={run_id_str} awaiting user approval for "
            f"{len(subtasks_with_suggestions)} subtask(s) "
            f"(budget_report={'present' if token_budget_report else 'absent'})"
        )
    except Exception as exc:
        log.warning(
            f"[TOKEN_ERR ] run={run_id_str} _handle_inspector_completion failed "
            f"— run may be stuck awaiting approval: {exc!r}"
        )


async def _push_to_tokeninspector(job: Job, token_result) -> None:
    if not settings.tokeninspector_url:
        return
    try:
        import httpx
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(
                f"{settings.tokeninspector_url}/api/events",
                headers={"X-Project-Name": "myprojectteam"},
                json={
                    "model": job.model,
                    "role": job.role,
                    "prompt_tokens": token_result.input_tokens,
                    "completion_tokens": token_result.output_tokens,
                    "cache_read_tokens": token_result.cache_read_tokens,
                    "cache_creation_tokens": token_result.cache_creation_tokens,
                    "complexity": job.complexity,
                },
            )
    except Exception as exc:
        log.warning(f"[TOKEN_PUSH] failed to push to tokeninspector: {exc!r}")


async def _record_token_usage(job: Job, token_result, session: AsyncSession) -> None:
    try:
        job.actual_tokens = token_result.input_tokens + token_result.output_tokens
        session.add(job)
        log.info(
            f"[TOKEN_REC ] run={str(job.run_id)[:8]} job={str(job.id)[:8]} "
            f"role={job.role} model={job.model} complexity={job.complexity} "
            f"estimated={job.estimated_tokens} actual={token_result.input_tokens + token_result.output_tokens} "
            f"cache_creation={token_result.cache_creation_tokens} cache_read={token_result.cache_read_tokens}"
        )
        asyncio.create_task(_push_to_tokeninspector(job, token_result))
    except Exception as exc:
        log.warning(
            f"[TOKEN_ERR ] run={str(job.run_id)[:8]} job={str(job.id)[:8]} "
            f"failed to record token usage — skipping: {exc!r}"
        )

async def execute_job(job_id: UUID, session: AsyncSession) -> None:
    job: Job = await session.get(Job, job_id)
    if job is None:
        return
    run: Run = await session.get(Run, job.run_id)
    run_id_str = str(job.run_id)
    job_id_str = str(job.id)

    # Mark run as running on first job
    if run.status == "pending":
        run.status = "running"
        session.add(run)
        await session.commit()

    log.info(f"[JOB_START ] run={run_id_str} job={job_id_str} role={job.role} model={job.model}")
    t0 = time.perf_counter()

    # Resolve agent path and model BEFORE publishing job_started so SSE shows accurate model
    import os
    agent_path = os.path.join(settings.agents_dir, f"{job.role.replace('_', '-')}.md")
    frontmatter_model = _read_frontmatter_model(agent_path)

    # In manual mode: user's per-agent selection (from run.agent_models) is the override
    user_override = None
    if run.routing_mode == "manual" and run.agent_models:
        user_override = run.agent_models.get(_normalize_role(job.role))

    resolved_model = resolve_model(
        role=job.role,
        complexity=job.complexity,
        estimated_tokens=job.estimated_tokens,
        user_override=user_override,
        preferred_provider=run.preferred_provider,
        frontmatter_default=frontmatter_model,
    )
    if resolved_model != job.model:
        log.info(
            f"[ROUTING   ] run={run_id_str} job={job_id_str} role={job.role} "
            f"assigned={job.model} → resolved={resolved_model}"
        )
        job.model = resolved_model
        session.add(job)
        await session.commit()

    await sse_manager.publish(run_id_str, "job_started", {
        "job_id": job_id_str, "role": job.role, "model": job.model
    })

    try:
        max_key = f"max_tokens_{job.model.replace('/', '_').replace(':', '_')}"
        async with AsyncSessionLocal() as s:
            setting = await s.get(AppSetting, max_key)
        max_val = int(setting.value) if setting else None
        if max_val and job.estimated_tokens and job.estimated_tokens > max_val:
            await sse_manager.publish(run_id_str, "job_token_warning", {
                "job_id": job_id_str,
                "role": job.role,
                "model": job.model,
                "estimated_tokens": job.estimated_tokens,
                "max_tokens": max_val,
            })
            log.warning(
                f"[TOKEN_WARN] run={run_id_str} job={job_id_str} role={job.role} "
                f"estimated={job.estimated_tokens} exceeds configured max={max_val} for {job.model}"
            )
    except Exception as exc:
        log.warning(
            f"[TOKEN_ERR ] run={run_id_str} job={job_id_str} "
            f"warning guard failed — skipping check: {exc!r}"
        )

    try:
        from app.main import app
        provider_registry = app.state.provider_registry
        
        ctx_json = json.dumps(job.input_context or {}, indent=2)
        prompt = build_prompt(agent_path, task_description=job.description,
                              dependencies_output=ctx_json)
        
        async def attempt_stream(provider, model_id):
            tokens: list[str] = []

            async def on_token(token: str) -> None:
                tokens.append(token)
                await sse_manager.publish(run_id_str, "job_token", {"job_id": job_id_str, "token": token})

            role_max_tokens = 8192 if job.role in LARGE_OUTPUT_ROLES else 4096
            token_result = await provider.stream(model_id, prompt, role_max_tokens, run_id_str, job_id_str, on_token)
            return "".join(tokens), token_result

        try:
            primary_provider, primary_model_id = provider_registry.get_for_model(job.model)
            full_text, token_result = await attempt_stream(primary_provider, primary_model_id)
        except Exception as primary_exc:
            log.warning(f"[FALLBACK  ] run={run_id_str} job={job_id_str} primary provider {primary_provider.info.id} failed: {primary_exc!r}")
            
            fallback_providers = FALLBACK_CHAIN.get(primary_provider.info.id, [])
            
            for provider_id in fallback_providers:
                try:
                    fallback_provider = provider_registry.get(provider_id)
                    if not fallback_provider.info.is_configured:
                        continue

                    new_model = resolve_model(
                        role=job.role,
                        complexity=job.complexity,
                        estimated_tokens=job.estimated_tokens,
                        preferred_provider=fallback_provider.info.id
                    )

                    log.info(f"[FALLBACK  ] run={run_id_str} job={job_id_str} trying fallback to {new_model}")
                    await sse_manager.publish(run_id_str, "job_provider_fallback", {"job_id": job_id_str, "new_model": new_model})
                    
                    job.model = new_model
                    session.add(job)
                    await session.commit()
                    
                    _provider, model_id = provider_registry.get_for_model(new_model)
                    full_text, token_result = await attempt_stream(_provider, model_id)
                    break
                except Exception as fallback_exc:
                    log.warning(f"[FALLBACK  ] run={run_id_str} job={job_id_str} fallback provider {provider_id} also failed: {fallback_exc!r}")
                    continue
            else:
                all_jobs_res = await session.execute(select(Job).where(Job.run_id == job.run_id))
                downstream = [
                    j.index for j in all_jobs_res.scalars().all()
                    if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
                ]
                await raise_checkpoint(
                    job=job,
                    checkpoint_type="provider_exhausted",
                    context_summary=(
                        f"{job.role} job exhausted all configured LLM providers. "
                        "Select a different model or abort the run."
                    ),
                    offending_output={"error": str(primary_exc)},
                    available_actions=["retry_with_model", "abort"],
                    downstream_job_indexes=downstream,
                    session=session,
                )
                return

        try:
            output = json.loads(full_text[full_text.find("{"):full_text.rfind("}") + 1])
        except (ValueError, json.JSONDecodeError):
            log.warning(
                f"[PARSE_ERR ] run={run_id_str} job={job_id_str} role={job.role} "
                f"JSON parse failed — storing as raw (possible truncation at {len(full_text)} chars)"
            )
            if job.role not in _PARSE_CHECKPOINT_EXCLUDED:
                result2 = await session.execute(select(Job).where(Job.run_id == job.run_id))
                downstream = [
                    j.index for j in result2.scalars().all()
                    if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
                ]
                await raise_checkpoint(
                    job=job,
                    checkpoint_type="parse_error",
                    context_summary=(
                        f"{job.role.replace('_', ' ').title()} returned unparseable JSON "
                        f"({len(full_text)} chars). Retry — the model may produce valid output on the next attempt."
                    ),
                    offending_output={"type": "raw", "content": full_text[:500]},
                    available_actions=["retry", "abort"],
                    downstream_job_indexes=downstream,
                    session=session,
                )
                return
            output = {"type": "raw", "content": full_text}


        job.output = output
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await _record_token_usage(job, token_result, session)
        session.add(job)

        evt = SSEEvent(run_id=job.run_id, job_id=job.id,
                       event_type="job_completed", payload={"job_id": job_id_str})
        session.add(evt)
        await session.commit()
        await sse_manager.publish(run_id_str, "job_completed", {"job_id": job_id_str})

        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.info(f"[JOB_END   ] run={run_id_str} job={job_id_str} role={job.role} duration_ms={duration_ms}")

        # Persist planner output for debugging (raw + parsed, regardless of parse success)
        if job.role == "planner":
            import pathlib as _pathlib
            _log_dir = _pathlib.Path("/app/logs/planner-logs")
            _log_dir.mkdir(parents=True, exist_ok=True)
            _log_path = _log_dir / f"{run_id_str}.json"
            with _log_path.open("w", encoding="utf-8") as _f:
                json.dump({
                    "run_id": run_id_str,
                    "job_id": job_id_str,
                    "model": job.model,
                    "raw": full_text,
                    "parsed": output,
                }, _f, indent=2, ensure_ascii=False)
            log.info(f"[PLAN_LOG  ] run={run_id_str} output written to {_log_path}")

        # Planner output → create the subtask jobs
        if job.role == "planner" and isinstance(output, dict) and output.get("type") == "subtask_list":
            result = await session.execute(select(Job).where(Job.run_id == run.id))
            all_jobs = result.scalars().all()
            next_index = max((j.index for j in all_jobs), default=0) + 1

            if run.routing_mode == "auto_route":
                # Inject the token_inspector; it will run next and trigger planner_review
                # + awaiting_approval when it completes (see token_inspector handler below).
                inspector_injected = await _inject_token_inspector(
                    output, run, job.index, next_index, session, run_id_str
                )
                if not inspector_injected:
                    # Fallback: inspector couldn't be created — emit planner_review now
                    # without a budget report so the user can still approve.
                    subtasks_with_suggestions = suggest_models_for_subtasks(
                        output.get("subtasks", []),
                        run.preferred_provider,
                    )
                    run.status = "awaiting_approval"
                    session.add(run)
                    await session.commit()
                    await sse_manager.publish(run_id_str, "planner_review", {
                        "subtasks": subtasks_with_suggestions,
                        "token_budget_report": None,
                    })
                    log.info(
                        f"[REVIEW    ] run={run_id_str} awaiting user approval for "
                        f"{len(subtasks_with_suggestions)} subtask(s) (inspector unavailable)"
                    )
                    return
                # Inspector injected successfully — fall through to _inject_input_contexts /
                # _promote_ready_jobs so the inspector is picked up by the scheduler.
                # Do NOT set awaiting_approval or emit planner_review here.
            else:
                await _spawn_subtasks(output, job.run_id, session, run_id_str, run)

        elif job.role == "token_inspector":
            # token_inspector runs only in auto_route mode (never manually added to the DAG).
            # Its completion is the trigger for emitting planner_review and pausing the run.
            await _handle_inspector_completion(job, output, session, run_id_str)
            return

        elif job.role in ("reviewer_backend", "reviewer_frontend"):
            await _handle_reviewer_completion(job, output, session, run_id_str)

        elif job.role == "project_manager":
            if output.get("type") == "human_input_request":
                history = run.brainstorm_history or []
                history.append({"role": "pm", "content": output.get("question", "")})
                run.brainstorm_history = history
                run.status = "awaiting_human_input"
                session.add(run)
                await session.commit()
                await sse_manager.publish(run_id_str, "human_input_required", {
                    "question": output.get("question"),
                    "options": output.get("options", []),
                    "context_summary": output.get("context_summary", ""),
                })
                return

            elif output.get("type") == "brief":
                routing_recs = await _query_routing_recommendations(run_id_str)
                planner_job = Job(
                    run_id=job.run_id,
                    index=job.index + 1,
                    role="planner",
                    model=run.pm_model,
                    description=run.task_description,
                    depends_on=[job.index],
                    status="ready",
                    input_context={
                        "preferred_provider": run.preferred_provider,
                        "pm_brief": output,
                        "brainstorm_history": run.brainstorm_history,
                        "routing_recommendations": routing_recs,
                    },
                )
                session.add(planner_job)
                await session.commit()
                log.info(f"[BRAINSTORM] run={run_id_str} brief created, planner job spawned.")

        # Inject dependency outputs into newly ready jobs
        await _inject_input_contexts(job.run_id, session)

        # Promote any pending jobs whose dependencies are now met
        await _promote_ready_jobs(job.run_id, session, run_id_str)

        # Check if the whole run is done
        await _maybe_complete_run(job.run_id, session, run_id_str)

    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log.error(
            f"[JOB_ERROR ] run={run_id_str} job={job_id_str} "
            f"role={job.role} duration_ms={duration_ms} error={exc!r}"
        )

        # Fast-path: skip DB query for non-tester roles; _handle_tester_failure also guards internally.
        # Job stays "running" while checkpointed (consistent with other checkpoint types).
        if job.role in _TESTER_ROLES:
            raised = await _handle_tester_failure(job, session, run_id_str)
            if raised:
                return

        job.status = "failed"
        job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        session.add(job)
        evt = SSEEvent(run_id=job.run_id, job_id=job.id, event_type="job_failed",
                       payload={"job_id": job_id_str, "error": str(exc)})
        session.add(evt)
        await session.commit()
        await sse_manager.publish(run_id_str, "job_failed",
                                  {"job_id": job_id_str, "error": str(exc)})

        await _maybe_complete_run(job.run_id, session, run_id_str)

        # If the token_inspector job itself failed, still emit planner_review so the
        # user gets the approval screen (without a budget report).
        if job.role == "token_inspector":
            await _handle_inspector_completion(job, None, session, run_id_str)


async def _handle_reviewer_completion(job: Job, output: dict, session: AsyncSession, run_id_str: str) -> None:
    """Spawn a revision developer + second reviewer when a first-pass reviewer requests changes."""
    if output.get("verdict") != "request_changes":
        return
    if job.revision_count >= 1:
        # Second-pass verdict is final — no further revision loop.
        # If blockers remain and this job was not itself a checkpoint retry, pause for human decision.
        if job.retry_of is None and output.get("verdict") == "request_changes":
            result2 = await session.execute(select(Job).where(Job.run_id == job.run_id))
            downstream = [
                j.index for j in result2.scalars().all()
                if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
            ]
            findings = output.get("findings", [])
            await raise_checkpoint(
                job=job,
                checkpoint_type="reviewer_blockers",
                context_summary=(
                    f"{job.role.replace('_', ' ').title()} (2nd pass) returned "
                    f"request_changes with {len(findings)} finding(s). "
                    "Revision cycle complete — human decision required before the pipeline continues."
                ),
                offending_output=output,
                available_actions=["retry", "approve", "abort"],
                downstream_job_indexes=downstream,
                session=session,
            )
        return
    if not job.depends_on:
        return

    result = await session.execute(select(Job).where(Job.run_id == job.run_id))
    all_jobs = result.scalars().all()
    index_map = {j.index: j for j in all_jobs}

    dev_job = index_map.get(job.depends_on[0])
    if dev_job is None:
        log.warning(f"[REVISION  ] run={run_id_str} reviewer index={job.index} dep not found")
        return

    max_index = max(j.index for j in all_jobs)
    rev_dev_index = max_index + 1
    rev_reviewer_index = max_index + 2

    revision_dev = Job(
        run_id=job.run_id,
        index=rev_dev_index,
        role=dev_job.role,
        model=dev_job.model,
        description=f"[REVISION] Apply reviewer findings to {dev_job.role} output. Fix all blockers.",
        depends_on=[job.index],
        status="pending",
        revision_count=1,
        # Pre-build input_context so _inject_input_contexts skips it
        input_context={"job_0": dev_job.output, "job_1": job.output},
    )
    session.add(revision_dev)

    revision_reviewer = Job(
        run_id=job.run_id,
        index=rev_reviewer_index,
        role=job.role,
        model=job.model,
        description=f"[REVISION] Final review pass for {dev_job.role}. Verdict is accepted regardless.",
        depends_on=[rev_dev_index],
        status="pending",
        revision_count=1,
    )
    session.add(revision_reviewer)
    await session.commit()

    log.info(
        f"[REVISION  ] run={run_id_str} reviewer index={job.index} → request_changes; "
        f"spawned revision dev index={rev_dev_index}, reviewer index={rev_reviewer_index}"
    )


async def _handle_tester_failure(job: Job, session: AsyncSession, run_id_str: str) -> bool:
    """Raise a tester_failed checkpoint when a tester job errors and no debugger is in the DAG.

    Returns True if a checkpoint was raised (caller should skip _maybe_complete_run).
    Note: if raise_checkpoint fails internally (it swallows its own exceptions), True is
    still returned and the job will remain in 'running' — accepted known-stuck risk.
    """
    if job.role not in _TESTER_ROLES:
        return False
    result = await session.execute(select(Job).where(Job.run_id == job.run_id))
    all_jobs = result.scalars().all()
    has_active_debugger = any(
        j.role == "debugger" and j.status not in ("failed", "superseded", "cancelled")
        for j in all_jobs
    )
    if has_active_debugger:
        return False
    downstream = [
        j.index for j in all_jobs
        if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
    ]
    await raise_checkpoint(
        job=job,
        checkpoint_type="tester_failed",
        context_summary=(
            f"{job.role.replace('_', ' ').title()} failed with no debugger in the DAG. "
            "Retry to re-run the tester, or approve to skip test coverage and continue."
        ),
        offending_output=None,
        available_actions=["retry", "approve", "abort"],
        downstream_job_indexes=downstream,
        session=session,
    )
    return True


async def _handle_job_timeout(job_id: UUID) -> None:
    """Raise a job_timeout checkpoint after dispatch_wrapper catches asyncio.TimeoutError.

    Opens a fresh session because the original session was rolled back on cancellation.
    """
    async with AsyncSessionLocal() as session:
        job = await session.get(Job, job_id)
        if job is None or job.checkpoint_reason is not None or job.status in ("completed", "failed", "superseded"):
            return
        result = await session.execute(select(Job).where(Job.run_id == job.run_id))
        downstream = [
            j.index for j in result.scalars().all()
            if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
        ]
        log.warning(
            f"[WATCHDOG  ] run={str(job.run_id)} job={str(job_id)} role={job.role} "
            f"exceeded {settings.max_job_duration_seconds}s — raising checkpoint"
        )
        await raise_checkpoint(
            job=job,
            checkpoint_type="job_timeout",
            context_summary=(
                f"{job.role.replace('_', ' ').title()} exceeded the "
                f"{settings.max_job_duration_seconds}s timeout. "
                "Retry may succeed if the provider was temporarily slow."
            ),
            offending_output=None,
            available_actions=["retry", "abort"],
            downstream_job_indexes=downstream,
            session=session,
        )


async def _handle_user_stop(job_id: UUID) -> None:
    """Raise a user_stop checkpoint after dispatch_wrapper catches CancelledError from user request."""
    async with AsyncSessionLocal() as session:
        job = await session.get(Job, job_id)
        if job is None or job.checkpoint_reason is not None or job.status in ("completed", "failed", "superseded"):
            return
        result = await session.execute(select(Job).where(Job.run_id == job.run_id))
        downstream = [
            j.index for j in result.scalars().all()
            if job.index in (j.depends_on or []) and j.status in ("pending", "ready")
        ]
        log.info(
            f"[USER_STOP ] run={str(job.run_id)} job={str(job_id)} role={job.role} — user requested stop"
        )
        await raise_checkpoint(
            job=job,
            checkpoint_type="user_stop",
            context_summary=(
                f"{job.role.replace('_', ' ').title()} was stopped by the user. "
                "Retry to re-run it or abort the run."
            ),
            offending_output=None,
            available_actions=["retry", "abort"],
            downstream_job_indexes=downstream,
            session=session,
        )


async def _timeout_watcher(job_id: UUID) -> None:
    """Emit a job_timeout_warning SSE when a job exceeds its per-role warning threshold."""
    async with AsyncSessionLocal() as session:
        job = await session.get(Job, job_id)
        if job is None:
            return
        role = job.role
        run_id = job.run_id
        threshold_key = f"timeout_warning_seconds_{role}"
        setting = await session.get(AppSetting, threshold_key)
        threshold = int(setting.value) if setting else settings.job_timeout_warning_seconds
    try:
        await asyncio.sleep(threshold)
    except asyncio.CancelledError:
        return
    await sse_manager.publish(str(run_id), "job_timeout_warning", {
        "job_id": str(job_id),
        "role": role,
        "threshold_seconds": threshold,
    })


async def _inject_input_contexts(run_id: UUID, session: AsyncSession) -> None:
    """Fill input_context for ready jobs that haven't had it set yet."""
    result = await session.execute(select(Job).where(Job.run_id == run_id))
    all_jobs = result.scalars().all()
    index_map = {j.index: j for j in all_jobs}
    max_index = max((j.index for j in all_jobs), default=0)
    threshold_bytes = settings.context_summarizer_threshold_kb * 1024

    for job in all_jobs:
        if job.status != "ready" or job.input_context is not None:
            continue

        if not job.depends_on:
            job.input_context = {}
            session.add(job)
            continue

        # Single dep is a completed context_summarizer — extract its summary_by_job
        if len(job.depends_on) == 1:
            dep = index_map.get(job.depends_on[0])
            if dep and dep.role == "context_summarizer" and dep.status == "completed":
                job.input_context = (dep.output or {}).get("summary_by_job", {})
                session.add(job)
                continue

        raw_ctx = {
            f"job_{idx}": index_map[idx].output
            for idx in job.depends_on
            if idx in index_map and index_map[idx].output is not None
        }

        # Auto-insert a context_summarizer job when payload exceeds threshold
        if job.role != "context_summarizer" and len(json.dumps(raw_ctx)) > threshold_bytes:
            max_index += 1
            summarizer = Job(
                run_id=run_id,
                index=max_index,
                role="context_summarizer",
                model="gemini/gemini-2.0-flash",
                description=f"Compress context for job index={job.index} role={job.role}",
                depends_on=[],
                status="ready",
                input_context=raw_ctx,
            )
            session.add(summarizer)
            job.depends_on = [max_index]
            job.status = "pending"
            job.input_context = None
            session.add(job)
            log.info(
                f"[SUMMARIZER] run={str(run_id)[:8]} inserted context_summarizer "
                f"index={max_index} for job index={job.index} role={job.role}"
            )
            continue

        job.input_context = raw_ctx
        session.add(job)

    await session.commit()


async def _query_token_averages(subtasks: list) -> dict:
    if not settings.tokeninspector_url:
        return {}
    try:
        import httpx
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                f"{settings.tokeninspector_url}/api/analytics/by-role-model-complexity",
                params={"project": "myprojectteam", "days": 90},
            )
            resp.raise_for_status()
            items = resp.json()
        averages = {}
        for item in items:
            key = f"{item['role']}::{item['model']}::{item['complexity']}"
            averages[key] = {"avg": item["avg_actual_tokens"], "count": item["data_points"]}
        return averages
    except Exception as exc:
        log.warning(f"[TOKEN_ERR ] failed to query token averages — using baseline only: {exc!r}")
        return {}

async def _query_model_limits(session: AsyncSession) -> dict:
    try:
        result = await session.execute(select(AppSetting).where(AppSetting.key.like("max_tokens_%")))
        limits = {row.key.replace("max_tokens_", "").replace("_", "/"): int(row.value) for row in result.scalars().all()}
        # In a real implementation, this would also merge defaults from ModelInfo
        return limits
    except Exception as exc:
        log.warning(f"[TOKEN_ERR ] failed to query model limits — no limits enforced: {exc!r}")
        return {}


async def _query_routing_recommendations(run_id_str: str) -> list:
    if not settings.tokeninspector_url:
        return []
    try:
        import httpx
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(
                f"{settings.tokeninspector_url}/api/analytics/routing-recommendations",
                params={"project": "myprojectteam"},
            )
            if resp.status_code == 200:
                return resp.json()
    except Exception as exc:
        log.warning(f"[TOKEN_INJ ] run={run_id_str} failed to fetch routing recommendations: {exc!r}")
    return []


async def _inject_token_inspector(
    planner_output: dict,
    run: Run,
    planner_index: int,
    next_index: int,
    session: AsyncSession,
    run_id_str: str,
) -> bool:
    """Inject a token_inspector job. Returns True on success, False on any error."""
    try:
        subtasks = planner_output.get("subtasks", [])
        historical = await _query_token_averages(subtasks)
        model_limits = await _query_model_limits(session)
        routing_recommendations = await _query_routing_recommendations(run_id_str)

        inspector_job = Job(
            run_id=run.id,
            index=next_index,
            role="token_inspector",
            model="gemini/gemini-2.0-flash",
            description="Analyse token budget for the planned DAG.",
            depends_on=[planner_index],
            status="ready",
            input_context={
                "subtask_list": planner_output,
                "historical_averages": historical,
                "model_limits": model_limits,
                "routing_recommendations": routing_recommendations,
            },
        )
        session.add(inspector_job)
        log.info(
            f"[TOKEN_INJ ] run={run_id_str} token_inspector injected at "
            f"index={next_index} depends_on=[{planner_index}]"
        )
        return True
    except Exception as exc:
        log.warning(
            f"[TOKEN_ERR ] run={run_id_str} failed to inject token_inspector "
            f"— pipeline continues without it: {exc!r}"
        )
        return False

