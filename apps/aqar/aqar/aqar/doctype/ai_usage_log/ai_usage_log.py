# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class AIUsageLog(Document):
	"""One AI provider call with its tokens and cost (written by aqar.ai.usage)."""
