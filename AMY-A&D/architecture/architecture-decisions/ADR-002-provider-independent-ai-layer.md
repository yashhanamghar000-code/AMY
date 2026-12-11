# ADR-002 — Provider-independent AI layer, Claude as default

**Status:** Accepted (2026-12-09) · provider list superseded by [ADR-012](ADR-012-local-ai-models.md) (OpenAI/Gemini removed; Ollama + ComfyUI default)

## Context
Agents called the OpenAI SDK directly. The owner wants Claude now, the option
of OpenAI/Gemini, a future AWS Bedrock-hosted model, and the vendor hidden from users.

## Decision
* `app/ai/interfaces.py`: `AIProvider` (`generate_text`, `generate_json`) and
  `ImageProvider` (`generate_image`) + normalized `AIResponse`.
* `app/ai/factory.py`: registry keyed by `AI_PROVIDER` / `AI_IMAGE_PROVIDER`.
* `app/ai/manager.py`: single entry point with timeout, retry, metadata-only logging.
* Providers: Claude (default, `anthropic` SDK), OpenAI (existing logic), Gemini
  (optional dependency), Mock; Bedrock reserved but **not implemented**.
* Errors are vendor-neutral; health/settings endpoints never name the vendor.
* Images are a separate provider because Claude has no image generation.

## Consequences
+ Swapping vendors = configuration change; adding one = one class + one registry line (OCP).
+ Agents are testable with the mock provider.
− Provider-specific features (e.g. citations, effort levels) are exposed only
  through config, not per call. Lowest-common-denominator interface by design.
− Real-mode behaviour per vendor still needs verification with real keys.

## Alternatives
LangChain/LiteLLM-style wrapper (rejected: extra dependency and abstraction
churn for 2 methods); OpenAI-compatible shim for all vendors (rejected: loses
structured-output and tool fidelity).
