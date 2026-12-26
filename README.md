# Vidalio AI — MVP v0.2 (local demo)

AI Agent platform for creators: dashboard, agents, video editor UI, social scheduler queue, voice assistant, pricing/plans, local auth + tasks.

## Run
```bash
cd ~/workspace/nexora-ai
python3 backend/server.py
# open http://localhost:8765
```
Demo login: `demo@vidalio.ai` / `demo1234` (local demo only — change/remove before any public use)

Optional: `PORT=9000 python3 backend/server.py`

## What works now
- Polished responsive landing + dashboard (stats, demo chart)
- Register / login / logout (SQLite, PBKDF2-hashed passwords, hashed session tokens)
- 6 agents, task CRUD (create, list, mark done, delete)
- Video editor UI: local file preview, format/template/captions/voice/music options -> render task queue
- Scheduler UI: YouTube/Instagram/Facebook/TikTok demo queue with date/time
- Voice assistant: browser SpeechRecognition + speechSynthesis where supported, text fallback -> creates task
- Pricing plans + demo plan switching (no real payment)

## API
GET /api/health, /api/agents, /api/plans, /api/me, /api/tasks, /api/stats
POST /api/auth/register, /api/auth/login, /api/auth/logout, /api/tasks, /api/subscribe, /api/voice/command
PATCH /api/tasks/<id>  DELETE /api/tasks/<id>
Auth: `Authorization: Bearer <token>`

## Honest limitations
- Local demo only. No external deployment, no spending, no API keys used.
- No real social posting: YouTube/Meta/TikTok need official API + app review + each user OAuth consent.
- No real payments: Stripe needs business/payment account + approval.
- Video "render" is a queued task; real FFmpeg render pipeline is Phase 2.
- Mobile apps not built yet (Phase 4: React Native/Flutter + store accounts).
- SQLite demo DB at database/nexora.db (gitignored). Do not use demo credentials in production.

## Structure
frontend/index.html | backend/server.py (stdlib only) | database/schema.sql | docs/ROADMAP.md

## Production launch pack
Dockerfile, docker-compose.yml, .env.example, render.yaml (demo only),
Caddyfile.example, scripts/backup.sh, guides in docs/production/
(start with docs/production/07-launch-checklist-roman-urdu.md).
Not deployed publicly yet; hosting/domain/payment/API accounts are Bilal-only steps.

## Brand / Domain note
Brand name: **Vidalio AI** (Bilal chose option 5, 2026-12-27). Technical folder remains `~/workspace/nexora-ai`.
Domain `vidalio.com` availability is **not confirmed** — check at a registrar before purchase; do not assume it is available.
