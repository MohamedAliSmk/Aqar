"""Install/migrate hooks: roles, composite indexes and the BIGINT pHash column.

Everything here is idempotent; it runs after every `bench migrate`.
"""

import frappe

# role -> desk access. App users are Website Users; only the ops team uses Desk.
ROLES = {
	"Seeker": 0,
	"Advertiser": 0,
	"Ops Agent": 1,
}

# (doctype, index name, columns). Single-column indexes live in the DocType JSON
# (search_index); these need more than one column, which the JSON can't express.
COMPOSITE_INDEXES = [
	("Property Unit", "geohash7_bedrooms_area", ["geohash7", "bedrooms", "area_sqm"]),
	("Listing", "status_purpose", ["status", "purpose"]),
]

# Unique constraints that are a business rule, not just a speed-up.
UNIQUE_INDEXES = [
	("Favorite", "unique_user_unit", ["user", "unit"]),
]


def after_install():
	after_migrate()


def after_migrate():
	ensure_roles()
	ensure_indexes()
	ensure_phash_column()
	ensure_dawarly_kanban()


def ensure_roles():
	# DocType sync may create these roles first (with desk access), so also fix existing ones.
	for role, desk_access in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
				ignore_permissions=True
			)
		elif frappe.db.get_value("Role", role, "desk_access") != desk_access:
			frappe.db.set_value("Role", role, "desk_access", desk_access)


def ensure_indexes():
	for doctype, name, columns in COMPOSITE_INDEXES:
		frappe.db.add_index(doctype, columns, index_name=name)
	for doctype, name, columns in UNIQUE_INDEXES:
		frappe.db.add_unique(doctype, columns, constraint_name=name)


def ensure_phash_column():
	"""Add `tabListing Image`.phash as signed BIGINT.

	Not a DocType field on purpose: Frappe v15 maps Int to int(11), which would
	truncate a 64-bit pHash, and migrate would keep resetting the column type.
	Python converts unsigned <-> signed before storing (see the dedup module);
	BIT_COUNT(a ^ b) gives the same Hamming distance on the signed values.
	"""
	frappe.db.sql_ddl("ALTER TABLE `tabListing Image` ADD COLUMN IF NOT EXISTS `phash` BIGINT NULL")
	frappe.db.sql_ddl("CREATE INDEX IF NOT EXISTS `phash` ON `tabListing Image` (`phash`)")


DAWARLY_BOARD = "دوّرلي"
# Kanban column -> indicator colour. Columns are the Search Request statuses.
DAWARLY_COLUMNS = {
	"new": "Gray",
	"paid": "Orange",
	"searching": "Yellow",
	"shortlisted": "Blue",
	"viewing": "Purple",
	"closed_won": "Green",
	"closed_lost": "Red",
	"refunded": "Pink",
}
DAWARLY_CARD_FIELDS = ["summary", "assigned_to", "sla_due", "budget_max"]


def ensure_dawarly_kanban():
	"""The ops team's دوّرلي board in Desk: one column per request status.

	Dragging a card saves the request, so the status machine and its guards
	(see search_request.py) apply to the board too.
	"""
	if frappe.db.exists("Kanban Board", DAWARLY_BOARD):
		return
	frappe.get_doc(
		{
			"doctype": "Kanban Board",
			"kanban_board_name": DAWARLY_BOARD,
			"reference_doctype": "Search Request",
			"field_name": "status",
			"private": 0,
			"show_labels": 1,
			"fields": frappe.as_json(DAWARLY_CARD_FIELDS, indent=None),
			"columns": [
				{"column_name": status, "status": "Active", "indicator": colour}
				for status, colour in DAWARLY_COLUMNS.items()
			],
		}
	).insert(ignore_permissions=True)
