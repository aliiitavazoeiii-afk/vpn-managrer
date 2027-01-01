#!/bin/bash
set -Eeuo pipefail
umask 077
src=$(dirname "$(realpath "$0")")
expected=383
snapshot=${1:?snapshot directory required}
test -s "$snapshot/data"
[[ $expected =~ ^[1-9][0-9]*$ ]]
cd /opt/vpn-control-center
exec 9>/run/npvs-six.lock
flock -n 9
compose_portal(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
f=customer_portal/login_activity.py
test -f "$f" && test ! -L "$f" || exit 1
grep -q HESAB_PRIVATE_NPVS_CUSTOMER_V1 "$f"
cid=$(compose_portal ps -q customer-portal)
test "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/srv/login_activity.py"}}{{.Source}}{{end}}{{end}}' "$cid")" = "$PWD/$f"
backup=$(mktemp -d /root/npvs-six.XXXXXX)
echo "WORK=$backup"
cp -a "$f" "$backup/login_activity.py"
cp "$snapshot/data" "$backup/data"
python3 - "$src" "$backup" "$snapshot" <<'PY'
from pathlib import Path
import json,sys,ast
src,b=map(Path,sys.argv[1:3])
mapping,active=json.loads(next(l[9:] for l in (b/'data').read_text().splitlines() if l.startswith('NPV_DATA=')))
mapping={int(k):v for k,v in mapping.items()}
prevdata=json.loads(next(l[9:] for l in (Path(sys.argv[3])/'data').read_text().splitlines() if l.startswith('NPV_DATA=')))
import hashlib
key=Path('/root/maya383/link').read_text().strip().split('#')[-1]
assert hashlib.sha256(key.encode()).hexdigest()==Path('/root/maya383/check').read_text()
assert len(active)==383
old=(b/'login_activity.py').read_text()
logins={int(i):u for i,u in json.loads(Path('/root/maya383/users.json').read_text()).items()}
assert set(logins)==set(active)
addon=(src/'direct.py').read_text().replace('__LOGINS__',repr(logins)).replace('__CHECK__',Path('/root/maya383/check').read_text())
previous=(src.parent/'npvs_group/portal.py').read_text().strip()
if '# HESAB_NPVS_SIX_V1' in old:
    if addon.replace('_NV_SIX={} # mapping','_NV_SIX='+repr(mapping)).strip() in old:
        print('ALREADY_ACTIVE')
        (b/'unchanged').touch()
        sys.exit(0)
    prev=(src/'quick_portal.py').read_text().replace('__LOGINS__',repr(logins)).replace('__CHECK__',Path('/root/maya383/check').read_text()).replace('_NV_SIX={} # mapping','_NV_SIX='+repr(mapping)).strip()
    if old.count(prev)!=1:sys.exit('STOP_CUSTOM_SIX_REVIEW')
    old=old.replace(prev,previous,1)
if '# HESAB_NPVS_V2' in old:
    if old.count(previous)!=1:sys.exit('STOP_CUSTOM_V2_REVIEW')
    new=old.replace(previous,addon,1)
else:
    new=old+'\n'+addon
new=new.replace('_NV_SIX={} # mapping','_NV_SIX='+repr(mapping),1)
(b/'preflight').write_text(addon.replace('_NV_SIX={} # mapping','_NV_SIX='+repr(mapping)))
compile(new,'portal','exec')
(b/'candidate').write_text(new)
for name in ('yek','do','se','chahar','panj','shish'):
    (b/(name+'.txt')).write_text(''.join('maya%d\n'%i for i in active if mapping[i]==name+'.biya2film.top'))
PY
if [[ -f "$backup/unchanged" ]]; then exit 0; fi
compose_portal exec -T customer-portal python -c '
import sys,server as m,base64,json
from fastapi import FastAPI
ns=vars(m).copy()
ns["app"]=FastAPI()
ns["_SV2_HTML"]=m._SV2_HTML.replace("href=\"/my-file/accounts\"","href=\"/my-file/download\"")
exec(sys.stdin.read().split("# HESAB_NPVS_SIX_V1",1)[1],ns)
assert ns["_nv_page"]().status_code==200
for sid,h in ns["_NV_SIX"].items():
 r=dict(id=sid,host=h,login="maya"+str(sid),display_name="Test")
 cfg=json.loads(ns["_nv_bytes"](r).split(b"\n",1)[1])["configs"][0]
 assert cfg["address"]==h+":22" and base64.b64decode(cfg["sshConfig"]["sshHost"][6:]).decode()==h
print("PREFLIGHT_OK")
' < "$backup/preflight"
cmp "$backup/login_activity.py" "$f"
echo "BACKUP=$backup"
restore_portal(){
 trap - ERR
 cat "$backup/login_activity.py" > "$f"
 compose_portal up -d --no-deps --no-build --force-recreate customer-portal
 echo ROLLED_BACK
 exit 1
}
trap restore_portal ERR
cat "$backup/candidate" > "$f"
compose_portal up -d --no-deps --no-build --force-recreate customer-portal
for i in {1..30}; do
 if compose_portal exec -T customer-portal python -c '
import http.client
import server
assert len(server._NV_SIX)==383 and callable(server._nv_key)
for path,status in [("/health",200),("/my-file/start",200),("/my-file/accounts",303),("/my-file/account/1",404)]:
 c=http.client.HTTPConnection("127.0.0.1",8091,timeout=3)
 c.request("GET",path)
 assert c.getresponse().status==status
 c.close()
' 2>/dev/null;then echo NPVS_PORTAL_READY; exit 0; fi
 sleep 2
done
restore_portal
