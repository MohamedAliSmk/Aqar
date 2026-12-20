import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today

from aqar.tests.utils import make_app_user, make_listing, make_unit


class DocTypeTestCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("aqar_doctype_test")
		self.addCleanup(frappe.db.rollback, save_point="aqar_doctype_test")


class TestAppUser(DocTypeTestCase):
	def test_phone_is_normalised_and_unique(self):
		doc = frappe.get_doc({"doctype": "App User", "phone": "01223334455"}).insert()
		self.assertEqual(doc.name, "+201223334455")
		with self.assertRaises(frappe.DuplicateEntryError):
			frappe.get_doc({"doctype": "App User", "phone": "+201223334455"}).insert()

	def test_invalid_phone(self):
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "App User", "phone": "123"}).insert()

	def test_owner_and_broker_get_advertiser_role(self):
		for role in ("owner", "broker"):
			app_user = make_app_user(f"+20100000000{'1' if role == 'owner' else '2'}", role=role)
			self.assertIn("Advertiser", frappe.get_roles(app_user.user))
			self.assertIn("Seeker", frappe.get_roles(app_user.user))


class TestPropertyUnit(DocTypeTestCase):
	def test_geohash_from_location(self):
		unit = make_unit(lat=30.0131, lng=31.4914)
		self.assertEqual(len(unit.geohash7), 7)
		unit.lat, unit.lng = None, None
		unit.save()
		self.assertIsNone(unit.geohash7)

	def test_needs_both_coordinates(self):
		with self.assertRaises(frappe.ValidationError):
			make_unit(lat=30.0, lng=None)

	def test_rejects_bad_coordinates_and_negatives(self):
		with self.assertRaises(frappe.ValidationError):
			make_unit(lat=95, lng=31)
		with self.assertRaises(frappe.ValidationError):
			make_unit(area_sqm=-5)


class TestListing(DocTypeTestCase):
	def setUp(self):
		super().setUp()
		self.owner = make_app_user("+201009998877", role="owner")

	def test_activation_sets_expiry_and_count(self):
		listing = make_listing(self.owner.name, status="active")
		self.assertEqual(getdate(listing.expires_on), getdate(add_days(today(), 30)))
		self.assertEqual(frappe.db.get_value("App User", self.owner.name, "active_listings_count"), 1)
		listing.status = "removed"
		listing.save()
		self.assertEqual(frappe.db.get_value("App User", self.owner.name, "active_listings_count"), 0)

	def test_count_updates_on_delete(self):
		listing = make_listing(self.owner.name, status="active")
		listing.delete()
		self.assertEqual(frappe.db.get_value("App User", self.owner.name, "active_listings_count"), 0)

	def test_free_listing_limit(self):
		for _ in range(3):
			make_listing(self.owner.name, status="active")
		with self.assertRaises(frappe.ValidationError):
			make_listing(self.owner.name, status="active")
		# Drafts don't count, and ops can bypass the limit.
		draft = make_listing(self.owner.name)
		draft.status = "active"
		draft.flags.ignore_listing_limit = True
		draft.save()

	def test_first_image_becomes_cover(self):
		listing = make_listing(
			self.owner.name, images=[{"file_url": "/files/a.jpg"}, {"file_url": "/files/b.jpg"}]
		)
		self.assertEqual([i.is_cover for i in listing.images], [1, 0])

	def test_one_cover_and_max_images(self):
		with self.assertRaises(frappe.ValidationError):
			make_listing(
				self.owner.name,
				images=[{"file_url": "/files/a.jpg", "is_cover": 1}, {"file_url": "/files/b.jpg", "is_cover": 1}],
			)
		with self.assertRaises(frappe.ValidationError):
			make_listing(self.owner.name, images=[{"file_url": f"/files/{i}.jpg"} for i in range(21)])

	def test_negative_price(self):
		with self.assertRaises(frappe.ValidationError):
			make_listing(self.owner.name, price_egp=-1)


class TestListingImagePHash(DocTypeTestCase):
	def test_phash_column_is_signed_bigint(self):
		column = frappe.db.sql(
			"select data_type, column_type from information_schema.columns "
			"where table_schema = database() and table_name = 'tabListing Image' and column_name = 'phash'",
			as_dict=True,
		)[0]
		self.assertEqual(column.data_type, "bigint")
		self.assertNotIn("unsigned", column.column_type)

	def test_phash_round_trips_full_64_bits(self):
		owner = make_app_user("+201009998866", role="owner")
		listing = make_listing(owner.name, images=[{"file_url": "/files/a.jpg"}])
		row = listing.images[0].name
		for value in (-(2**63), -1, 0, 2**63 - 1):
			frappe.db.sql("update `tabListing Image` set phash = %s where name = %s", (value, row))
			self.assertEqual(frappe.db.sql("select phash from `tabListing Image` where name = %s", row)[0][0], value)
		# Hamming distance on signed values: -1 is all ones, 0 is all zeros.
		self.assertEqual(frappe.db.sql("select bit_count(-1 ^ 0)")[0][0], 64)


class TestAfterMigrate(FrappeTestCase):
	# No savepoint here: the hook runs DDL, which commits.
	def test_is_idempotent(self):
		from aqar.setup.install import after_migrate

		after_migrate()
		after_migrate()
		self.assertTrue(frappe.db.has_column("Listing Image", "phash"))


class TestIndexes(DocTypeTestCase):
	def index_columns(self, doctype, name):
		rows = frappe.db.sql(f"show index from `tab{doctype}` where Key_name = %s", name, as_dict=True)
		return [r.Column_name for r in sorted(rows, key=lambda r: r.Seq_in_index)]

	def test_composite_indexes(self):
		self.assertEqual(
			self.index_columns("Property Unit", "geohash7_bedrooms_area"), ["geohash7", "bedrooms", "area_sqm"]
		)
		self.assertEqual(self.index_columns("Listing", "status_purpose"), ["status", "purpose"])
		self.assertEqual(self.index_columns("Favorite", "unique_user_unit"), ["user", "unit"])

	def test_roles_desk_access(self):
		self.assertEqual(frappe.db.get_value("Role", "Seeker", "desk_access"), 0)
		self.assertEqual(frappe.db.get_value("Role", "Advertiser", "desk_access"), 0)
		self.assertEqual(frappe.db.get_value("Role", "Ops Agent", "desk_access"), 1)


class TestSearchRequest(DocTypeTestCase):
	def setUp(self):
		super().setUp()
		self.seeker = make_app_user("+201009998855")

	def new(self, **kw):
		return frappe.get_doc({"doctype": "Search Request", "seeker": self.seeker.name, "purpose": "rent", **kw})

	def test_budget_order(self):
		with self.assertRaises(frappe.ValidationError):
			self.new(budget_min=20000, budget_max=10000).insert()

	def test_districts_must_be_list(self):
		with self.assertRaises(frappe.ValidationError):
			self.new(districts='{"a": 1}').insert()
		doc = self.new(districts='[" التجمع الخامس "]').insert()
		self.assertEqual(frappe.parse_json(doc.districts), ["التجمع الخامس"])

	def test_paid_sets_sla(self):
		doc = self.new().insert()
		self.assertFalse(doc.sla_due)
		doc.status = "paid"
		doc.flags.from_payment = True
		doc.save()
		self.assertTrue(doc.fee_paid)
		self.assertTrue(doc.sla_due)


class TestListingReport(DocTypeTestCase):
	def test_three_reports_hide_listing(self):
		owner = make_app_user("+201009998844", role="owner")
		listing = make_listing(owner.name, status="active")
		for i in range(3):
			reporter = make_app_user(f"+20111222333{i}")
			frappe.get_doc(
				{"doctype": "Listing Report", "listing": listing.name, "reporter": reporter.name, "reason": "fake"}
			).insert()
			expected = "review" if i == 2 else "active"
			self.assertEqual(frappe.db.get_value("Listing", listing.name, "status"), expected)

	def test_one_open_report_per_reporter(self):
		owner = make_app_user("+201009998833", role="owner")
		listing = make_listing(owner.name, status="active")
		reporter = make_app_user("+201112223339")
		report = {"doctype": "Listing Report", "listing": listing.name, "reporter": reporter.name, "reason": "fake"}
		frappe.get_doc(report).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(report).insert()


class TestOtherDocTypes(DocTypeTestCase):
	def test_favorite_unique(self):
		user = make_app_user("+201009998822")
		unit = make_unit()
		frappe.get_doc({"doctype": "Favorite", "user": user.name, "unit": unit.name}).insert()
		with self.assertRaises(frappe.DuplicateEntryError):
			frappe.get_doc({"doctype": "Favorite", "user": user.name, "unit": unit.name}).insert()

	def test_suggestion_needs_target(self):
		seeker = make_app_user("+201009998811")
		req = frappe.get_doc({"doctype": "Search Request", "seeker": seeker.name, "purpose": "rent"}).insert()
		req.db_set("status", "searching")
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Request Suggestion", "request": req.name}).insert()
		frappe.get_doc(
			{"doctype": "Request Suggestion", "request": req.name, "external_notes": "شقة من سمسار"}
		).insert()

	def test_payment_amount(self):
		user = make_app_user("+201009998800")
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Payment", "user": user.name, "amount": 0}).insert()

	def test_dedup_candidate_score_range_and_reviewer(self):
		owner = make_app_user("+201009998799", role="owner")
		listing = make_listing(owner.name)
		unit = make_unit()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{"doctype": "Dedup Candidate", "listing": listing.name, "candidate_unit": unit.name, "score": 120}
			).insert()
		cand = frappe.get_doc(
			{"doctype": "Dedup Candidate", "listing": listing.name, "candidate_unit": unit.name, "score": 60}
		).insert()
		cand.decision = "merged"
		cand.save()
		self.assertEqual(cand.reviewed_by, "Administrator")

	def test_app_settings_thresholds(self):
		settings = frappe.get_doc("App Settings")
		self.assertEqual(settings.seeker_fee_egp, 150)
		settings.dedup_manual_review_min = 80
		settings.dedup_auto_attach_min = 75
		with self.assertRaises(frappe.ValidationError):
			settings.save()
