"""PWA: manifest from App Settings, /m/sw.js and manifest routing, boot data."""

import os
import tempfile
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import set_request
from frappe.website.path_resolver import PathResolver
from frappe.website.serve import get_response

from aqar import pwa
from aqar.www import m as m_page


def _settings(**values):
	s = frappe.get_doc("App Settings")
	s.update(values)
	s.save(ignore_permissions=True)
	frappe.clear_document_cache("App Settings", "App Settings")


class TestManifest(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_document_cache("App Settings", "App Settings")

	def test_placeholder_name_until_decided(self):
		_settings(app_name="", app_short_name="", theme_color="", background_color="")
		m = pwa.manifest()
		self.assertEqual(m["name"], pwa.PLACEHOLDER_NAME)
		self.assertEqual(m["short_name"], pwa.PLACEHOLDER_NAME)
		self.assertEqual(m["theme_color"], pwa.DEFAULT_THEME)

	def test_name_and_colours_from_settings(self):
		_settings(app_name="شقتي دوت كوم", app_short_name="شقتي", theme_color="#123456")
		m = pwa.manifest()
		self.assertEqual((m["name"], m["short_name"], m["theme_color"]), ("شقتي دوت كوم", "شقتي", "#123456"))

	def test_installable_shape(self):
		m = pwa.manifest()
		# Chrome's install criteria: name, start_url inside scope, standalone, 192 + 512 icons.
		self.assertEqual(m["scope"], "/m/")
		self.assertTrue(m["start_url"].startswith(m["scope"]))
		self.assertEqual(m["display"], "standalone")
		sizes = {i["sizes"] for i in m["icons"]}
		self.assertTrue({"192x192", "512x512"} <= sizes)
		self.assertIn("maskable", {i["purpose"] for i in m["icons"]})
		self.assertEqual((m["dir"], m["lang"]), ("rtl", "ar"))

	def test_icons_exist_in_the_frontend_source(self):
		root = os.path.join(frappe.get_app_path("aqar"), "..", "..", "..", "frontend", "public", "icons")
		if not os.path.isdir(root):
			self.skipTest("frontend sources are not next to the app (e.g. a production image)")
		for icon in pwa.manifest()["icons"]:
			self.assertTrue(os.path.exists(os.path.join(root, os.path.basename(icon["src"]))), icon["src"])


class TestRouting(FrappeTestCase):
	def tearDown(self):
		frappe.local.request = None

	def resolve(self, path):
		set_request(method="GET", path="/" + path)
		return PathResolver(path).resolve()

	def test_full_request_for_the_manifest(self):
		set_request(method="GET", path="/m/manifest.webmanifest")
		resp = get_response()
		self.assertEqual(resp.status_code, 200)
		self.assertEqual(resp.mimetype, "application/manifest+json")

	def test_sw_and_manifest_go_to_the_pwa_renderer(self):
		for path, endpoint in (
			("m/sw.js", pwa.SW_ENDPOINT),
			("m/manifest.webmanifest", pwa.MANIFEST_ENDPOINT),
		):
			got, renderer = self.resolve(path)
			self.assertEqual(got, endpoint)
			self.assertIsInstance(renderer, pwa.PWARenderer)

	def test_app_routes_still_render_the_spa(self):
		endpoint, renderer = self.resolve("m/unit/abc")
		self.assertEqual(endpoint, "m")
		self.assertNotIsInstance(renderer, pwa.PWARenderer)

	def test_manifest_response(self):
		resp = pwa.PWARenderer(pwa.MANIFEST_ENDPOINT).render()
		self.assertEqual(resp.status_code, 200)
		self.assertEqual(resp.mimetype, "application/manifest+json")
		self.assertEqual(frappe.parse_json(resp.get_data(as_text=True))["scope"], "/m/")

	def test_service_worker_is_never_cached(self):
		with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
			f.write("self.x = 1")
		try:
			with patch("aqar.pwa.service_worker_path", return_value=f.name):
				resp = pwa.PWARenderer(pwa.SW_ENDPOINT).render()
		finally:
			os.unlink(f.name)
		self.assertEqual(resp.status_code, 200)
		self.assertEqual(resp.mimetype, "text/javascript")
		self.assertIn("no-cache", resp.headers["Cache-Control"])
		self.assertEqual(resp.get_data(as_text=True), "self.x = 1")

	def test_missing_service_worker_is_a_404(self):
		with patch("aqar.pwa.service_worker_path", return_value="/nonexistent/sw.js"):
			self.assertEqual(pwa.PWARenderer(pwa.SW_ENDPOINT).render().status_code, 404)


class TestBootData(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def boot(self, env=None, telemetry=1):
		frappe.db.set_single_value("System Settings", "enable_telemetry", telemetry)
		with patch.dict(os.environ, env or {}, clear=False):
			for key in ("FRAPPE_SENTRY_DSN", "AQAR_SENTRY_FRONTEND_DSN"):
				if key not in (env or {}):
					os.environ.pop(key, None)
			ctx = frappe._dict()
			m_page.get_context(ctx)
		return ctx.boot

	def test_app_name_in_boot(self):
		self.assertEqual(self.boot()["app_name"], pwa.app_identity()["name"])

	def test_no_sentry_without_dsn(self):
		self.assertIsNone(self.boot()["sentry"])

	def test_sentry_needs_telemetry_on(self):
		self.assertIsNone(
			self.boot({"FRAPPE_SENTRY_DSN": "https://k@o1.ingest.sentry.io/1"}, telemetry=0)["sentry"]
		)

	def test_frontend_dsn_overrides_backend_dsn(self):
		sentry = self.boot(
			{
				"FRAPPE_SENTRY_DSN": "https://back@o1.ingest.sentry.io/1",
				"AQAR_SENTRY_FRONTEND_DSN": "https://front@o1.ingest.sentry.io/2",
			}
		)["sentry"]
		self.assertEqual(sentry["dsn"], "https://front@o1.ingest.sentry.io/2")
		self.assertEqual(sentry["traces_sample_rate"], 0)
