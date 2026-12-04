#!/usr/bin/env bash
# HESAB_JALALI_PORTAL_CUSTOM_MERGE_INSTALL_V2
# Preserve all customized live source via pinned 3-way merge.
set -Eeuo pipefail
umask 077
[[ "$(id -u)" -eq 0 ]] || { echo "STOP=ROOT_REQUIRED";exit 2; }
[[ $# == 1 && ( "$1" == "--check" || "$1" == "--apply" ) ]] || {
 echo "Usage: sudo bash install_dynamic_portal_azar_sms_guard_v2.sh --check|--apply";exit 2;
}
MODE="$1"
SRC="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="/opt/vpn-control-center"
BASE_SHA="a61ddc9dd8cbf2363bedf2bbd73c3b10c63a29b3"
[[ -s "$SRC/scripts/stage_dynamic_portal_azar_guard_v2.py" &&
   -s "$SRC/scripts/block_expired_azar_campaign_v1.sql" ]] || {
 echo "STOP=SOURCE_INCOMPLETE";exit 3;
}
cd "$ROOT"
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
[[ -s .env && -s docker-compose.yml && -s docker-compose.sms.yml ]] || {
 echo "STOP=PRODUCTION_COMPOSE_NOT_FOUND";exit 3;
}
compose config -q
echo "=== STAGE PINNED THREE-WAY MERGE, NO LIVE FILE CHANGES ==="
if ! git -C "$SRC" cat-file -e "$BASE_SHA^{commit}" 2>/dev/null;then
 if ! git -C "$SRC" fetch --quiet --no-tags --depth=1 origin "$BASE_SHA";then
   git -C "$SRC" fetch --quiet --no-tags --depth=1 origin \
     feat/profile-hard-delete-safeguarded-v1
 fi
fi
git -C "$SRC" cat-file -e "$BASE_SHA^{commit}" || {
 echo "STOP=PINNED_GITHUB_BASE_NOT_AVAILABLE";exit 3;
}
STAGE="$(mktemp -d /root/hesab-portal-sms-stage.XXXXXXXX)"
trap 'rm -rf -- "$STAGE"' EXIT
python3 "$SRC/scripts/stage_dynamic_portal_azar_guard_v2.py" \
  --source "$SRC" --live "$ROOT" --stage "$STAGE"
FILES="$(python3 - "$STAGE" <<'PY'
from pathlib import Path
import sys
stage=Path(sys.argv[1])
for p in (
 "customer_portal/v2.py",
 "customer_portal/dashboard_v2.html",
 "patches/sms_aban_default.py",
 "patches/sms_native_v2.py",
 "patches/sms_browser_bridge.py",
 "patches/waiting_expiry_sms_v2.py",
):
    if (stage/p).is_file():
        print(p)
PY
)"
[[ "$(printf '%s\n' "$FILES" | wc -l)" -ge 5 ]] || {
 echo "STOP=INCOMPLETE_STAGING";exit 3;
}
python3 -m py_compile "$STAGE/customer_portal/v2.py" \
  "$STAGE/patches/sms_aban_default.py" "$STAGE/patches/sms_native_v2.py" \
  "$STAGE/patches/sms_browser_bridge.py"
if [[ -f "$STAGE/patches/waiting_expiry_sms_v2.py" ]];then
 python3 -m py_compile "$STAGE/patches/waiting_expiry_sms_v2.py"
fi
compose exec -T customer-portal python -c \
 'import urllib.request;urllib.request.urlopen("http://127.0.0.1:8091/health",timeout=8).read()'
compose exec -T app python3 -c \
 'import urllib.request;urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=8).read()'
echo "HEALTH_AND_STAGED_CODE=PASS"
echo "=== DB READ ONLY: OLD DRAFT COUNTS, NO PHONE NUMBERS ==="
compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT 'TABLE_EXISTS',x,to_regclass('public.'||x) IS NOT NULL
 FROM (VALUES ('sms_jobs'),('native_sms_v2_jobs'),('sms_browser_intents')) AS x(x);
SELECT 'OLD_NATIVE',status,count(*) FROM native_sms_v2_jobs
 WHERE status IN ('queued','claimed','opened','attempting','dispatching')
 AND message LIKE '%usersmanager.ir%'
 AND (message LIKE '%۱ آذر%' OR message LIKE '%۲ آذر%'
      OR message LIKE '%یکم آذر%' OR message LIKE '%1 آذر%' OR message LIKE '%2 آذر%')
 GROUP BY status ORDER BY status;
SELECT 'OLD_LEGACY',status,count(*) FROM sms_jobs
 WHERE status IN ('queued','claimed','dispatching','attempting')
 AND message LIKE '%usersmanager.ir%'
 AND (message LIKE '%۱ آذر%' OR message LIKE '%۲ آذر%'
      OR message LIKE '%یکم آذر%' OR message LIKE '%1 آذر%' OR message LIKE '%2 آذر%')
 GROUP BY status ORDER BY status;
SELECT 'OLD_BROWSER_PENDING',count(*) FROM sms_browser_intents
 WHERE status='pending' AND body LIKE '%usersmanager.ir%'
 AND (body LIKE '%۱ آذر%' OR body LIKE '%۲ آذر%'
      OR body LIKE '%یکم آذر%' OR body LIKE '%1 آذر%' OR body LIKE '%2 آذر%');
SQL
if [[ "$MODE" == "--check" ]];then
 echo "DRY_RUN=PASS_CUSTOM_FILES_PRESERVED"
 echo "NO_DB_SERVICE_USER_CHANGES=YES"
 exit 0
fi
echo "=== BACKUP ALL MODIFIED SOURCE FILES AND FULL DB ==="
BACKUP="/opt/hesab-backups/jalali-notice-safe-merge-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p -m 0700 "$BACKUP"
for p in $FILES;do
 mkdir -p "$BACKUP/$(dirname "$p")"
 cp -a "$p" "$BACKUP/$p"
done
cp -a docker-compose.sms.yml "$BACKUP/docker-compose.sms.yml"
echo "BACKUP_SOURCE=$BACKUP"
compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
 > "$BACKUP/postgres-before-retired-azar.dump"
[[ "$(wc -c < "$BACKUP/postgres-before-retired-azar.dump")" -gt 1024 ]] || {
 echo "STOP=FULL_DB_BACKUP_EMPTY";exit 3;
}
[[ "$(head -c 5 "$BACKUP/postgres-before-retired-azar.dump")" == PGDMP ]] || {
 echo "STOP=PG_DUMP_INVALID_HEADER";exit 3;
}
INSIDE="/tmp/hesab-azar-guard-$$.dump"
compose cp "$BACKUP/postgres-before-retired-azar.dump" "db:$INSIDE"
compose exec -T -u 0 db pg_restore --list "$INSIDE" > "$BACKUP/restore-index.txt"
compose exec -T -u 0 db rm -f "$INSIDE"
grep -Fq 'TABLE' "$BACKUP/restore-index.txt"
echo "FULL_POSTGRES_BACKUP_VERIFIED=YES"

# Install guard and cancel/flag stale UNSENT drafts atomically before
# restarting app. No payments, subscription dates or sent records touched.
compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
 < "$SRC/scripts/block_expired_azar_campaign_v1.sql"
echo "EXPIRED_AZAR_DB_TRIGGER_AND_OLD_DRAFT_CLEANUP=COMMITTED"

CHANGED=0
rollback(){
 rc=$?
 trap - EXIT
 if ((rc!=0 && CHANGED));then
   echo "ROLLBACK=RESTORE_ALL_CUSTOMIZED_SOURCE_FILES"
   for p in $FILES;do cp -a "$BACKUP/$p" "$p";done
   compose build customer-portal || true
   compose up -d --no-deps --no-build --force-recreate customer-portal app || true
 fi
 if ((rc!=0));then
   echo "NOTE=DB_EXPIRY_GUARD_REMAINS_ACTIVE_INTENTIONALLY"
   echo "BACKUP=$BACKUP"
 fi
 exit "$rc"
}
trap rollback EXIT
CHANGED=1
for p in $FILES;do cp -p "$STAGE/$p" "$p";done
compose build customer-portal
compose up -d --no-deps --no-build --force-recreate customer-portal
compose up -d --no-deps --no-build --force-recreate app

READY=0
for attempt in $(seq 1 36);do
 if compose exec -T customer-portal python - <<'PY' >/dev/null 2>&1
import jdatetime,server,urllib.request
assert "{{ notice_cutoff }}" in server._V2_DASH
assert "تمامی اکانت‌ها تا تاریخ یکم آذر" not in server._V2_DASH
jd=jdatetime.date
assert server._v2_notice_cutoff(jd(1405,9,1).togregorian())=="یکم آذر ۱۴۰۵"
assert server._v2_notice_cutoff(jd(1405,9,13).togregorian())=="یکم دی ۱۴۰۵"
assert server._v2_notice_cutoff(jd(1405,10,2).togregorian())=="یکم بهمن ۱۴۰۵"
assert server._v2_notice_cutoff(jd(1405,12,29).togregorian())=="یکم فروردین ۱۴۰۶"
urllib.request.urlopen("http://127.0.0.1:8091/health",timeout=4).read()
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo "STOP=CUSTOM_PORTAL_NEW_DATE_NOT_VERIFIED";false; }
echo "CUSTOM_PORTAL_DYNAMIC_JALALI=PASS"

READY=0
for attempt in $(seq 1 36);do
 if compose exec -T app python3 - <<'PY' >/dev/null 2>&1
from app.main import _ABAN_SMS_PATTERN, _ab_is_expired_azar_notice, TEMPLATES
import urllib.request
assert _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN)
assert _ab_is_expired_azar_notice("تا ۲ آذر usersmanager.ir")
assert "اطلاعیه تمدید مربوط به آذر منقضی شده" in TEMPLATES["debts.html"]
urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=4).read()
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo "STOP=ADMIN_OLD_SMS_BLOCK_NOT_VERIFIED";false; }
echo "ADMIN_OLD_SMS_BLOCK=PASS"

compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -q -At -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
DO $$
DECLARE n integer;
BEGIN
 SELECT count(*) INTO n FROM pg_trigger
 WHERE tgname='hesab_expired_azar_guard_v1' AND NOT tgisinternal;
 IF n <> 3 THEN RAISE EXCEPTION 'Missing DB SMS guards: %',n; END IF;
END $$;
SELECT 'EXPIRED_AZAR_DB_GUARDS',COUNT(*) FROM pg_trigger
 WHERE tgname='hesab_expired_azar_guard_v1' AND NOT tgisinternal;
SQL

trap - EXIT
echo "SUCCESS=DYNAMIC_PORTAL_JALALI_AND_EXPIRED_AZAR_SAFEGUARD_V2"
echo "CUSTOMIZED_LIVE_CODE_PRESERVED=YES"
echo "NO_PAYMENTS_ACCOUNTS_OR_VPN_CHANGED=YES"
echo "NO_OLD_AZAR_NEW_DRAFTS_ALLOWED=YES"
echo "ALREADY_OPENED_ANDROID_DRAFTS_CANNOT_BE_RECALLED=TRUE"
echo "BACKUP=$BACKUP"
