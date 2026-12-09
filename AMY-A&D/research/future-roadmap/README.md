# Future roadmap

| # | Item | Why | Depends on |
|---|---|---|---|
| 1 | Authentication (token/session) | S-2; required before shared deployment | — |
| 2 | PostgreSQL store + Alembic baseline | Data survives restarts; multi-replica | — |
| 3 | Review / approve / schedule UI | API exists; operator needs it in the UI | — |
| 4 | Verify real providers with keys (Claude first) | Real mode untested | Keys, budget approval |
| 5 | Store competitor/keyword results | Endpoints return `[]` (TD-11) | 2 |
| 6 | NL publish/schedule with post selection | TD-04/05 | 3 |
| 7 | Durable job queue + WS pub/sub | Scale-out | 2 |
| 8 | AWS Bedrock provider | Owner's SLM goal | AWS account, model choice |
| 9 | LinkedIn OAuth + image publishing | Real-mode completeness | LinkedIn app approval |
| 10 | Analytics agent | Currently a stub | LinkedIn analytics access |
