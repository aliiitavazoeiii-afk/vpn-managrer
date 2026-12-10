#!/usr/bin/env bash
# HESAB_SURVEY_SAFE_INSTALL_V1
# Add-only DB tables + two mounted Python overlays; no Docker build.
set -Eeuo pipefail
umask 077
[[ "$(id -u)" -eq 0 ]] || { echo 'STOP=RUN_AS_ROOT'; exit 2; }
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT=/opt/vpn-control-center
[[ -d "$ROOT" ]] || { echo 'STOP=LIVE_REPOSITORY_MISSING'; exit 2; }
cd "$ROOT"
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
PORTAL=customer_portal/login_activity.py
ADMIN=patches/portal_login_report.py
for file in "$PORTAL" "$ADMIN" "$SRC/portal_survey.py" "$SRC/admin_survey.py" docker-compose.yml docker-compose.sms.yml;do
  [[ -s "$file" ]] || { echo "STOP=MISSING=$file";exit 3; }
done
for file in "$PORTAL" "$ADMIN";do
 [[ ! -L "$file" ]] || { echo 'STOP=SYMLINK_SOURCE';exit 3; }
done
grep -q 'PORTAL_LOGIN_ACTIVITY_V1' "$PORTAL" || { echo 'STOP=LOGIN_AUDIT_NOT_INSTALLED';exit 3; }
grep -q 'HESAB_CUSTOMER_SERVICES_AFTER_LOGIN_ACTIVITY_V4' "$PORTAL" || { echo 'STOP=V4_PORTAL_NOT_INSTALLED';exit 3; }
grep -q 'PORTAL_LOGIN_REPORT_ADMIN_V1' "$ADMIN" || { echo 'STOP=ADMIN_LOGIN_REPORT_MISSING';exit 3; }
if grep -q 'HESAB_CUSTOMER_SURVEY_GATE_V1' "$PORTAL" || grep -q 'HESAB_SURVEY_RESULTS_ADMIN_V1' "$ADMIN";then
 echo 'STOP=SURVEY_ALREADY_INSTALLED_OR_PARTIAL. No changes made.';exit 3
fi
python3 - "$PORTAL" "$SRC/portal_survey.py" "$ADMIN" "$SRC/admin_survey.py" <<'PY'
from pathlib import Path
import ast,sys
p,a,b,c=[Path(x) for x in sys.argv[1:]]
for x in (p,a,b,c): ast.parse(x.read_text('utf8'))
ast.parse(p.read_text('utf8')+'\n'+a.read_text('utf8'))
ast.parse(b.read_text('utf8')+'\n'+c.read_text('utf8'))
assert '_SURV_HTML_GZIP64' in a.read_text('utf8'), 'Missing embedded UI'
print('SOURCE_SYNTAX=PASS')
PY
compose config -q
APP="$(compose ps -q app)"
CP="$(compose ps -q customer-portal)"
DB="$(compose ps -q db)"
for cid in "$APP" "$CP" "$DB";do
 [[ -n "$cid" ]] && [[ "$(docker inspect -f '{{.State.Running}}' "$cid")" == 'true' ]] || { echo 'STOP=SERVICE_NOT_RUNNING';exit 3; }
done
AMOUNT="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/sms-patch/portal_login_report.py"}}{{.Source}}{{end}}{{end}}' "$APP")"
PMOUNT="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/srv/login_activity.py"}}{{.Source}}{{end}}{{end}}' "$CP")"
[[ "$AMOUNT" == "$ROOT/$ADMIN" && "$PMOUNT" == "$ROOT/$PORTAL" ]] || {
 echo 'STOP=EXISTING_VOLUME_MOUNTS_NOT_FOUND';exit 3;
}
compose exec -T customer-portal python - <<'PY'
import server
from urllib.request import urlopen
assert urlopen('http://127.0.0.1:8091/health',timeout=5).status==200
assert callable(server._v2_session_phone)
assert callable(server._pla_login_with_activity)
assert callable(server._sv2_landing)
assert any(r.path=='/payments/history' for r in server.app.router.routes)
print('PORTAL_PREFLIGHT=PASS')
PY
compose exec -T app python - <<'PY'
from app import main as m
from urllib.request import urlopen
assert urlopen('http://127.0.0.1:8000/health',timeout=5).status==200
assert 'base.html' in m.TEMPLATES
assert any(r.path=='/portal-logins' for r in m.app.router.routes)
print('ADMIN_PREFLIGHT=PASS')
PY

# Existing table means there may be earlier data and a frozen eligibility set:
# do not take a second snapshot and accidentally enroll recent users.
EXISTS="$(compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL' | tr -d '\r'
SELECT count(*) FROM pg_tables WHERE schemaname='public'
 AND tablename IN ('customer_survey_eligible','customer_survey_responses');
SQL
)" || {
 echo 'STOP=DATABASE_READ_FAILED';exit 3;
}
[[ "$EXISTS" == 0 ]] || { echo "STOP=SURVEY_TABLES_EXIST($EXISTS); NEED_MANUAL_REVIEW";exit 3; }

BACKUP="/root/hesab-survey-backup-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -m 0700 "$BACKUP"
cp -a "$PORTAL" "$BACKUP/login_activity.py"
cp -a "$ADMIN" "$BACKUP/portal_login_report.py"
cp -a docker-compose.yml docker-compose.sms.yml "$BACKUP/"
compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$BACKUP/db_before_survey.dump"
[[ -s "$BACKUP/db_before_survey.dump" ]] || { echo 'STOP=DB_BACKUP_FAILED';exit 3; }
echo "BACKUP=$BACKUP"
echo 'DB_BACKUP=PASS'

MODIFIED=0
rollback(){
 code=$?
 trap - EXIT
 if (( code != 0 ));then
  echo "INSTALL_FAILED_EXIT=$code"
  if (( MODIFIED ));then
   cp -a "$BACKUP/login_activity.py" "$PORTAL"
   cp -a "$BACKUP/portal_login_report.py" "$ADMIN"
   compose up -d --no-deps --no-build --force-recreate customer-portal app || echo 'WARNING=ROLLBACK_RESTART_FAILED'
   echo 'LIVE_PYTHON_RESTORED=YES'
  fi
  echo 'NOTE=NEW_SURVEY_TABLES_PRESERVED_FOR_MANUAL_REVIEW_IF_CREATED'
  echo "BACKUP=$BACKUP"
 fi
 exit "$code"
}
trap rollback EXIT

echo '=== CREATE TABLES AND FREEZE EXISTING HISTORICAL LOGINS ==='
compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
BEGIN;
CREATE TABLE customer_survey_eligible (
  phone VARCHAR(32) PRIMARY KEY,
  display_name VARCHAR(200) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT survey_eligible_phone CHECK(phone ~ '^09[0-9]{9}$')
);
CREATE TABLE customer_survey_responses (
  phone VARCHAR(32) PRIMARY KEY REFERENCES customer_survey_eligible(phone),
  display_name VARCHAR(200) NOT NULL,
  payload JSONB NOT NULL,
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT survey_payload_object CHECK(jsonb_typeof(payload)='object')
);
-- Snapshot only historical success/visit phones with a subscription.
-- This executes exactly once. Users added later cannot be auto-enrolled.
INSERT INTO customer_survey_eligible(phone,display_name)
SELECT x.phone,
       left(coalesce(nullif(trim(s.display_name),''),nullif(trim(x.display_name),''),'بدون نام'),200)
FROM (
 SELECT DISTINCT ON (phone) phone, display_name
 FROM customer_portal_login_events
 WHERE result IN ('success','visit') AND phone ~ '^09[0-9]{9}$'
 ORDER BY phone,created_at DESC,id DESC
) AS x
JOIN LATERAL (
 SELECT display_name FROM subscriptions
 WHERE phone=x.phone ORDER BY id ASC LIMIT 1
) AS s ON true;
COMMIT;
SQL
ELIGIBLE="$(compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM customer_survey_eligible"' | tr -d '\r')"
[[ "$ELIGIBLE" =~ ^[0-9]+$ ]] && (( ELIGIBLE > 0 )) || { echo "STOP=EMPTY_ELIGIBILITY_SET($ELIGIBLE)";exit 3; }
echo "FROZEN_ELIGIBLE_USERS=$ELIGIBLE"

MODIFIED=1  # Enable rollback before the first live file mutation.
printf '\n\n' >> "$PORTAL";cat "$SRC/portal_survey.py" >> "$PORTAL"
printf '\n\n' >> "$ADMIN";cat "$SRC/admin_survey.py" >> "$ADMIN"
python3 -m py_compile "$PORTAL" "$ADMIN"
echo '=== RESTART CUSTOMER PORTAL AND ADMIN ONLY (NO BUILD) ==='
compose up -d --no-deps --no-build --force-recreate customer-portal app

for srv in customer-portal app;do
 HEALTH=0
 for i in $(seq 1 35);do
  cid="$(compose ps -q "$srv")"
  if [[ -n "$cid" ]];then
   state="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid")"
   if [[ "$state" == 'healthy' ]];then HEALTH=1;break;fi
  fi
  sleep 2
 done
 [[ "$HEALTH" == 1 ]] || { echo "STOP=HEALTH_FAILURE_$srv";false; }
done

compose exec -T customer-portal python - <<'PY'
import server
from starlette.requests import Request
from urllib.request import urlopen
paths=[r.path for r in server.app.router.routes]
assert paths.count('/survey')==1
assert paths.count('/survey/submit')==1
assert paths.count('/survey/identify')==1
assert len([r for r in server.app.router.routes if r.path=='/login' and 'POST' in r.methods])==1
assert urlopen('http://127.0.0.1:8091/health',timeout=4).status==200
scope={'type':'http','method':'GET','path':'/','headers':[],'query_string':b'', 'server':('localhost',80)}
old=server.session_signer.dumps({'phone':'09120000000'})
new=server.session_signer.dumps({'phone':'09120000000','survey_v':1})
req_old=Request({**scope,'headers':[(b'cookie',('moshtarakin_customer='+old).encode())]})
req_new=Request({**scope,'headers':[(b'cookie',('moshtarakin_customer='+new).encode())]})
assert server._v2_session_phone(req_old) is None, 'old signed cookies still accepted'
assert server._v2_session_phone(req_new)=='09120000000'
print('OLD_SESSIONS_INVALIDATED=YES')
print('NEW_SESSIONS_WORK=YES')
PY
compose exec -T customer-portal python - <<'PY'
import http.client
c=http.client.HTTPConnection('127.0.0.1',8091,timeout=5)
c.request('GET','/survey');r=c.getresponse();body=r.read()
assert r.status==200 and b'/survey/identify' in body and b'const mode="identify"' in body
c.close()
c=http.client.HTTPConnection('127.0.0.1',8091,timeout=5)
c.request('POST','/survey/submit',body='{}',headers={'Content-Type':'application/json'})
r=c.getresponse();r.read();assert r.status==401,r.status; c.close()
print('DIRECT_SURVEY_PAGE_AVAILABLE=YES')
print('UNIDENTIFIED_SURVEY_SUBMISSION=BLOCKED')
PY
compose exec -T app python - <<'PY'
from app import main as m
import http.client
assert 'survey_admin.html' in m.TEMPLATES
assert any(r.path=='/survey-results' for r in m.app.router.routes)
c=http.client.HTTPConnection('127.0.0.1',8000,timeout=5)
c.request('GET','/survey-results')
r=c.getresponse();body=r.read();status=r.status;c.close()
assert status in (301,302,303,307,308,401,403) or (status==200 and b'srv-stats' not in body), ('SECURITY: admin survey exposed',status)
print('ADMIN_SURVEY_ROUTE_PROTECTED=YES')
PY

trap - EXIT
echo 'SURVEY_INSTALL=SUCCESS'
echo 'CUSTOMER_SURVEY_PATH=/survey'
echo 'SHAREABLE_SURVEY_PATH=/survey?direct=1'
echo 'ADMIN_SURVEY_PATH=/survey-results'
echo "FROZEN_ELIGIBLE_USERS=$ELIGIBLE"
echo 'CUSTOMER_SESSION_V2_OLD_COOKIES=REJECTED'
echo 'PAYMENTS_SMS_VPN_TUNNELS_MODIFIED=NO'
echo "BACKUP=$BACKUP"
