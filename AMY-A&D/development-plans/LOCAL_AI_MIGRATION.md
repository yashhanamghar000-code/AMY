# Local AI migration — audit and implementation plan

Status: in progress (started 2026-12-11). Owner request: run AMY on two local
models (text + image) with no paid AI API.

## 1. Audit (baseline before any change)

| Area | Finding |
|---|---|
| Tests | Backend `pytest`: 75 passed. Frontend `vitest`: 27 passed. |
| AI layer | `app/ai/` — `AIManager` (timeout + retry), `factory.py` registries `TEXT_PROVIDERS` / `IMAGE_PROVIDERS`, providers `claude`, `openai`, `gemini`, `bedrock` (stub), `mock`. Agents only call `get_ai_manager()`. |
| OpenAI usage | `ai/providers/openai/{client,image}.py`, config `openai_*`, `.env.example`, `requirements/base.txt` (`openai`), `tests/unit/ai/test_factory.py`, health test. |
| Gemini usage | `ai/providers/gemini.py`, `requirements/gemini.txt`, config `gemini_*`, `.env.example`, factory test. |
| Web research | No real search engine. `integrations/search/ai_search.py` asks the *AI vendor's* web-search tool; research/competitor/keyword agents pass `use_web_search=True`. A local model has no web access, so a real research engine is needed. |
| Images | `creative_agent`: mock → SVG placeholder; real → LLM concept + `ai.generate_image` (OpenAI only). Text is drawn by the image model (unreliable). No aspect ratios, styles, regeneration or posters. |
| Orchestration | `orchestrator/executor.py` `PLANS` (one agent per intent); agents emit `agent.started/progress/completed` (drives the pixel office). No research → content → image chaining. |
| Storage | Records in DB (`records` table, JSON), files via `storage_backends` (local / S3). Brand profile is JSON (`company_profiles.data`) — new fields need no migration. |
| Frontend | React 19 + Vite. Pages: Playground, Posts (editor with Create image), Calendar, Settings. API clients in `src/services/api/`. |

## 2. Target architecture

```
Command / Create page
  → Orchestrator (CAMPAIGN plan: research → content → creative)
      research  : ResearchEngine (search → fetch → extract) → local LLM analysis
      content   : local LLM (Ollama, Qwen) → caption, hashtags, headline, image brief
      creative  : ImagePromptBuilder → GPU manager → ComfyUI (SDXL Lightning)
                  → PosterComposer (Pillow: real fonts, brand colours, logo, CTA)
                  → PNG/JPEG (+ SVG) saved through storage_backends
  ← progress events (existing WebSocket) → pixel office + Create page
```

* **Text model:** Ollama (`AI_PROVIDER=ollama`, default model `qwen3:8b` Q4 ≈ 5 GB VRAM).
  Structured output via Ollama's JSON-schema `format`, validated, one repair retry.
* **Image model:** ComfyUI (`AI_IMAGE_PROVIDER=comfyui`), SDXL-Lightning 4-step
  checkpoint (OpenRAIL++, commercial use allowed). Workflows are JSON files in
  `app/ai/providers/comfyui/workflows/`, not hard-coded logic.
* **GPU (RTX 4060 8 GB):** both models do not fit together. A process-wide GPU
  lock runs one model at a time; before an image job Ollama is told to unload
  (`keep_alive: 0`), after it ComfyUI is told to free memory (`/free`). CUDA
  OOM → retry once at a smaller resolution, then a clear error.
* **Research:** DuckDuckGo HTML or a self-hosted SearXNG for search, `httpx` +
  BeautifulSoup for page text, optional Playwright for JS pages. Only URLs that
  were actually fetched/found can appear as sources — the LLM's source list is
  filtered against them.
* **Posters:** the image model never draws text. Pillow renders headline,
  subtitle, CTA button, logo and brand colours on the generated background
  (layouts: `bottom_band`, `left_panel`, `centered`, `top_banner`; ratios 1:1,
  4:5, 1.91:1, 16:9, 9:16).
* **Model status:** `GET /api/v1/models/status` returns availability, loading
  state and GPU memory only — no URLs, ports, keys or file paths.

## 3. Decisions

* OpenAI and Gemini providers, settings and dependencies are removed.
* The Claude provider stays as an **opt-in** text provider (`AI_PROVIDER=claude`);
  it is never used as an automatic fallback. Default is `ollama`.
* `MOCK_MODE=true` keeps every test offline (mock text, mock search, a locally
  drawn gradient background + real poster composition).

## 4. Phases

1. Provider layer: Ollama client/provider, LLM manager, prompt manager; remove OpenAI/Gemini.
2. ComfyUI client, workflow manager, image provider, GPU manager.
3. Poster composer (Pillow + SVG export), fonts (Poppins, OFL).
4. Research engine (search, fetch, extract, source filtering).
5. Orchestration: CAMPAIGN plan, creative agent → posters, regeneration, re-render with edited text.
6. API: model status, poster options/regenerate/render/download.
7. Frontend: Create page (topic → research → post → poster), sources, model status, downloads.
8. Docs + install guides; tests for every part (mock + fake HTTP servers).

## 5. Verification limits

The build container has no GPU, Ollama or ComfyUI. Integrations are tested
against fake HTTP servers that follow the documented Ollama / ComfyUI APIs.
**Real inference for each model must be run once on the RTX 4060 machine**
(steps in `AMY-Deployment/docs/LOCAL_AI_SETUP.md`) before the migration is
called complete.
