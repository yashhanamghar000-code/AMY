# AI research

## Provider strategy
* **Now:** Claude (`claude-opus-5-5` default, configurable via `CLAUDE_MODEL`) through `app/ai`.
* **Optional:** OpenAI (text + images), Gemini (text; optional dependency, unverified live).
* **Future:** AWS Bedrock-hosted model (e.g. an SLM or Claude on Bedrock).
  The `AIProvider` interface (`generate_text`, `generate_json`) is the contract
  a Bedrock provider must implement. **Not implemented yet.**

## Evaluation to do (needs keys/budget approval)
1. Same prompts across providers: structured-output validity rate, latency, cost per post.
2. Effort level sweep for Claude (`CLAUDE_EFFORT` low/medium/high) on post quality.
3. Small-model candidate on Bedrock for drafting vs a frontier model for research.

## Prompt library
`prompt-library/` holds the original placeholder prompt files. Real prompts are
in `AMY-backend/app/agents/<agent>/prompts.py`.
