"""AI providers live here, one module per provider (e.g. claude.py, gemini.py).

Rules (see CLAUDE.md): never call these from a request handler; enqueue a
background job with frappe.enqueue and call the provider from the job.
"""
