#!/bin/bash
set -Eeuo pipefail
umask 077
cd /opt/vpn-control-center
src=$(dirname "$(realpath "$0")")
snap=/root/npvs-six.bYinwR
out=/root/maya383
docker compose -f docker-compose.yml -f docker-compose.sms.yml exec -T customer-portal python -c '
import server as m,json
with m.db_conn() as db,db.cursor() as c:
 c.execute("SELECT id,display_name FROM subscriptions")
 print("NAMES="+json.dumps([[r["id"],r["display_name"]] for r in c.fetchall()]))
' | python3 "$src/quick.py" "$snap" "$out"
echo COMMANDS_READY=/root/maya383
bash "$src/quick_activate.sh" "$snap"
