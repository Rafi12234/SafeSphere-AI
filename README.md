# SafeSphere AI

Bangladesh-first AI-assisted safety and evidence platform for authorized Facebook Pages. Next.js + FastAPI + PostgreSQL. Private hackathon prototype now; future multi-tenant commercial product designed for 500K–1M accessible comments per post, not yet benchmarked.

**Read the [authoritative engineering handbook](docs/engineering/README.md)**. Start with [current state](docs/engineering/02_CURRENT_STATE.md), [system architecture](docs/engineering/03_ARCHITECTURE.md), and [implementation roadmap/status](docs/engineering/16_IMPLEMENTATION_PLAN.md). All old engineering documentation is superseded. The [unified batch workflow](docs/engineering/18_UNIFIED_BATCH_WORKFLOW.md) is the accepted next design: one-click analysis, sequential historical pages with parallel modality work inside each page, automatic change monitoring. It is not implemented yet.

## Current reality

Real Page OAuth, posts and text/image/GIF/video comment retrieval verified in the team-controlled environment; video playback via authorized streaming. PostgreSQL 0009 schema applied directly; durable worker, stored timeline, comment versions/outbox, revocable sessions, optional author metadata, shared gateway and bounded reconciliation implemented. Local ingestion/versioning and bounded refresh verified; see current state for exact remaining tests. Real A1–A5, RAG, MCP, permanent media storage, messaging, evidence reports, billing and public access are planned. Current scans are explicitly fictional; no AI inference. Never use demo evidence as real.

## Local development

Use existing virtual environment and secrets, or create one for a fresh clone. Backend: `cd backend`, `python -m pip install -r requirements.txt`, `python -m uvicorn app.main:app --reload --no-access-log`. Frontend: `cd frontend`, `npm ci`, `npm run dev`. See [setup, flags, deployment and privacy](docs/engineering/14_SECURITY_AND_OPERATIONS.md). The worker runs separately via `python -m app.ingestion_worker` only after approved activation. Do not share credentials or commit env files.

Existing DB: never reimport baseline, no autogenerate/create_all. Reviewed direct SQL equivalent to migrations preferred in production; [database procedure](docs/engineering/04_DATABASE.md). Fresh DB: import baseline once and apply reviewed versions. CI uses disposable PostgreSQL, pytest and Next.js build. Feature changes via PR, tests and merge to main.

## Public legal information

[Privacy Policy](docs/privacy-policy.md) · [Terms](docs/terms-of-service.md) · [Data deletion](docs/data-deletion.md) · [Legal & support](docs/index.md). These pages describe current prototype; keep URLs for Meta. GitHub Pages deployment main /docs requires owner configuration; verify published HTTPS URLs. Engineering docs are excluded from generated legal site (not private within repository). Public Meta permission approval is deferred, not bypassed.

Repository: https://github.com/Rafi12234/SafeSphere-AI

## Private hackathon quick start
Use the short backend/.env.example and [local quick start](docs/engineering/HACKATHON_QUICKSTART.md). Advanced deployments retain backend/.env.advanced.example. Hackathon uses actual Gemini on fixed synthetic samples, not raw Facebook analysis.
