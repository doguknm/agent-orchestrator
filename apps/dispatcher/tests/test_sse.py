import pytest
import asyncio
from app.sse import SSEManager, format_sse

def test_format_sse_basic():
    result = format_sse("job_started", {"job_id": "abc"})
    assert "event: job_started" in result
    assert "data:" in result
    assert "job_id" in result

def test_format_sse_ends_with_double_newline():
    result = format_sse("run_started", {})
    assert result.endswith("\n\n")

@pytest.mark.asyncio
async def test_manager_publish_received_by_subscriber():
    mgr = SSEManager()
    run_id = "run-1"
    queue = await mgr.subscribe(run_id)
    await mgr.publish(run_id, "job_token", {"token": "hello"})
    event = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert event["event_type"] == "job_token"
    assert event["payload"]["token"] == "hello"

@pytest.mark.asyncio
async def test_manager_unsubscribe_cleans_up():
    mgr = SSEManager()
    run_id = "run-2"
    queue = await mgr.subscribe(run_id)
    mgr.unsubscribe(run_id, queue)
    assert run_id not in mgr._queues or len(mgr._queues[run_id]) == 0
