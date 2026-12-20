"""PWA files that must live under /m: the service worker and the web app manifest.

A service worker only controls pages at or below its own URL, and the built
files sit under /assets/aqar/frontend/. So /m/sw.js is served from here (the
built file, read from disk) with no-cache headers, and /m/manifest.webmanifest
is built from App Settings, so the app's name and colours can change without a
deploy (the app name and domain are still an open PRD question).
"""

import os

import frappe
from werkzeug.wrappers import Response

# The display name until App Settings > App Name is set. Placeholder, not a decision.
PLACEHOLDER_NAME = "عقار"
DEFAULT_THEME = "#0f766e"
DEFAULT_BACKGROUND = "#ffffff"
ICON_BASE = "/assets/aqar/frontend/icons"

SW_ENDPOINT = "aqar-pwa/sw.js"
MANIFEST_ENDPOINT = "aqar-pwa/manifest.webmanifest"
ROUTE_RULES = [
	{"from_route": "/m/sw.js", "to_route": SW_ENDPOINT},
	{"from_route": "/m/manifest.webmanifest", "to_route": MANIFEST_ENDPOINT},
]


def app_identity() -> dict:
	"""Name and colours of the installable app, from App Settings with placeholders."""
	s = frappe.get_cached_doc("App Settings")
	name = (s.get("app_name") or "").strip() or PLACEHOLDER_NAME
	return {
		"name": name,
		"short_name": (s.get("app_short_name") or "").strip() or name,
		"theme_color": s.get("theme_color") or DEFAULT_THEME,
		"background_color": s.get("background_color") or DEFAULT_BACKGROUND,
	}


def manifest() -> dict:
	ident = app_identity()
	return {
		"id": "/m/",
		"name": ident["name"],
		"short_name": ident["short_name"],
		"description": "اعرض شقتك في دقيقة، ودوّر على شقة من غير تكرار.",
		"lang": "ar",
		"dir": "rtl",
		"start_url": "/m/?source=pwa",
		"scope": "/m/",
		"display": "standalone",
		"orientation": "portrait",
		"theme_color": ident["theme_color"],
		"background_color": ident["background_color"],
		"categories": ["lifestyle", "business"],
		"icons": [
			{"src": f"{ICON_BASE}/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
			{"src": f"{ICON_BASE}/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
			{
				"src": f"{ICON_BASE}/maskable-512.png",
				"sizes": "512x512",
				"type": "image/png",
				"purpose": "maskable",
			},
		],
		"shortcuts": [
			{
				"name": "اعرض شقتك",
				"url": "/m/sell",
				"icons": [{"src": f"{ICON_BASE}/icon-192.png", "sizes": "192x192"}],
			},
			{
				"name": "دوّرلي",
				"url": "/m/requests/new",
				"icons": [{"src": f"{ICON_BASE}/icon-192.png", "sizes": "192x192"}],
			},
		],
	}


def service_worker_path() -> str:
	return frappe.get_app_path("aqar", "public", "frontend", "sw.js")


class PWARenderer:
	"""Website page renderer (hooks.page_renderer) for /m/sw.js and /m/manifest.webmanifest."""

	def __init__(self, path=None, http_status_code=None):
		self.path = (path or "").strip("/ ")

	def can_render(self) -> bool:
		return self.path in (SW_ENDPOINT, MANIFEST_ENDPOINT)

	def render(self) -> Response:
		if self.path == MANIFEST_ENDPOINT:
			return Response(
				frappe.as_json(manifest(), indent=None),
				mimetype="application/manifest+json",
				headers={"Cache-Control": "public, max-age=3600"},
			)
		path = service_worker_path()
		if not os.path.exists(path):
			# Dev server or a build without the PWA: a 404 makes the browser drop any old worker.
			return Response("// no service worker in this build\n", status=404, mimetype="text/javascript")
		with open(path, "rb") as f:
			body = f.read()
		return Response(
			body,
			mimetype="text/javascript",
			# Browsers must re-check the worker on every load or updates get stuck.
			headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Service-Worker-Allowed": "/m/"},
		)
