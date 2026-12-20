"""Background job behind listing.parse: speech-to-text, then Claude extraction.

Progress goes to the advertiser over socket.io (event `aqar_listing_parse`) and
is also stored on the Listing, so the app can poll listing.parse_status instead.
"""

import frappe

from aqar.ai import stt
from aqar.ai import usage as ai_usage
from aqar.listings import extraction
from aqar.media import storage

REALTIME_EVENT = "aqar_listing_parse"
# Shown to the user; the real error goes to the Error Log.
FAILED_MESSAGE = "معرفناش نقرا الإعلان دلوقتي. جرّب تاني، أو كمّل البيانات بإيدك."
EMPTY_MESSAGE = "مسمعناش كلام في التسجيل. سجّل تاني أو اكتب الإعلان."


def _set_status(doc, status: str, error: str | None = None):
	doc.db_set({"parse_status": status, "parse_error": error}, update_modified=False, commit=True)
	frappe.publish_realtime(
		REALTIME_EVENT,
		{"listing": doc.name, "status": status, "error": error},
		user=frappe.db.get_value("App User", doc.advertiser, "user"),
	)


def parse_listing(listing: str, append_text: str | None = None, audio_url: str | None = None):
	"""Transcribe `audio_url` (if any), extract fields from all text, store the draft."""
	with ai_usage.context("listing_parse", "Listing", listing):
		_parse_listing(listing, append_text, audio_url)


def _parse_listing(listing: str, append_text: str | None, audio_url: str | None):
	doc = frappe.get_doc("Listing", listing)
	try:
		new_text = (append_text or "").strip()
		if audio_url:
			_set_status(doc, "transcribing")
			audio, filename, content_type = storage.read_bytes(audio_url)
			heard = stt.transcribe(audio, filename, content_type)
			if not heard and not new_text:
				_set_status(doc, "failed", EMPTY_MESSAGE)
				return
			doc.transcript = "\n".join(filter(None, [doc.transcript, heard]))
			new_text = "\n".join(filter(None, [new_text, heard]))

		_set_status(doc, "extracting")
		previous = frappe.parse_json(doc.ai_json) if doc.ai_json else None
		role = frappe.db.get_value("App User", doc.advertiser, "role")
		draft, usage = extraction.extract(
			new_text,
			doc.purpose,
			role if role in ("owner", "broker") else None,
			previous=previous,
		)
		apply_draft(doc, draft)
		doc.ai_json = frappe.as_json({**draft, "_usage": usage})
		doc.follow_up_questions = frappe.as_json(extraction.follow_up_questions(draft))
		doc.parse_status = "done"
		doc.parse_error = None
		doc.flags.ignore_permissions = True
		doc.save()
		frappe.db.commit()
		_set_status(doc, "done")
	except Exception:  # noqa: BLE001 -- any failure must end as "failed", not a stuck job
		frappe.db.rollback()
		frappe.log_error(
			title=f"Listing parse failed: {listing}", reference_doctype="Listing", reference_name=listing
		)
		_set_status(frappe.get_doc("Listing", listing), "failed", FAILED_MESSAGE)


def apply_draft(doc, draft: dict):
	"""Copy the offer fields onto the draft Listing so the Desk shows them too."""
	for field in ("price_egp", "deposit_egp", "payment"):
		if draft.get(field) is not None:
			doc.set(field, draft[field])
	if draft.get("furnished") is not None:
		doc.furnished = int(draft["furnished"])
	if draft.get("advertiser_role"):
		doc.advertiser_role = draft["advertiser_role"]
	if draft.get("title"):
		doc.title = draft["title"]
	if draft.get("description"):
		doc.description = draft["description"]
