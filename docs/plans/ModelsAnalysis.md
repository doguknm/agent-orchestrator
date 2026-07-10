# Ollama and DeepSeek Model Catalogue, Pricing, and Agent‑Selection Guide (April 2026)

This report consolidates the current state of the **Ollama model library** (both locally‑runnable and cloud‑hosted variants) and the **DeepSeek API** (post‑V4 launch). It then maps each ecosystem to the seven agent archetypes specified in the task.

> **Important caveats up front**
> • DeepSeek‑V4 (Flash and Pro) was released as a public preview on **April 24, 2026**. Most performance numbers in the wild are still **vendor‑internal claims**; independent reproductions are partial. Where a number is unverified, it is flagged.
> • Ollama Cloud is in preview and does **not** publish per‑token rates — usage is sold as **GPU‑time subscriptions** ($0 / $20 / $100 per month). Local use of every Ollama model remains **free**.
> • Ollama hosts ~200 models. This report enumerates the full **cloud catalogue** (which is bounded and listed on ollama.com/search?c=cloud) and groups the larger local catalogue by family rather than reprinting every fine‑tune.

---

## 1. Ollama Models

### 1.1 How Ollama is priced

Ollama is fundamentally a **local‑first runtime**: download the binary, `ollama pull <model>`, run on your hardware. Software cost is $0 and there are no token meters on local inference.

For models that are too large to run on consumer hardware (most `cloud`‑tagged entries on the search page), Ollama provides **Ollama Cloud**, a managed inference service with three published tiers:

| Plan | Price | Concurrent cloud models | Usage envelope | Reset windows |
|---|---|---|---|---|
| Free | $0 | 1 | "Light" experimentation | 5‑hour session, 7‑day weekly |
| Pro | **$20/month** (or $200/yr) | 3 | ~50× the Free quota | 5‑hour and weekly |
| Max | **$100/month** | 10 | Heaviest published tier | 5‑hour and weekly |

Billing is on **GPU‑seconds, not tokens**. Ollama has stated that pay‑as‑you‑go per‑token rates with cache‑aware pricing are "coming," but as of April 2026 they are not published. Hosting is on NVIDIA Cloud Providers (NCPs) under zero‑retention contracts (no logging, no training on prompt/response data).

### 1.2 Cloud‑hosted models on Ollama (ollama.com/search?c=cloud)

These are the models that require — or at minimum benefit dramatically from — a Pro/Max subscription because their weights are too large for consumer hardware:

| Model | Sizes shown | Tags | Specialisation |
|---|---|---|---|
| **deepseek-v4-flash** | MoE 284B total / 13B active | tools, thinking, cloud | Efficient reasoning, 1 M context |
| **deepseek-v4-pro** | Frontier MoE | tools, thinking, cloud | Three reasoning modes, 1 M context |
| **deepseek-v3.2** | MoE | tools, thinking, cloud | Reasoning + agent baseline |
| **kimi-k2.6** | "1T total / 32B active" class (Moonshot) | vision, tools, thinking, cloud | Native multimodal agentic, long‑horizon coding, 256K ctx |
| **kimi-k2.5** | Moonshot | vision, tools, thinking, cloud | Multimodal agentic predecessor |
| **glm-5.1** | MoE | tools, thinking, cloud | Z.ai flagship; SOTA on SWE‑Bench Pro |
| **glm-5** | 744B / 40B active | tools, thinking, cloud | Long‑horizon engineering |
| **glm-4.7** | — | tools, thinking, cloud | Coding capability focus |
| **glm-4.7-flash** | ~30B class | tools, thinking | Lightweight coding |
| **gemma4** | e2b, e4b, 26b, 31b (and `cloud` variant) | vision, tools, thinking, audio, cloud | Frontier‑level Gemma 4 (April 2026) |
| **qwen3.5** | 0.8b, 2b, 4b, 9b, 27b, 35b, **122b cloud** | vision, tools, thinking, cloud | Multimodal generalist |
| **qwen3.6** | 27b, 35b | vision, tools, thinking | Agentic coding upgrade |
| **qwen3-coder-next** | (cloud) | tools, cloud | Agentic coding workflows |
| **qwen3-next** | 80b | tools, thinking, cloud | Parameter‑efficient reasoning |
| **devstral-2** | 123b | tools, cloud | Software‑engineering agent (Mistral) |
| **devstral-small-2** | 24b | vision, tools, cloud | Multi‑file repo editing |
| **ministral-3** | 3b, 8b, 14b | vision, tools, cloud | Edge generalist (Mistral) |
| **nemotron-3-super** | 120b MoE / 12B active | tools, thinking, cloud | NVIDIA multi‑agent |
| **nemotron-3-nano** | 4b, 30b | tools, thinking, cloud | Efficient agentic |
| **nemotron-cascade-2** | 30b MoE / 3B active | tools, thinking | Reasoning + agentic |
| **minimax-m2.5 / m2.7** | MoE | tools, thinking, cloud | Productivity/coding |
| **gemini-3-flash-preview** | proprietary | vision, tools, thinking, cloud | Hosted Google Gemini 3 Flash |
| **cogito-2.1** | 671b | cloud | MIT‑licensed instruction model |
| **rnj-1** | 8b | tools, cloud | Code/STEM dense model (Essential AI) |

### 1.3 Locally‑runnable model families (the “library”)

The local library carries ~200 entries. The most consequential families and their parameter rungs are:

| Family | Sizes commonly pulled | Use case | Notable benchmark / note |
|---|---|---|---|
| **Llama 4 Scout** (preview) | 8B (10M ctx) | Generalist with extreme context | Released March 2026 |
| **Llama 3.1** | 8B, 70B, 405B | Generalist (production default for 8B) | Stable tool support |
| **Llama 3.2** | 1B, 3B, 8B | Lightweight chat / first‑install | 3B is the most‑pulled model overall |
| **Llama 3.2‑Vision** | 11B, 90B | Image + text reasoning | Local VLM |
| **Qwen3 / Qwen3.5 / Qwen3.6** | 0.5B → 122B | Multilingual, agentic | Strongest non‑English open model |
| **Qwen2.5** | 0.5B → 72B | Generalist, 128K ctx, 29 languages | — |
| **Qwen2.5‑Coder** | 1.5B, 7B, 14B, **32B** | Coding (FIM, repo edits) | **HumanEval 92.7%** at 32B; 72% at 7B |
| **DeepSeek‑R1 (distills)** | 1.5B, 7B, 8B, 14B, 32B, 70B | Local chain‑of‑thought reasoning | Best local math at 7B; the MoE 671B itself is cloud‑only |
| **DeepSeek‑Coder / Coder‑V2** | 1.3B → 236B MoE | Coding | Strong FIM |
| **Gemma 4** | E2B, E4B, 26B, 31B | Multimodal + agentic; tool calling built‑in | April 2026 flagship open Google model |
| **Gemma 3** | 1B, 4B, 12B, 27B | Generalist; 4B is the constrained‑hardware pick | Vision variants exist |
| **Gemma 2** | 2B, 9B, 27B | Fastest CPU inference at 2B (1.7 GB RAM) | — |
| **Phi‑4** | 14B | Microsoft SOTA small | Strong reasoning per parameter |
| **Phi‑3** | 3B Mini, 14B Medium | Lightweight | — |
| **Mistral 7B v0.3** | 7B | Generalist | — |
| **Mistral Nemo** | 12B, 128K ctx | Long docs | NVIDIA collab |
| **Mistral Small 3.1** | ~22B | "Near‑70B at 14 GB RAM" | — |
| **Devstral / Devstral‑Small** | 24B, 123B | Software‑engineering agents | Multi‑file edits |
| **gpt‑oss** | OpenAI open weights | Reasoning, agentic | OpenAI open‑weight family |
| **LLaVA** | 7B, 13B, 34B (v1.6) | Vision‑language | — |
| **MiniCPM‑V** | multimodal | Vision QA | — |
| **TinyLlama** | 1.1B | Tiny / edge | — |
| **LFM2 / LFM2.5** | 1.2B, 24B | On‑device hybrid | — |
| **MedGemma / MedGemma 1.5** | 4B, 27B | Medical text & image | Domain tune |
| **TranslateGemma** | 4B, 12B, 27B | 55‑language translation | — |
| **GLM‑OCR** | (vision) | Document OCR | — |
| **nomic‑embed‑text** | 137M | Embeddings for RAG | Standard recommendation |

The widely‑cited 2026 community benchmarks for local models:

* **Qwen2.5‑Coder 32B — 92.7% HumanEval** (best single‑GPU coding model in 2026; ~20 GB RAM at Q4_K_M).
* **Qwen2.5‑Coder 7B — ~72% HumanEval, 128K ctx, FIM**.
* **DeepSeek‑R1 7B distill** — best local math/logic at 7B.
* **Gemma 2 2B** — fastest CPU inference (~1.7 GB RAM).
* **Llama 3.2 8B** — best generalist daily driver in the 6 GB‑VRAM tier.
* **Mistral Small 3.1** — near‑70B quality at 14 GB RAM.

### 1.4 Free vs paid summary for Ollama

| Layer | Cost | Models |
|---|---|---|
| Local CLI / API on your hardware | **Free** | All of the local‑runnable families above |
| Ollama Cloud Free | $0/mo, 1 concurrent | All cloud models, light usage |
| Ollama Cloud Pro | **$20/mo** ($200/yr), 3 concurrent | All cloud models, ~50× free quota |
| Ollama Cloud Max | **$100/mo**, 10 concurrent | All cloud models, heaviest tier |

There is no published per‑token rate; raw frontier models such as DeepSeek‑V4‑Pro, GLM‑5.1, Kimi K2.6 and Qwen 3.5 122B are accessed through these subscription tiers.

---

## 2. DeepSeek API Models

The official **api-docs.deepseek.com** lists models via `GET /models`, which currently returns the IDs `deepseek-chat` and `deepseek-reasoner`. As of late April 2026 these are **alias IDs** that map to the new V4 family for backward compatibility, and the canonical model IDs are now `deepseek-v4-flash` and `deepseek-v4-pro`.

### 2.1 Current model and price table (USD per 1 M tokens)

Source: official DeepSeek pricing page, fetched April 2026.

| Field | deepseek-v4-flash | deepseek-v4-pro |
|---|---|---|
| Underlying model | DeepSeek‑V4‑Flash | DeepSeek‑V4‑Pro |
| Base URL (OpenAI fmt) | `https://api.deepseek.com` | same |
| Base URL (Anthropic fmt) | `https://api.deepseek.com/anthropic` | same |
| Thinking mode | Both non‑thinking and thinking (default) | Both non‑thinking and thinking (default) |
| Context length | **1 M tokens** | **1 M tokens** |
| Max output | **384 K tokens** | **384 K tokens** |
| JSON output | ✓ | ✓ |
| Tool calls | ✓ | ✓ |
| Chat‑prefix completion (β) | ✓ | ✓ |
| FIM completion (β) | Non‑thinking only | Non‑thinking only |
| **Input — cache hit / 1 M** | **$0.028** | **$0.145** |
| **Input — cache miss / 1 M** | **$0.14** | **$1.74** |
| **Output / 1 M** | **$0.28** | **$3.48** |

Notes from DeepSeek’s own page:
1. `deepseek-chat` and `deepseek-reasoner` are scheduled for deprecation (community trackers cite a 2026/07/24 retirement) and currently route to the **non‑thinking** and **thinking** modes of `deepseek-v4-flash` respectively.
2. Cache‑hit input prices have been globally reduced to **1/10 of cache‑miss** — i.e. the 90% cache discount is structural, not promotional.
3. **`deepseek-v4-pro` is on a limited‑time 75% discount through 2026/05/05 15:59 UTC.** The numbers in the table above are the discounted prices currently displayed; the regular sticker rates are roughly 4× higher (~$0.58 cache‑hit input, ~$6.96 cache‑miss input, ~$13.92 output per 1 M).
4. New users get **5 M free tokens** at signup, no card required.

### 2.2 Capabilities

| Capability | Flash | Pro |
|---|---|---|
| General chat / Q&A | ✓ | ✓ |
| Coding (code gen, repo edits, FIM) | ✓ | ✓ (stronger) |
| Long‑horizon reasoning / planning | ✓ (thinking mode) | ✓ (three reasoning modes including Think‑Max) |
| Agentic / tool‑use | ✓ | ✓ (recommended for hard agents) |
| Long‑context retrieval (≤1 M) | ✓ | ✓ |
| Function calling / JSON / structured | ✓ | ✓ |
| Vision / multimodal | Text only via API (multimodal generation features advertised in V4 marketing are not exposed in the API table) |

### 2.3 Performance benchmarks

Independently verified V3.2 baseline (still the safest planning baseline because V4 third‑party reproductions are partial):

| Benchmark | DeepSeek V3.2 |
|---|---|
| MMLU‑Pro | **85.0** |
| SWE‑Bench Verified | **67.8** |
| LiveCodeBench | **74.1** |
| AIME 2025 | **89.3** |
| HumanEval | ~62.8 (V3.2‑Base) |

DeepSeek‑V4 (vendor + early third‑party numbers; treat as directional):

| Benchmark | V4‑Flash / V4‑Pro (as published) |
|---|---|
| HumanEval | **76.8 – 90%** depending on source (V4‑Pro‑Base 76.8 in DeepSeek’s own ablation; ~90% in marketing comparisons) |
| MATH | ~92% (vendor) |
| MMLU | **89 – 90.1%** |
| MMLU‑Pro | improved over V3.2’s 85.0 (low‑to‑mid 80s by independent reads) |
| SWE‑Bench Verified | **80.6** (V4‑Pro‑Max) |
| SWE‑Bench Pro | **55.4** (V4‑Pro‑Max); GLM‑5.1 leads at 58.4 |
| Terminal‑Bench 2.0 | **67.9** (V4‑Pro‑Max) — leads GLM‑5.1’s ~63.5 |
| Simple‑QA | 55.2 (vs 28.3 on V3.2) |
| LongBench‑V2 | 51.5 (still mid‑tier on long‑doc retrieval) |
| Text Arena (open models) | ranks **#2** behind frontier closed models |

DeepSeek‑R1 (still useful for reasoning workloads pre‑deprecation; reachable through the `deepseek-reasoner` alias):

| Benchmark | R1 |
|---|---|
| MMLU | 90.8 |
| MATH‑500 | 97.3 |
| AIME | 79.8% |

### 2.4 DeepSeek pricing context vs. major frontier APIs (April 2026)

| Provider/Model | Input $/1 M | Output $/1 M |
|---|---|---|
| **DeepSeek V4‑Flash** | 0.14 | 0.28 |
| **DeepSeek V4‑Pro** (promo) | 1.74 | 3.48 |
| GPT‑5 family (API, headline tier) | ~1.25 | ~10 |
| Claude Sonnet 4.x | ~3 | ~15 |
| Gemini 2.5 Flash‑Lite | ~0.10 | (less capable) |
| GPT‑4o‑mini | 0.15 | 0.60 |

DeepSeek‑V4‑Flash remains essentially the cheapest frontier‑class API on the market.

---

## 3. Performance/Cost Comparison and Agent Recommendations

### 3.1 Most cost‑effective per dollar

* **DeepSeek API winner: `deepseek-v4-flash`.** At $0.14 / $0.28 per 1 M (and $0.028 on cache hits), it delivers V3.2‑class reasoning and ≥V3.2 coding for roughly an order of magnitude less than GPT‑5 or Claude Sonnet 4.x. BenchLM’s benchmark‑points‑per‑dollar metric puts it at ~148 pts per output dollar, vastly above any frontier‑priced model. Use it as the default for high‑volume traffic.
* **Ollama winner: local `qwen2.5:7b` or `llama3.2:8b`.** Marginal cost is **$0** after the one‑time hardware amortisation. Pooya Golchian’s 2026 cross‑over analysis: an RTX 4090 (~$70/mo amortised) beats Ollama Cloud Pro Max above ~25 K daily requests; an M4 Max Mac Studio crosses at ~40 K/day. Below that, **Ollama Cloud Pro at $20/mo** is the best fixed‑price way to access frontier open models.

### 3.2 Best for coding / software‑engineering agents

* **DeepSeek:** **`deepseek-v4-pro`** — SWE‑Bench Verified 80.6, SWE‑Bench Pro 55.4, Terminal‑Bench 2.0 67.9 (the highest of the open frontier on Terminal‑Bench), 1 M context for whole‑repo work. Use V4‑Flash where budget dominates.
* **Ollama (cloud):** **`glm-5.1`** (SOTA on SWE‑Bench Pro at 58.4) or **`devstral-2` (123B)** for repo‑scale agents; **`qwen3-coder-next`** for explicitly agentic coding workflows.
* **Ollama (local):** **`qwen2.5-coder:32b`** (HumanEval ~92.7%) is the best single‑GPU choice; **`qwen2.5-coder:7b`** (~72% HumanEval, 128 K ctx, FIM) is the best 8 GB‑VRAM option; **`devstral-small-2:24b`** for multi‑file repo agents that need tool use.

### 3.3 Best for reasoning / planning agents

* **DeepSeek:** **`deepseek-v4-pro` in thinking mode** (or its three‑mode "Think‑Max" preset). MMLU ~90, MATH ~92, AIME 2025 ~89.3 carried over and improved from V3.2. For pure reasoning on a very tight budget, **`deepseek-reasoner`** (which still maps to V4‑Flash thinking mode) at $0.14/$0.28 is hard to beat — and the legacy `deepseek-reasoner` brand still routes there until the July 2026 deprecation.
* **Ollama (cloud):** **`nemotron-3-super` (120B MoE/12B active)** and **`glm-5` (744B/40B)** for long‑horizon planning; **`qwen3-next:80b`** for parameter‑efficient reasoning.
* **Ollama (local):** **`deepseek-r1` distills** (7B / 14B / 32B) — best local chain‑of‑thought; **`phi-4:14b`** is a strong dense alternative.

### 3.4 Best for chat / conversation agents

* **DeepSeek:** **`deepseek-v4-flash` non‑thinking mode** (the model the legacy `deepseek-chat` alias points at). 8 K output is plenty for chat, no thinking‑token overhead, cheapest in class. Turn off thinking mode unless you need it.
* **Ollama (cloud):** **`gemma4` (e4b/26b)** or **`qwen3.5` (9b/27b cloud)** — frontier‑level multilingual chat.
* **Ollama (local):** **`llama3.2:8b`** as the production daily‑driver; **`gemma3:4b`** for constrained hardware; **`gemma2:2b`** for the fastest CPU‑only chat.

### 3.5 Best for research / analysis agents (long docs, retrieval, synthesis)

* **DeepSeek:** **`deepseek-v4-pro`** for the **1 M‑token context** plus thinking‑mode synthesis; pair with the 90% cache‑hit discount to make repeated long‑document Q&A cheap. Watch LongBench‑V2 (~51.5) — for very high‑recall summarisation, verify outputs against an extractive step.
* **Ollama (cloud):** **`kimi-k2.6`** (256 K ctx, multimodal) for mixed text+image research; **`deepseek-v4-flash`/`deepseek-v3.2`** (cloud) for long‑context retrieval at lower cost.
* **Ollama (local):** **`mistral-nemo:12b`** with a 32 K Modelfile, paired with **`nomic-embed-text`** in a RAG pipeline — the standard ML‑Journey 2026 recommendation. **`llama4:8b` (Scout, 10 M ctx)** is the long‑context experimentation choice.

### 3.6 Best for content generation agents (marketing copy, long‑form writing, multilingual)

* **DeepSeek:** **`deepseek-v4-flash`** is the price/quality sweet spot for high‑volume generation (8 K visible output, no thinking‑token tax). Use **`deepseek-v4-pro`** only for premium long‑form pieces requiring Pro‑tier knowledge breadth (Simple‑QA jumped from 28→55 between V3.2 and V4).
* **Ollama (cloud):** **`qwen3.5:122b`** for multilingual / multimodal long‑form; **`gemma4:31b`** for English long‑form with strong instruction following.
* **Ollama (local):** **`qwen2.5:7b`** (29 native languages) for multilingual generation; **`mistral-small3.1`** for English long‑form on 16 GB RAM.

### 3.7 Best for tool‑use / function‑calling agents

* **DeepSeek:** **`deepseek-v4-pro`** (and Flash) both expose first‑class **Tool Calls** and **JSON Output** and are accessible through the **Anthropic‑compatible** as well as OpenAI‑compatible base URLs — i.e. drop‑in replacements for Claude Code, OpenClaw, etc. V4‑Pro is the recommended tier for hard agentic loops; Flash for cost‑sensitive ones.
* **Ollama (cloud):** **`qwen3-coder-next`**, **`devstral-2:123b`** and **`minimax-m2.7`** are explicitly tagged `tools` and tuned for agentic tool use; **`nemotron-3-super`** is built for "complex multi‑agent applications."
* **Ollama (local):** **`gemma4:e4b`/`gemma4:26b`** — built‑in tool calling, well documented for local agents on 6 GB VRAM. **`llama3.1:8b`** has the widest community tool‑calling support; **`qwen2.5:7b`** is a strong dense alternative with structured output.

### 3.8 Quick‑reference recommendation matrix

| Agent type | DeepSeek pick | Ollama Cloud pick | Ollama Local pick |
|---|---|---|---|
| Cost‑optimal default | `deepseek-v4-flash` | `gemma4:e4b` / `qwen3.5:9b` | `llama3.2:8b` |
| Coding / SWE agents | `deepseek-v4-pro` | `glm-5.1` / `devstral-2:123b` | `qwen2.5-coder:32b` |
| Reasoning / planning | `deepseek-v4-pro` (thinking) | `nemotron-3-super:120b` | `deepseek-r1:14b` (or 32b) |
| Chat / conversation | `deepseek-v4-flash` (non‑think) | `gemma4:26b` / `qwen3.5:27b` | `llama3.2:8b` |
| Research / long‑doc | `deepseek-v4-pro` (1 M ctx) | `kimi-k2.6` | `mistral-nemo:12b` + `nomic-embed-text` |
| Content generation | `deepseek-v4-flash` (volume) / `-pro` (premium) | `qwen3.5:122b` | `qwen2.5:7b` / `mistral-small3.1` |
| Tool use / function calling | `deepseek-v4-pro` | `qwen3-coder-next` / `minimax-m2.7` | `gemma4:e4b` / `llama3.1:8b` |

---

## 4. Practical Cost Heuristics

* **Below ~25 K LLM requests per day**, Ollama Cloud Pro at **$20/month** is almost always the cheapest way to use frontier open weights you cannot run locally; above that volume, a self‑hosted RTX 4090 (~$70/mo amortised) wins.
* **Above ~40 K requests per day**, an M4‑Max‑class workstation pulls ahead even of Ollama Cloud Max ($100/mo).
* **For pure API consumption**, DeepSeek‑V4‑Flash at $0.14/$0.28 is typically 80–95% cheaper than GPT‑5 or Claude Sonnet 4.x for equivalent benchmark scores; use it as the workhorse and reserve V4‑Pro (or a closed frontier model) for the small fraction of requests that actually need elite reasoning.
* **Cache aggressively.** Both DeepSeek V4 tiers give a **10×** input‑token discount on cache hits, applied automatically when prompt prefixes match. A well‑structured agent with stable system prompts and few‑shot blocks can drop input cost by ~85%.
* **Watch the deprecation calendar.** Plan to migrate any code still pinned to the strings `deepseek-chat` and `deepseek-reasoner` to `deepseek-v4-flash` (with `thinking=false` or `thinking=true`) before the 2026/07/24 retirement window community trackers cite.

---

## 5. Source‑Quality and Confidence Notes

* DeepSeek pricing, context length, max output, and capability flags in §2.1 come **directly** from the official DeepSeek API docs page fetched on this run, so they are high‑confidence.
* DeepSeek V4 benchmark numbers in §2.3 are a mix of vendor publications and early third‑party reads (Macaron, Redreamality, NxCode, BSWEN). The **MMLU 89–90% / MATH 92% / HumanEval 76.8–90% / SWE‑Bench Verified 80.6** range reflects the range across sources; use the lower end for procurement decisions until full third‑party reproductions land. V3.2 numbers are independently verified.
* Ollama Cloud tier prices ($0/$20/$100, plus the $200/yr Pro option) are confirmed by Ollama’s own X post (March 14, 2026) and corroborated by checkthat.ai, daniliants.com, and pooya.blog. The exact GPU‑time‑per‑month allocation is **not** numerically published by Ollama — the "50× free quota" figure is a third‑party estimate, not an Ollama SLA.
* Local‑model performance numbers (Qwen2.5‑Coder 32B HumanEval 92.7%, Qwen2.5‑Coder 7B ~72%, etc.) come from PromptQuorum’s April 2026 reference card and ML Journey’s 2026 use‑case guide; they reflect community benchmarks rather than vendor‑published splits and are widely cited but not audited.
* The Ollama cloud catalogue in §1.2 was taken from a live fetch of `ollama.com/search?c=cloud`. The local catalogue in §1.3 is **representative, not exhaustive** — Ollama hosts ~200 models including many fine‑tunes (medical, legal, translation) and embedding models that are not material to agent‑selection.