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
