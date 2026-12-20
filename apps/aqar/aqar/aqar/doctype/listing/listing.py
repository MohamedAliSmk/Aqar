# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, today

from aqar import settings
from aqar.ai import usage as ai_usage

MAX_IMAGES = 20
# Listings that count toward the free listing limit ("review" waits for dedup ops).
LIVE_STATUSES = ("active", "review")


class Listing(Document):
	def validate(self):
		for field in ("price_egp", "deposit_egp"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))
		self.validate_images()
		if not self.is_new():
			# Usage rows are the source of truth; a stale in-memory value must not overwrite them.
			self.ai_cost_egp = ai_usage.listing_cost(self.name)
		# review -> active is ops approving a listing that was already counted.
		before = self.get_doc_before_save()
		if self.status in LIVE_STATUSES and (not before or before.status not in LIVE_STATUSES):
			self.check_free_listing_limit()
		if self.status == "active" and not self.expires_on:
			self.expires_on = add_days(today(), int(settings.get("listing_expiry_days")))

	def validate_images(self):
		if len(self.images) > MAX_IMAGES:
			frappe.throw(_("A listing can have at most {0} images").format(MAX_IMAGES))
		covers = [img for img in self.images if img.is_cover]
		if len(covers) > 1:
			frappe.throw(_("Only one image can be the cover"))
		if self.images and not covers:
			self.images[0].is_cover = 1

	def check_free_listing_limit(self):
		if self.flags.ignore_listing_limit:
			return
		limit = int(settings.get("free_listing_limit"))
		active = frappe.db.count(
			"Listing",
			{"advertiser": self.advertiser, "status": ["in", LIVE_STATUSES], "name": ["!=", self.name]},
		)
		if active >= limit:
			frappe.throw(
				_("عندك {0} إعلانات نشطة، وده الحد المجاني. وقّف إعلان قديم الأول.").format(active),
				title=_("Free listing limit"),
			)

	def on_update(self):
		if self.has_value_changed("status") or self.has_value_changed("advertiser"):
			self._refresh_counts()
		if self.has_value_changed("status") or self.has_value_changed("unit"):
			self._refresh_canonical()
		self._sync_search()
		self._match_requests()

	def _match_requests(self):
		"""A listing just went live: check it against open دوّرلي requests (background job)."""
		before = self.get_doc_before_save()
		if self.status == "active" and (not before or before.status != "active" or before.unit != self.unit):
			from aqar.dawarly.matching import enqueue_unit_match

			enqueue_unit_match(self.unit)

	def _sync_search(self):
		"""Re-index the unit(s) when a live listing changed (drafts never reach search)."""
		from aqar.search.sync import enqueue_sync

		before = self.get_doc_before_save()
		if self.status != "active" and (not before or before.status != "active"):
			return
		enqueue_sync({self.unit, before.unit if before else None})

	def _refresh_canonical(self):
		from aqar.dedup.units import refresh_canonical

		before = self.get_doc_before_save()
		for unit in {self.unit, before.unit if before else None} - {None, ""}:
			refresh_canonical(unit)

	def after_delete(self):
		self._refresh_counts()
		if self.unit:
			from aqar.search.sync import enqueue_sync

			enqueue_sync({self.unit})

	def _refresh_counts(self):
		advertisers = {self.advertiser}
		before = self.get_doc_before_save()
		if before:
			advertisers.add(before.advertiser)
		for name in filter(None, advertisers):
			if frappe.db.exists("App User", name):
				frappe.get_doc("App User", name).refresh_active_listings_count()
