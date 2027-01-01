#!/bin/bash
set -Eeuo pipefail
umask 077
addon="$(dirname "$(realpath "$0")")/portal.py"
cd /opt/vpn-control-center
compose_portal(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
f=customer_portal/login_activity.py
test -f "$f" && test ! -L "$f" || exit 1
grep -q 'HESAB_PRIVATE_NPVS_CUSTOMER_V1' "$f"
if grep -q '^# HESAB_NPVS_V2' "$f"; then echo ALREADY_INSTALLED; exit; fi
cid=$(compose_portal ps -q customer-portal)
test "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/srv/login_activity.py"}}{{.Source}}{{end}}{{end}}' "$cid")" = "$PWD/$f"
compose_portal exec -T customer-portal python -c '
import server as m,sys
exec(compile(sys.stdin.read(),"<preflight>","exec"),vars(m))
assert m._SV2_HTML.count("href=\"/my-file/accounts\"")==1
assert m._nv_page().status_code==200
with m.db_conn() as db, db.cursor() as c:
 c.execute("SET TRANSACTION READ ONLY")
 c.execute("SELECT DISTINCT phone FROM subscriptions WHERE phone ~ %s LIMIT 1",("^09[0-9]{9}$",))
 p=c.fetchone()["phone"]
 assert all(x.get("phone")==p for x in m.active_subscriptions(db,p))
 m._nv_rows(db,p)
print("PREFLIGHT_OK")
' < "$addon"
backup=$(mktemp -d /root/npvs-v2.XXXXXX)
cp -a "$f" "$backup/login_activity.py"
echo "BACKUP=$backup"
restore_portal(){
 trap - ERR
 cat "$backup/login_activity.py" > "$f"
 compose_portal up -d --no-deps --no-build --force-recreate customer-portal
 echo ROLLED_BACK
 exit 1
}
trap restore_portal ERR
printf '\n\n' >> "$f"
cat "$addon" >> "$f"
compose_portal up -d --no-deps --no-build --force-recreate customer-portal
for i in {1..30}; do
 if compose_portal exec -T customer-portal python -c '
import http.client
for path,status in [("/health",200),("/my-file/accounts",303),("/my-file/account/1",404)]:
 c=http.client.HTTPConnection("127.0.0.1",8091,timeout=3)
 c.request("GET",path)
 assert c.getresponse().status==status
 c.close()
' 2>/dev/null;then echo NPVS_PORTAL_READY; exit 0; fi
 sleep 2
done
restore_portal
