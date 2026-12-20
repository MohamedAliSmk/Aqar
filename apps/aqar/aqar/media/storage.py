"""Where listing photos and voice notes live.

Production: Cloudflare R2 (S3 API). The client asks listing.upload_media for a
presigned PUT URL and uploads straight to R2, so big files never pass through
Frappe. Development (R2 fields empty in App Settings): the client uploads to
Frappe's own /api/method/upload_file as a private file instead.

Signing a URL is local computation, so it is fine in a request handler.
Downloading (read_bytes) talks to R2 and must only run in background jobs.
"""

import secrets
from urllib.parse import urlparse

import frappe
from frappe.utils.password import get_decrypted_password

PRESIGN_SECONDS = 15 * 60

IMAGE_TYPES = {"image/jpeg": "jpg", "image/webp": "webp", "image/png": "png"}
AUDIO_TYPES = {
	"audio/webm": "webm",
	"audio/ogg": "ogg",
	"audio/mp4": "m4a",
	"audio/x-m4a": "m4a",
	"audio/mpeg": "mp3",
	"audio/wav": "wav",
}
# Images are compressed in the browser to 1600px wide first; 2 minutes of
# voice is well under 1 MB in Opus/AAC, so these leave plenty of headroom.
MAX_BYTES = {"image": 5 * 1024 * 1024, "audio": 8 * 1024 * 1024}


class MediaError(frappe.ValidationError):
	pass


def _settings():
	return frappe.get_cached_doc("App Settings")


def r2_configured() -> bool:
	s = _settings()
	return bool(s.r2_account_id and s.r2_bucket and s.r2_access_key_id and s.r2_public_base_url)


def _s3():
	import boto3
	from botocore.config import Config

	s = _settings()
	secret = get_decrypted_password(
		"App Settings", "App Settings", "r2_secret_access_key", raise_exception=False
	)
	return boto3.client(
		"s3",
		endpoint_url=f"https://{s.r2_account_id}.r2.cloudflarestorage.com",
		aws_access_key_id=s.r2_access_key_id,
		aws_secret_access_key=secret,
		region_name="auto",
		config=Config(signature_version="s3v4"),
	)


def user_prefix(app_user: str) -> str:
	return f"listings/{app_user}/"


def presign_upload(app_user: str, kind: str, content_type: str) -> dict:
	"""A one-off PUT URL under the user's own prefix, plus the URL the file will have."""
	ext = (IMAGE_TYPES if kind == "image" else AUDIO_TYPES)[content_type]
	key = f"{user_prefix(app_user)}{kind}/{secrets.token_hex(12)}.{ext}"
	url = _s3().generate_presigned_url(
		"put_object",
		Params={"Bucket": _settings().r2_bucket, "Key": key, "ContentType": content_type},
		ExpiresIn=PRESIGN_SECONDS,
	)
	return {
		"mode": "r2",
		"upload_url": url,
		"method": "PUT",
		"headers": {"Content-Type": content_type},
		"file_url": public_url(key),
	}


def public_url(key: str) -> str:
	return _settings().r2_public_base_url.rstrip("/") + "/" + key


def _r2_key(file_url: str) -> str | None:
	base = (_settings().r2_public_base_url or "").rstrip("/")
	if base and file_url.startswith(base + "/"):
		return file_url[len(base) + 1 :]
	return None


def owned_by(file_url: str, app_user: str, frappe_user: str) -> bool:
	"""True if this URL is a file the user uploaded through upload_media."""
	if not isinstance(file_url, str) or not file_url:
		return False
	key = _r2_key(file_url)
	if key is not None:
		return key.startswith(user_prefix(app_user)) and ".." not in key
	if urlparse(file_url).netloc:
		return False
	return frappe.db.exists("File", {"file_url": file_url, "owner": frappe_user}) is not None


def read_bytes(file_url: str) -> tuple[bytes, str, str]:
	"""(content, filename, content_type). Background jobs only."""
	key = _r2_key(file_url)
	if key is not None:
		obj = _s3().get_object(Bucket=_settings().r2_bucket, Key=key)
		return (
			obj["Body"].read(),
			key.rsplit("/", 1)[-1],
			obj.get("ContentType") or "application/octet-stream",
		)
	file = frappe.get_doc("File", {"file_url": file_url})
	filename = file.file_name or file_url.rsplit("/", 1)[-1]
	ext = filename.rsplit(".", 1)[-1].lower()
	content_type = next(
		(ct for ct, e in {**AUDIO_TYPES, **IMAGE_TYPES}.items() if e == ext), "application/octet-stream"
	)
	content = file.get_content()
	if isinstance(content, str):  # Frappe decodes files that look like text
		content = content.encode()
	return content, filename, content_type
