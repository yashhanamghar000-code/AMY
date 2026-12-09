# Technical research

| Topic | Notes / decision |
|---|---|
| Monorepo layout | ADR-001 |
| AI provider abstraction | ADR-002; Claude via official `anthropic` SDK (structured outputs, web search tool, streaming) |
| Persistence | PostgreSQL + pgvector prepared (24 tables); runtime still in-memory (ADR-005) |
| Real-time updates | WebSocket broadcast + polling fallback in UI |
| Voice | Browser Web Speech API today; backend STT/TTS/wake-word are placeholders |
| LinkedIn | REST `/rest/posts` text publishing; images and OAuth flow not implemented |
| Scaling | See `../../system-design/SYSTEM_DESIGN.md` |
