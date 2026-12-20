# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import hashlib

from frappe.model.document import Document


def device_name(token: str) -> str:
	"""FCM tokens are longer than a Data field; name the row by their hash."""
	return hashlib.sha256(token.encode()).hexdigest()[:40]


class PushDevice(Document):
	def autoname(self):
		self.name = device_name(self.token)
