# Aqar — Egyptian apartment listings app
Read docs/PRD.md before any task.

## Stack
- Backend: Frappe v15 app `aqar` (apps/aqar). MariaDB. Redis/RQ jobs.
- Frontend: Vue 3 + Vite + TS + Tailwind + frappe-ui in /frontend. RTL Arabic first.
- Mobile: PWA, then Capacitor.

## Rules
- Property Unit = the real apartment; Listing = one advertiser's offer. Search returns Units.
- All AI calls go through aqar/ai/ (one module per provider) and run in background jobs.
- Never call external APIs in request handlers; enqueue.
- Whitelisted APIs live in aqar/api/<area>.py and validate input.
- UI copy in Egyptian Arabic; code and comments in English.
- Write pytest/FrappeTestCase tests for every API and for dedup scoring.

## Commands
- docker compose -f docker/docker-compose.yml up   (Desk :8000/app, frontend :8080/aqar)
- bench start | bench --site aqar.local run-tests --app aqar
- cd frontend && npm run dev | npm run build   (build writes into apps/aqar/aqar/public/frontend + www/aqar.html)
- Frontend route is /aqar, never /app (that is Frappe Desk).
