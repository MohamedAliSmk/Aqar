"""Keep the Meilisearch index in step with units and listings.

Listing and Property Unit controllers call enqueue_sync() on every change that
can affect search (status, price, unit, location...). The job rebuilds the
unit's document from the database after the transaction commits, so it never
indexes half-saved data. Without Meilisearch configured nothing is queued:
search then runs on the SQL fallback, which reads the database directly.

Full rebuild (e.g. after restoring a backup or changing SETTINGS):
  bench --site <site> execute aqar.search.sync.reindex_all
"""

import frappe

from aqar.search import documents, meili

BATCH = 500


def enqueue_sync(units):
	"""Queue a sync for each unit once per request, after the transaction commits.

	Not frappe.enqueue(deduplicate=True): it skips a job that has already
	started, which could index the state from before this change.
	"""
	if not meili.configured():
		return
	queued = frappe.local.flags.setdefault("aqar_search_sync", set())
	for unit in sorted({u for u in units if u} - queued):
		queued.add(unit)
		frappe.enqueue(
			"aqar.search.sync.sync_unit",
			queue="short",
			enqueue_after_commit=True,
			unit=unit,
		)


def sync_unit(unit: str):
	"""Upsert the unit's document, or remove it when it's no longer searchable."""
	meili.ensure_index()
	doc = documents.unit_document(unit)
	if doc:
		return meili.upsert([doc])
	return meili.delete([unit])


def reindex_all(wait: bool = True) -> int:
	"""Rebuild the whole index from the database. Returns the number of units indexed."""
	meili.ensure_index()
	task = meili.delete_all()
	if wait:
		meili.wait_for(task)
	units = frappe.db.sql_list(
		"""select distinct u.name from `tabProperty Unit` u
		join `tabListing` l on l.unit = u.name and l.status = 'active'
		where u.status = 'active'"""
	)
	count = 0
	for i in range(0, len(units), BATCH):
		docs = [d for d in (documents.unit_document(u) for u in units[i : i + BATCH]) if d]
		if docs:
			task = meili.upsert(docs)
			if wait:
				meili.wait_for(task, timeout=60)
			count += len(docs)
	return count
