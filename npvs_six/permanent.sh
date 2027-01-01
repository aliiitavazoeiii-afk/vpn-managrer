#!/bin/bash
set -Eeuo pipefail
umask 077
src=$(dirname "$(realpath "$0")")
cd /opt/vpn-control-center
exec 9>/run/npvs-six.lock
flock -n 9
compose_portal(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
f=customer_portal/login_activity.py
y=docker-compose.sms.yml
cid=$(compose_portal ps -q customer-portal)
test "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/srv/login_activity.py"}}{{.Source}}{{end}}{{end}}' "$cid")" = "$PWD/$f"
backup=$(mktemp -d /root/npvs-permanent.XXXXXX)
echo "BACKUP=$backup"
cp -a "$f" "$y" "$backup/"
python3 - "$src" "$backup" <<'PY'
from pathlib import Path
import json,sys,hashlib,re
src,b=map(Path,sys.argv[1:])
root=Path('/root/maya383')
mapping,active=json.loads((root/'snapshot').read_text())
mapping={int(k):v for k,v in mapping.items()}
logins={int(k):v for k,v in json.loads((root/'users.json').read_text()).items()}
check=(root/'check').read_text().strip()
key=(root/'link').read_text().strip().partition('#')[2]
assert re.fullmatch('[A-Za-z0-9_-]{24}',key) and hashlib.sha256(key.encode()).hexdigest()==check
assert set(logins)==set(active) and len(logins)==383
def render(name):
 return (src/name).read_text().replace('__LOGINS__',repr(logins)).replace('__CHECK__',check).replace('_NV_SIX={} # mapping','_NV_SIX='+repr(mapping)).strip()
old=(b/'login_activity.py').read_text()
prev,new=render('direct.py'),render('permanent.py')
y=(b/'docker-compose.sms.yml').read_text()
mount='      - /root/maya383/link:/run/maya383-link:ro'
if new in old and mount in y:print('ALREADY_INSTALLED');sys.exit()
if old.count(prev)!=1:sys.exit('STOP_EXPECTED_DIRECT_VERSION')
if '/run/maya383-link' in y:sys.exit('STOP_MOUNT_EXISTS')
match=re.search(r'(?m)^  customer-portal:[ \t]*\n(?:^[ \t]{4,}[^\n]*\n|^[ \t]*\n)*?    volumes:[ \t]*\n',y)
if not match:sys.exit('STOP_COMPOSE_LAYOUT')
candidate=old.replace(prev,new)
compile(candidate,'portal','exec')
(b/'candidate').write_text(candidate)
(b/'compose').write_text(y[:match.end()]+mount+'\n'+y[match.end():])
(b/'preflight').write_text(new)
PY
test -s "$backup/candidate" || exit 0
compose_portal exec -T customer-portal python -c '
import server as m,sys
from fastapi import FastAPI
ns=vars(m).copy()
ns["app"]=FastAPI()
ns["_SV2_HTML"]=m._SV2_HTML.replace("href=\"/my-file/accounts\"","href=\"/my-file/download\"")
exec(sys.stdin.read(),ns)
assert ns["_nv_page"]().status_code==200
assert ns["_nv_first"](ns["_SV2_HTML"])==ns["_SV2_HTML"]
print("PREFLIGHT_OK")
' < "$backup/preflight"
cmp "$backup/login_activity.py" "$f"
cmp "$backup/$y" "$y"
restore_portal(){
 trap - ERR
 cat "$backup/login_activity.py" > "$f"
 cat "$backup/$y" > "$y"
 compose_portal up -d --no-deps --no-build --force-recreate customer-portal
 echo ROLLED_BACK
 exit 1
}
trap restore_portal ERR
cat "$backup/compose" > "$y"
compose_portal config -q
cat "$backup/candidate" > "$f"
compose_portal up -d --no-deps --no-build --force-recreate customer-portal
for i in {1..25}; do
 if compose_portal exec -T customer-portal python -c '
import server as m,http.client
assert len(m._NV_LOGINS)==383 and m._nv_key(None)
assert m._nv_first(m._SV2_HTML)==m._SV2_HTML
for path,status in [("/health",200),("/my-file/start",303),("/my-file/accounts",303),("/my-file/account/1",404)]:
 c=http.client.HTTPConnection("127.0.0.1",8091,timeout=3)
 c.request("GET",path)
 assert c.getresponse().status==status
 c.close()
' 2>"$backup/test.log";then echo NPVS_PERMANENT_READY; exit 0; fi
 sleep 2
done
restore_portal
