#!/usr/bin/env bash
# Build the image from this checkout and (re)start the production stack.
# First run creates the site; later runs migrate it. Safe to run again.
#   cd docker/prod && ./deploy.sh
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] || { echo "Missing docker/prod/.env (copy .env.example)"; exit 1; }
set -a; . ./.env; set +a
: "${DOMAIN:?}" "${DB_ROOT_PASSWORD:?}" "${ADMIN_PASSWORD:?}" "${MEILI_MASTER_KEY:?}"

REV=$(git rev-parse --short HEAD)
export AQAR_IMAGE="aqar:${REV}" AQAR_RELEASE="aqar@${REV}"

echo "==> Building ${AQAR_IMAGE}"
docker build -f Containerfile -t "${AQAR_IMAGE}" -t aqar:latest ../..

echo "==> Starting the stack"
docker compose up -d --remove-orphans

bench() { docker compose exec -T backend bench "$@"; }

echo "==> Waiting for the backend"
for _ in $(seq 1 60); do
  docker compose exec -T backend test -f sites/common_site_config.json && break
  sleep 2
done

if ! docker compose exec -T backend test -d "sites/${DOMAIN}"; then
  echo "==> Creating site ${DOMAIN}"
  bench new-site "${DOMAIN}" \
    --mariadb-user-host-login-scope='%' \
    --db-root-password "${DB_ROOT_PASSWORD}" \
    --admin-password "${ADMIN_PASSWORD}" \
    --install-app aqar
  bench --site "${DOMAIN}" execute frappe.client.set_value \
    --kwargs "{'doctype':'System Settings','name':'System Settings','fieldname':'time_zone','value':'Africa/Cairo'}"
  bench --site "${DOMAIN}" enable-scheduler
else
  echo "==> Migrating ${DOMAIN}"
  bench --site "${DOMAIN}" migrate
fi

echo "==> Site config"
bench --site "${DOMAIN}" set-config host_name "https://${DOMAIN}"
# Sentry only reports when telemetry is on (Frappe's switch).
if [ -n "${SENTRY_DSN:-}" ]; then telemetry=1; else telemetry=0; fi
bench --site "${DOMAIN}" execute frappe.client.set_value \
  --kwargs "{'doctype':'System Settings','name':'System Settings','fieldname':'enable_telemetry','value':${telemetry}}"
if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
  bench --site "${DOMAIN}" set-config backup_s3_endpoint "${BACKUP_S3_ENDPOINT}"
  bench --site "${DOMAIN}" set-config backup_s3_bucket "${BACKUP_S3_BUCKET}"
  bench --site "${DOMAIN}" set-config backup_s3_access_key "${BACKUP_S3_ACCESS_KEY}"
  bench --site "${DOMAIN}" set-config backup_s3_secret_key "${BACKUP_S3_SECRET_KEY}"
  bench --site "${DOMAIN}" set-config -p backup_keep_days "${BACKUP_KEEP_DAYS:-14}"
else
  echo "!! BACKUP_S3_BUCKET is empty: backups stay on this server only."
fi
# Store apps (Capacitor) load from the phone and call the API from these
# origins: Android https://localhost, iOS capacitor://localhost (docs/MOBILE.md).
bench --site "${DOMAIN}" set-config -p allow_cors '["https://localhost", "capacitor://localhost"]'
if [ -n "${FCM_SERVICE_ACCOUNT_FILE:-}" ]; then
  docker compose cp "${FCM_SERVICE_ACCOUNT_FILE}" "backend:/home/frappe/frappe-bench/sites/${DOMAIN}/fcm-service-account.json"
  bench --site "${DOMAIN}" set-config fcm_service_account fcm-service-account.json
else
  echo "!! FCM_SERVICE_ACCOUNT_FILE is empty: no push notifications to the store apps."
fi
if [ -n "${STORE_REVIEW_PHONE:-}" ] && [ -n "${STORE_REVIEW_CODE:-}" ]; then
  bench --site "${DOMAIN}" set-config -p store_review_login \
    "{\"phone\": \"${STORE_REVIEW_PHONE}\", \"code\": \"${STORE_REVIEW_CODE}\"}"
else
  bench --site "${DOMAIN}" set-config -p store_review_login null
fi
# Keep 3 days of local backups (Frappe's default is 23 hours).
bench --site "${DOMAIN}" set-config -p keep_backups_for_hours 72

docker compose restart backend queue-short queue-long scheduler >/dev/null
echo "==> Done: https://${DOMAIN}/m/  (Desk: https://${DOMAIN}/app)"
