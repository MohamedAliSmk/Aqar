#!/usr/bin/env bash
# Dev entrypoint for the `frappe` service (image: frappe/bench).
# Idempotent: safe to run on every container start.
set -euo pipefail

BENCH=/home/frappe/frappe-bench
SITE_NAME="${SITE_NAME:-aqar.local}"
FRAPPE_BRANCH="${FRAPPE_BRANCH:-version-15}"

# The named volume is mounted at $BENCH, so the folder exists but may be empty.
if [ ! -f "$BENCH/apps/frappe/pyproject.toml" ]; then
  echo "==> Creating bench ($FRAPPE_BRANCH)"
  cd /home/frappe
  bench init frappe-bench --ignore-exist --frappe-branch "$FRAPPE_BRANCH" \
    --skip-redis-config-generation --skip-assets
fi

cd "$BENCH"

# Services run in their own containers, not from the Procfile.
bench set-config -g db_host mariadb
bench set-config -g redis_cache redis://redis-cache:6379
bench set-config -g redis_queue redis://redis-queue:6379
bench set-config -g redis_socketio redis://redis-queue:6379
bench set-config -g meilisearch_url http://meilisearch:7700
bench set-config -g meilisearch_key "${MEILI_MASTER_KEY}"
bench set-config -gp developer_mode 1
sed -i '/redis/d' Procfile

# Link the app from the repo (mounted at /workspace) into the bench.
if [ ! -e apps/aqar ]; then
  ln -s /workspace/apps/aqar apps/aqar
fi
./env/bin/pip install -q -e apps/aqar
# apps.txt may lack a trailing newline; appending blindly would give "frappeaqar".
grep -qx aqar sites/apps.txt || { sed -i -e '$a\' sites/apps.txt; echo aqar >> sites/apps.txt; }

if [ ! -d "sites/$SITE_NAME" ]; then
  echo "==> Creating site $SITE_NAME"
  bench new-site "$SITE_NAME" \
    --db-root-password "${MARIADB_ROOT_PASSWORD}" \
    --admin-password "${ADMIN_PASSWORD}" \
    --mariadb-user-host-login-scope='%' \
    --install-app aqar
  bench --site "$SITE_NAME" set-config allow_tests true
fi
bench use "$SITE_NAME"
bench --site "$SITE_NAME" migrate
bench build --apps frappe,aqar

exec bench start
