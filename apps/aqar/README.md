# aqar (Frappe app)

Backend for Aqar. See the repository root README for how to run it.

- `aqar/api/<area>.py` whitelisted APIs (validate input)
- `aqar/ai/` one module per AI provider, called only from background jobs
- `aqar/www/aqar.py` serves the built Vue frontend at `/aqar`
