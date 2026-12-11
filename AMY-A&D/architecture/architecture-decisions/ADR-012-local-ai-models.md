# ADR-012 — Local AI models (Ollama + ComfyUI) as the default

**Status:** Accepted (2026-12-11) · amends [ADR-002](ADR-002-provider-independent-ai-layer.md)

## Context
The owner wants no API keys and no per-call cost: research analysis, posts and
poster images must run on their own GPU (RTX 4060 Laptop, 8 GB). OpenAI and
Gemini must be removed, with no paid fallback and no hidden external AI call.
The provider-independent layer from ADR-002 must stay.

## Decision
* Text: **Ollama** serving an open-weight chat model (default `qwen3:8b`, Q4).
  Structured output via Ollama's JSON-schema `format`, validated in AMY, with
  one repair round.
* Images: **ComfyUI** running **SDXL-Lightning 4-step** (OpenRAIL++), driven
  by versioned JSON workflow templates; a standard SDXL workflow is included.
* Posters are composed by AMY (Pillow + SVG) on top of the generated image, so
  text is always sharp and on-brand (diffusion models render text poorly).
* Research is done by AMY itself (DuckDuckGo/SearXNG search + page extraction
  with an SSRF guard); the model only analyses material it is given, and cited
  sources are filtered to what was really fetched.
* A **GPU manager** serialises GPU work per process and unloads one model
  before loading the other (8 GB cannot hold both).
* OpenAI and Gemini providers, SDK dependency and settings are deleted. Claude
  stays as an explicit opt-in provider (`AI_PROVIDER=claude`), never a fallback.
* Model names may be shown to workspace admins on the Models page (they run
  the machine); other users see only availability. URLs/paths are never sent.

## Consequences
+ Zero marginal cost; data stays on the machine; works offline except research.
+ Models are swappable by configuration (`OLLAMA_MODEL`, `COMFYUI_CHECKPOINT`,
  `COMFYUI_WORKFLOW`); new workflows are JSON files, no code.
− Quality and speed depend on the local GPU; an 8 GB card runs one model at a time
  (model switch adds seconds).
− One GPU job at a time per process: throughput is limited; hosting needs a GPU
  server ([LOCAL_AI_SETUP §8](../../../AMY-Deployment/docs/LOCAL_AI_SETUP.md)).
− Real inference cannot run in CI; covered by fake-server tests plus an opt-in
  live check (`scripts/check_local_ai.py`, `tests/live`).

## Alternatives considered
llama.cpp server / vLLM (vLLM needs more VRAM; llama.cpp needs manual model
management — Ollama gives pull/unload/status APIs); diffusers in-process
(ties GPU memory to the API process and adds torch to the backend image —
ComfyUI isolates it); FLUX models (better image text, but heavier: on 8 GB only quantised
variants run, and slowly); keeping a paid fallback (rejected by the owner).
