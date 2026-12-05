#!/usr/bin/env bash
# Revert only this survey's two Python overlays; preserve survey answers.
set -Eeuo pipefail
umask 077
[[ "$(id -u)" == 0 ]] || { echo STOP=ROOT_REQUIRED; exit 2; }
[[ $# == 1 ]] || { echo 'USAGE: bash rollback.sh /root/hesab-survey-backup-<timestamp>'; exit 2; }
BACKUP="$1"
[[ "$BACKUP" == /root/hesab-survey-backup-* && -s "$BACKUP/login_activity.py" && -s "$BACKUP/portal_login_report.py" ]] || {
 echo STOP=UNVERIFIED_BACKUP; exit 2;
}
cd /opt/vpn-control-center
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
cp -a "$BACKUP/login_activity.py" customer_portal/login_activity.py
cp -a "$BACKUP/portal_login_report.py" patches/portal_login_report.py
python3 -m py_compile customer_portal/login_activity.py patches/portal_login_report.py
compose up -d --no-deps --no-build --force-recreate customer-portal app
for srv in customer-portal app;do
 C="$(compose ps -q "$srv")"
 [[ -n "$C" ]] || { echo STOP=MISSING_CONTAINER_$srv; exit 3; }
 done
echo SURVEY_CODE_ROLLED_BACK=YES
echo SURVEY_RESPONSES_AND_ELIGIBILITY_TABLES=PRESERVED
echo BACKUP=$BACKUP
