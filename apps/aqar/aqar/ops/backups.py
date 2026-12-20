"""Daily backups: database + files + site config, copied off the server.

Runs from the scheduler (daily_long, so in the long queue). Frappe keeps local
backups for `keep_backups_for_hours` (default 23h), so the copy that survives
a lost server is the offsite one, in any S3-compatible bucket (Cloudflare R2 by
default, since media already lives there).

Site config keys (set by docker/prod/deploy.sh from .env):
	backup_s3_endpoint   e.g. https://<account>.r2.cloudflarestorage.com
	backup_s3_bucket     bucket name (create it first, keep it private)
	backup_s3_access_key / backup_s3_secret_key
	backup_s3_prefix     folder inside the bucket (default: the site name)
	backup_keep_days     days of offsite backups to keep (default 14)

Without a bucket only the local backup is made, and an Error Log entry (which
also reaches Sentry) says offsite backups are off.
"""

import os
from datetime import datetime, timedelta, timezone

import frappe
from frappe.utils.backups import new_backup

DEFAULT_KEEP_DAYS = 14


def offsite_config() -> dict | None:
	conf = frappe.conf
	keys = ("backup_s3_endpoint", "backup_s3_bucket", "backup_s3_access_key", "backup_s3_secret_key")
	if not all(conf.get(k) for k in keys):
		return None
	return {
		"endpoint": conf.backup_s3_endpoint,
		"bucket": conf.backup_s3_bucket,
		"access_key": conf.backup_s3_access_key,
		"secret_key": conf.backup_s3_secret_key,
		"prefix": (conf.get("backup_s3_prefix") or frappe.local.site).strip("/"),
		"keep_days": int(conf.get("backup_keep_days") or DEFAULT_KEEP_DAYS),
	}


def _client(cfg: dict):
	import boto3  # Frappe depends on boto3 already

	return boto3.client(
		"s3",
		endpoint_url=cfg["endpoint"],
		aws_access_key_id=cfg["access_key"],
		aws_secret_access_key=cfg["secret_key"],
		region_name="auto",
	)


def backup_files(odb) -> list[str]:
	"""Paths of the files one backup produced (db, config, public and private files)."""
	paths = [
		odb.backup_path_db,
		odb.backup_path_conf,
		odb.backup_path_files,
		odb.backup_path_private_files,
	]
	return [p for p in paths if p and os.path.exists(p)]


def upload(cfg: dict, paths: list[str], client=None) -> list[str]:
	client = client or _client(cfg)
	day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
	keys = []
	for path in paths:
		key = f"{cfg['prefix']}/{day}/{os.path.basename(path)}"
		client.upload_file(path, cfg["bucket"], key)
		keys.append(key)
	return keys


def prune(cfg: dict, client=None, now: datetime | None = None) -> list[str]:
	"""Delete offsite backups older than keep_days. Returns the deleted keys."""
	client = client or _client(cfg)
	cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=cfg["keep_days"])
	old = []
	token = None
	while True:
		kwargs = {"Bucket": cfg["bucket"], "Prefix": cfg["prefix"] + "/"}
		if token:
			kwargs["ContinuationToken"] = token
		page = client.list_objects_v2(**kwargs)
		old += [o["Key"] for o in page.get("Contents", []) if o["LastModified"] < cutoff]
		if not page.get("IsTruncated"):
			break
		token = page.get("NextContinuationToken")
	for i in range(0, len(old), 1000):
		client.delete_objects(
			Bucket=cfg["bucket"], Delete={"Objects": [{"Key": k} for k in old[i : i + 1000]], "Quiet": True}
		)
	return old


def daily_backup():
	"""Scheduler (daily_long)."""
	odb = new_backup(ignore_files=False, compress=True, force=True)
	paths = backup_files(odb)
	cfg = offsite_config()
	if not cfg:
		frappe.log_error(
			title="Offsite backup is off",
			message="Daily backup was made on this server only. Set backup_s3_* in site config.",
		)
		return {"local": paths, "uploaded": [], "pruned": []}
	try:
		client = _client(cfg)
		uploaded = upload(cfg, paths, client)
		pruned = prune(cfg, client)
	except Exception:
		frappe.log_error(title="Offsite backup failed")
		raise
	return {"local": paths, "uploaded": uploaded, "pruned": pruned}
