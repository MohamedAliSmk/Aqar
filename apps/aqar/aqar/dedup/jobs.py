"""Background job behind listing.check_duplicates.

1. pHash every photo of the draft that doesn't have one yet (downloads from R2).
2. Embed the title + description (if an embeddings provider is set up).
3. Run the duplicate check and store the result on the Listing.

Progress goes to the advertiser over socket.io (event `aqar_listing_dedup`) and
is stored on the Listing, so the app can poll listing.dedup_status instead.
"""

import frappe

from aqar.ai import embeddings
from aqar.ai import usage as ai_usage
from aqar.dedup import engine, phash
from aqar.media import storage

REALTIME_EVENT = "aqar_listing_dedup"
FAILED_MESSAGE = "معرفناش نفحص الإعلان دلوقتي. جرّب تاني كمان شوية."
BAD_IMAGE_MESSAGE = "صورة من الصور مش مفهومة. غيّرها وجرّب تاني."


class BadImage(Exception):
	pass


def _set_status(doc, status: str, error: str | None = None):
	doc.db_set({"dedup_status": status, "dedup_error": error}, update_modified=False, commit=True)
	frappe.publish_realtime(
		REALTIME_EVENT,
		{"listing": doc.name, "status": status, "error": error},
		user=frappe.db.get_value("App User", doc.advertiser, "user"),
	)


def hash_images(listing: str):
	"""Fill phash / phash_hex / width / height for photos that don't have them."""
	for row in engine.listing_phashes(listing):
		if row.phash is not None:
			continue
		file_url = frappe.db.get_value("Listing Image", row.name, "file_url")
		content, _name, _type = storage.read_bytes(file_url)
		try:
			value, width, height = phash.compute(content)
		except ValueError as e:
			raise BadImage(file_url) from e
		frappe.db.sql(
			"""update `tabListing Image` set phash = %s, phash_hex = %s, width = %s, height = %s
			where name = %s""",
			(phash.to_signed(value), phash.to_hex(value), width, height, row.name),
		)


def embed_description(doc, data: dict):
	text = "\n".join(filter(None, [data.get("title"), data.get("description")]))
	try:
		with ai_usage.context("dedup_embedding", "Listing", doc.name):
			vector = embeddings.embed(text)
	except Exception:  # noqa: BLE001 -- the description signal is optional; score without it
		frappe.log_error(title=f"Listing embedding failed: {doc.name}", reference_doctype="Listing")
		vector = None
	doc.db_set("description_embedding", frappe.as_json(vector) if vector else None, update_modified=False)


def check_listing(listing: str, checked_hash: str):
	"""Run the duplicate check for a draft. `checked_hash` guards against stale jobs."""
	doc = frappe.get_doc("Listing", listing)
	if doc.status != "draft" or doc.dedup_checked_hash != checked_hash:
		return  # the draft was published or re-submitted since this job was queued
	try:
		_set_status(doc, "running")
		data = frappe.parse_json(doc.review_data)
		hash_images(listing)
		embed_description(doc, data)
		doc.reload()
		result = engine.evaluate(doc, data)
		doc.db_set(
			{
				"dedup_result": frappe.as_json(result),
				"dedup_score": result["score"],
				"dedup_status": "done",
				"dedup_error": None,
			},
			update_modified=False,
		)
		frappe.db.commit()
		_set_status(doc, "done")
	except BadImage:
		frappe.db.rollback()
		_set_status(frappe.get_doc("Listing", listing), "failed", BAD_IMAGE_MESSAGE)
	except Exception:  # noqa: BLE001 -- any failure must end as "failed", not a stuck job
		frappe.db.rollback()
		frappe.log_error(
			title=f"Listing dedup failed: {listing}", reference_doctype="Listing", reference_name=listing
		)
		_set_status(frappe.get_doc("Listing", listing), "failed", FAILED_MESSAGE)
