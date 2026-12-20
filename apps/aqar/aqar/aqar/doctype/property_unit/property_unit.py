# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from aqar.utils import geohash


class PropertyUnit(Document):
	def validate(self):
		self.validate_location()
		for field in ("area_sqm", "bedrooms", "bathrooms"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))

	def validate_location(self):
		has_lat, has_lng = self.lat not in (None, ""), self.lng not in (None, "")
		if has_lat != has_lng:
			frappe.throw(_("Set both latitude and longitude, or neither"))
		if not has_lat or (not self.lat and not self.lng):
			self.geohash7 = None
			return
		try:
			self.geohash7 = geohash.encode(float(self.lat), float(self.lng), 7)
		except ValueError as e:
			frappe.throw(str(e))

	def on_update(self):
		from aqar.search.sync import enqueue_sync

		enqueue_sync({self.name})

	def after_delete(self):
		from aqar.search.sync import enqueue_sync

		enqueue_sync({self.name})
