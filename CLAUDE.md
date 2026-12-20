# Aqar — Egyptian apartment listings app
Read docs/PRD.md before any task.

## Stack
- Backend: Frappe v15 app `aqar` (apps/aqar). MariaDB. Redis/RQ jobs.
- Frontend: Vue 3 + Vite + TS + Tailwind + frappe-ui in /frontend. RTL Arabic first.
  Served at `/m` (Vue Router base `/m`). Never use `/app`: it is Frappe v15 Desk.
- Mobile: PWA, then Capacitor.

## Rules
- Property Unit = the real apartment; Listing = one advertiser's offer. Search returns Units.
- All AI calls go through aqar/ai/ (one module per provider) and run in background jobs.
- Never call external APIs in request handlers; enqueue.
- Whitelisted APIs live in aqar/api/<area>.py and validate input.
- UI copy in Egyptian Arabic; code and comments in English.
- Write pytest/FrappeTestCase tests for every API and for dedup scoring.
- pHash is unsigned 64-bit: store it as signed BIGINT (convert in aqar/dedup/phash.py),
  in a column added by an after_migrate hook, not a DocType Int field (Int is int(11)).
  Compare with BIT_COUNT(a ^ b).
- Open product questions are at the end of docs/PRD.md; don't hardcode app name,
  domain or launch area until they are decided.

## Commands
- bench start | bench --site aqar.local run-tests --app aqar
- cd frontend && npm run dev | npm run build
