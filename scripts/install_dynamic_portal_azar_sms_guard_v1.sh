#!/usr/bin/env bash
# HESAB_JALALI_PORTAL_AND_EXPIRED_AZAR_NOTICE_V1
# Only welcome notice and SMS-draft safeguards; no payment/subscription edits.
set -Eeuo pipefail
umask 077
[[ "$(id -u)" == 0 ]] || { echo "STOP=ROOT_REQUIRED";exit 2; }
[[ $# == 1 && ( "$1" == "--check" || "$1" == "--apply" ) ]] || {
 echo "Usage: sudo bash install_dynamic_portal_azar_sms_guard_v1.sh --check|--apply";exit 2;
}
MODE="$1"
SRC="$(cd "$(dirname "$0")/.." && pwd)"
cd /opt/vpn-control-center
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
PATHS="customer_portal/v2.py customer_portal/dashboard_v2.html patches/sms_aban_default.py patches/sms_native_v2.py patches/sms_browser_bridge.py patches/waiting_expiry_sms_v2.py"
for p in $PATHS;do
  [[ -f "$p" && ! -L "$p" && -s "$SRC/$p" ]] || {
    echo "STOP=MISSING_SOURCE_OR_LIVE_FILE $p";exit 3;
  }
  case "$p" in
    customer_portal/v2.py)
      OLD=5bd4c76bc970937c7b157c7689858cb12c49f572;NEW=44903d5bc087b2abfb73423fbbe0a0a0c6ee65f6 ;;
    customer_portal/dashboard_v2.html)
      OLD=4fbd47de0a58f8dea4f837ee77bc4514d2f12c5a;NEW=841456e031027635c59e9e8e4902ed39cecfdc0c ;;
    patches/sms_aban_default.py)
      OLD=a618c505e3d61c5b2dda93d71a9cefd8de326370;NEW=ba3b5e475a11a999178034370ce5c65b7cdb77ef ;;
    patches/sms_native_v2.py)
      OLD=bac86f29f771477b4da52033509623f9b9505829;NEW=df42a2a4f343a1e16a0b2e38d7bc4f74f199a0d9 ;;
    patches/sms_browser_bridge.py)
      OLD=73859eeca59a3014af46fa1c14acf64c8c61fdaf;NEW=dddf24e48aaaa6040a227a584ba43ad605c8ea35 ;;
    patches/waiting_expiry_sms_v2.py)
      OLD=d9c17aa248f3519264f4a5f224e4d06b6d0f60c5;NEW=fc97605fe7bfd28ab2aaabb325825190473a7a96 ;;
  esac
  [[ "$(git hash-object "$SRC/$p")" == "$NEW" ]] || {
    echo "STOP=UNVERIFIED_SOURCE $p";exit 3;
  }
  live="$(git hash-object "$p")"
  [[ "$live" == "$OLD" || "$live" == "$NEW" ]] || {
    echo "STOP=CUSTOMIZED_LIVE_SOURCE $p $live";exit 3;
  }
  echo "FILE_VERIFIED=$p"
done
test -s "$SRC/scripts/block_expired_azar_campaign_v1.sql"
compose config -q
python3 -m py_compile "$SRC/customer_portal/v2.py" \
  "$SRC/patches/sms_aban_default.py" "$SRC/patches/sms_native_v2.py" \
  "$SRC/patches/sms_browser_bridge.py" "$SRC/patches/waiting_expiry_sms_v2.py"
compose exec -T customer-portal python -c \
 'import urllib.request;urllib.request.urlopen("http://127.0.0.1:8091/health",timeout=8).read()'
compose exec -T app python3 -c \
 'import urllib.request;urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=8).read()'
echo "CURRENT_APP_AND_PORTAL_HEALTH=PASS"

# The old queue is inspected by status only. No phone numbers or message
# bodies are printed, and nothing is changed in --check mode.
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
 AND (body LIKE '%۱ آذر%' OR body LIKE '%۲ آذر%' OR body LIKE '%یکم آذر%'
      OR body LIKE '%1 آذر%' OR body LIKE '%2 آذر%');
SQL
if [[ "$MODE" == "--check" ]];then
 echo "DRY_RUN=PASS_NO_CHANGE"
 exit 0
fi

BACKUP="/opt/hesab-backups/portal-jalali-azar-guard-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p -m 0700 "$BACKUP"
for p in $PATHS;do mkdir -p "$BACKUP/$(dirname "$p")";cp -a "$p" "$BACKUP/$p";done
echo "SOURCE_BACKUP=$BACKUP"

compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
 > "$BACKUP/postgres-before-azar-guard.dump"
[[ "$(wc -c < "$BACKUP/postgres-before-azar-guard.dump")" -gt 1024 ]] || exit 4
[[ "$(head -c 5 "$BACKUP/postgres-before-azar-guard.dump")" == PGDMP ]] || exit 4
INSIDE="/tmp/hesab-azar-guard-$$.dump"
compose cp "$BACKUP/postgres-before-azar-guard.dump" "db:$INSIDE"
compose exec -T -u 0 db pg_restore --list "$INSIDE" > "$BACKUP/backup-list.txt"
compose exec -T -u 0 db rm -f "$INSIDE"
grep -Fq 'TABLE' "$BACKUP/backup-list.txt"
echo "VERIFIED_FULL_POSTGRES_BACKUP=YES"

# Install persistent DB guard first: no window where old app can insert
# stale messages while its source is being replaced.
compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -q -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
 < "$SRC/scripts/block_expired_azar_campaign_v1.sql"
echo "EXPIRED_AZAR_DB_GUARD=INSTALLED;QUEUED_DRAFTS_RETIRED=YES"

CHANGED=0
rollback(){
 rc=$?
 trap - EXIT
 if ((rc!=0 && CHANGED));then
   echo "ROLLBACK=RESTORE_LIVE_SOURCE_FILES"
   for p in $PATHS;do cp -a "$BACKUP/$p" "$p";done
   compose build customer-portal || true
   compose up -d --no-deps --no-build --force-recreate customer-portal app || true
 fi
 if ((rc!=0));then
   echo "NOTE=DB_OLD_NOTICE_GUARD_INTENTIONALLY_KEPT_TO_AVOID_SENDING_EXPIRED_MESSAGES"
 fi
 exit "$rc"
}
trap rollback EXIT
CHANGED=1
for p in $PATHS;do install -m 0644 "$SRC/$p" "$p";done
compose build customer-portal
compose up -d --no-deps --no-build --force-recreate customer-portal
compose up -d --no-deps --no-build --force-recreate app

READY=0
for attempt in $(seq 1 36);do
 if compose exec -T customer-portal python - <<'PY' >/dev/null 2>&1
from datetime import date
import jdatetime,server,urllib.request
assert "{{ notice_cutoff }}" in server._V2_DASH
assert "تمامی اکانت‌ها تا تاریخ یکم آذر" not in server._V2_DASH
jd=jdatetime.date
assert server._v2_notice_cutoff(jd(1405,9,13).togregorian())=="یکم دی ۱۴۰۵"
assert server._v2_notice_cutoff(jd(1405,9,1).togregorian())=="یکم آذر ۱۴۰۵"
assert server._v2_notice_cutoff(jd(1405,10,2).togregorian())=="یکم بهمن ۱۴۰۵"
assert server._v2_notice_cutoff(jd(1405,12,29).togregorian())=="یکم فروردین ۱۴۰۶"
urllib.request.urlopen("http://127.0.0.1:8091/health",timeout=4).read()
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo "STOP=PORTAL_RUNTIME_ROLLOVER_NOT_VERIFIED";false; }
echo "PORTAL_JALALI_ROLLOVER_VERIFIED=YES"

READY=0
for attempt in $(seq 1 36);do
 if compose exec -T app python3 - <<'PY' >/dev/null 2>&1
from app.main import _ABAN_SMS_PATTERN,_ab_is_expired_azar_notice,TEMPLATES
import urllib.request
assert _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN)
assert _ab_is_expired_azar_notice("تا ۲ آذر usersmanager.ir")
assert "اطلاعیه تمدید مربوط به آذر منقضی شده" in TEMPLATES["debts.html"]
urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=4).read()
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo "STOP=EXPIRED_AZAR_RUNTIME_GUARD_NOT_VERIFIED";false; }
compose exec -T db sh -lc \
 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -q -At -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
DO $$
DECLARE n integer;
BEGIN
 SELECT count(*) INTO n FROM pg_trigger
 WHERE tgname='hesab_expired_azar_guard_v1' AND NOT tgisinternal;
 IF n <> 3 THEN RAISE EXCEPTION 'Missing DB SMS guards: %',n; END IF;
END $$;
SELECT 'EXPIRED_AZAR_DB_TRIGGERS',COUNT(*) FROM pg_trigger
 WHERE tgname='hesab_expired_azar_guard_v1' AND NOT tgisinternal;
SQL
trap - EXIT
echo "SUCCESS=DYNAMIC_JALALI_PORTAL_NOTICE_AND_OLD_AZAR_SMS_GUARD"
echo "FINANCE_SUBSCRIPTIONS_VPN_CHANGED=NO"
echo "ANDROID_ALREADY_OPENED_DRAFTS_CANNOT_BE_RECALLED=TRUE"
echo "BACKUP=$BACKUP"
