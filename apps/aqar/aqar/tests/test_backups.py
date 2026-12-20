"""Daily backups: offsite upload and pruning (S3 client faked)."""

import os
import tempfile
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from aqar.ops import backups

CONF = {
	"backup_s3_endpoint": "https://acc.r2.cloudflarestorage.com",
	"backup_s3_bucket": "aqar-backups",
	"backup_s3_access_key": "ak",
	"backup_s3_secret_key": "sk",
}


class TestBackups(FrappeTestCase):
	def test_offsite_off_without_full_config(self):
		with patch.dict(frappe.local.conf, {**CONF, "backup_s3_bucket": None}):
			self.assertIsNone(backups.offsite_config())

	def test_offsite_config_defaults(self):
		with patch.dict(frappe.local.conf, CONF):
			cfg = backups.offsite_config()
		self.assertEqual(cfg["prefix"], frappe.local.site)
		self.assertEqual(cfg["keep_days"], backups.DEFAULT_KEEP_DAYS)

	def test_upload_puts_files_under_site_and_day(self):
		cfg = {"bucket": "b", "prefix": "site.example"}
		client = MagicMock()
		keys = backups.upload(cfg, ["/tmp/x/20261220_database.sql.gz"], client)
		day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
		self.assertEqual(keys, [f"site.example/{day}/20261220_database.sql.gz"])
		client.upload_file.assert_called_once_with("/tmp/x/20261220_database.sql.gz", "b", keys[0])

	def test_prune_deletes_only_old_backups_across_pages(self):
		now = datetime(2026, 12, 20, tzinfo=timezone.utc)
		client = MagicMock()
		client.list_objects_v2.side_effect = [
			{
				"Contents": [
					{"Key": "s/2026-11-01/db.sql.gz", "LastModified": now - timedelta(days=49)},
					{"Key": "s/2026-12-19/db.sql.gz", "LastModified": now - timedelta(days=1)},
				],
				"IsTruncated": True,
				"NextContinuationToken": "t",
			},
			{
				"Contents": [{"Key": "s/2026-12-01/files.tar", "LastModified": now - timedelta(days=19)}],
				"IsTruncated": False,
			},
		]
		deleted = backups.prune({"bucket": "b", "prefix": "s", "keep_days": 14}, client, now=now)
		self.assertEqual(deleted, ["s/2026-11-01/db.sql.gz", "s/2026-12-01/files.tar"])
		self.assertEqual(client.list_objects_v2.call_args_list[1].kwargs["ContinuationToken"], "t")
		objects = client.delete_objects.call_args.kwargs["Delete"]["Objects"]
		self.assertEqual([o["Key"] for o in objects], deleted)

	def test_daily_backup_uploads_every_file(self):
		with tempfile.TemporaryDirectory() as d:
			paths = []
			for name in ("db.sql.gz", "site_config.json", "files.tgz", "private-files.tgz"):
				paths.append(os.path.join(d, name))
				open(paths[-1], "w").close()
			odb = MagicMock(
				backup_path_db=paths[0],
				backup_path_conf=paths[1],
				backup_path_files=paths[2],
				backup_path_private_files=paths[3],
			)
			client = MagicMock()
			client.list_objects_v2.return_value = {"Contents": [], "IsTruncated": False}
			with (
				patch.dict(frappe.local.conf, CONF),
				patch("aqar.ops.backups.new_backup", return_value=odb) as new_backup,
				patch("aqar.ops.backups._client", return_value=client),
			):
				result = backups.daily_backup()
		new_backup.assert_called_once()
		self.assertTrue(new_backup.call_args.kwargs["force"])
		self.assertEqual(client.upload_file.call_count, 4)
		self.assertEqual(len(result["uploaded"]), 4)

	def test_daily_backup_without_bucket_logs_and_keeps_local(self):
		odb = MagicMock(
			backup_path_db=None, backup_path_conf=None, backup_path_files=None, backup_path_private_files=None
		)
		with (
			patch.dict(frappe.local.conf, {k: None for k in CONF}),
			patch("aqar.ops.backups.new_backup", return_value=odb),
		):
			result = backups.daily_backup()
		self.assertEqual(result["uploaded"], [])
		self.assertTrue(frappe.db.exists("Error Log", {"method": "Offsite backup is off"}))
