#!/usr/bin/env bash
# Enable Maya4 permanent replacement only; preserve existing connected nodes.
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo STOP_ROOT_REQUIRED;exit 2; }
SRC="$(cd "$(dirname "$0")" && pwd)"
cd /opt/vpn-control-center
UI=patches/maya1_control.py
BROKER=scripts/hesab_vpn_dash_broker_v1.py
PATCH="$SRC/server_manager_maya4_permanent_v2.py"
NEW="$SRC/hesab_vpn_dash_broker_maya4_v2.py"
SERVICE=hesab-vpn-dash-v1.service
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
[[ -s "$UI" && -s "$BROKER" && -s "$PATCH" && -s "$NEW" ]]
grep -Fq '# HESAB_SERVER_MANAGER_MAYA4_CONNECTED_V1' "$UI" || { echo STOP_INSTALL_MAYA4_MANAGER_V1_FIRST;exit 3; }
systemctl is-active --quiet "$SERVICE"
if grep -Fq '# HESAB_SERVER_MANAGER_MAYA4_PERMANENT_V2' "$UI";then
 cmp -s "$NEW" "$BROKER" || { echo STOP_EXISTING_BROKER_DIFFERS;exit 3; }
 echo ALREADY_INSTALLED=YES;exit 0
fi
python3 -m py_compile "$NEW" "$PATCH"
python3 - "$NEW" <<'PY'
import importlib.util,sys
spec=importlib.util.spec_from_file_location("vpn_dash",sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
assert set(m.NODES)=={"maya1","maya-s3","maya4"}
assert m.NODES["maya4"][0]=="5.10.249.206"
r={"op":"start","action":"replace-permanent","target":"152.237.230.77","password":"test-only","fingerprint":"SHA256:"+"A"*43,"confirm":"REPLACE 152.237.230.77"}
assert m.verify_message({"server":"maya4","request":r})==r
for n,req in (("maya1",r),("maya-s3",r),("maya4",dict(r,password="")),("maya4",{"op":"start","action":"switch-primary","confirm":"SWITCH PRIMARY"})):
    try:m.verify_message({"server":n,"request":req})
    except ValueError:pass
    else:raise AssertionError("Invalid request accepted")
for n in m.NODES:assert m.verify_message({"server":n,"request":{"op":"ping"}})=={"op":"ping"}
print("MAYA4_PERMANENT_BROKER_TEST=PASS")
PY
compose config -q
OLD="$(compose ps -q app)"
[[ -n "$OLD" && "$(docker inspect -f '{{.State.Running}}' "$OLD")" == true ]]
compose exec -T app python -c '
import sys
from app import main as m
from starlette.requests import Request
from fastapi import HTTPException
exec(compile(sys.stdin.read(),"<maya4-template-preflight>","exec"),m.__dict__)
scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"GET","scheme":"https","path":"/control-room/server-manager/maya4","root_path":"","query_string":b"","headers":[(b"host",b"hesab.filmjadiid.ir")],"server":("hesab.filmjadiid.ir",443),"client":("127.0.0.1",1234),"session":{},"app":m.app}
try:m._sm1_page(Request(scope),"maya4")
except HTTPException as e:assert e.status_code==403
else:raise AssertionError("Unauthenticated page accepted")
scope["session"]={"admin":m.settings.admin_username}
p=m._sm1_page(Request(scope),"maya4")
assert p.status_code==200 and b"const enabled=true" in p.body and b"id=\"sm1-password\"" in p.body and b"Replace Server" in p.body
for n in ("maya1","maya-s3"):
 p=m._sm1_page(Request(scope),n)
 assert b"id=\"sm1-password\"" not in p.body and b"Stage New Foreign Server" in p.body
print("MAYA4_PERMANENT_UI_PREFLIGHT=PASS")
' < "$PATCH"
BKP="$(mktemp -d /root/hesab-vpn-dash-maya4-v2.XXXXXX)"
cp -a "$UI" "$BKP/maya1_control.py"
cp -a "$BROKER" "$BKP/broker.py"
{ cat "$UI";printf '\n\n';cat "$PATCH"; } > "$BKP/new-ui.py"
python3 -m py_compile "$BKP/new-ui.py"
CHANGED_BROKER=0
CHANGED_UI=0
rollback(){
 rc=$?
 trap - EXIT
 if (( rc != 0 ));then
  echo INSTALL_FAILED_ROLLBACK
  if (( CHANGED_BROKER ));then cp -a "$BKP/broker.py" "$BROKER";systemctl restart "$SERVICE" || echo BROKER_ROLLBACK_FAILED;fi
  if (( CHANGED_UI ));then cp -a "$BKP/maya1_control.py" "$UI";compose up -d --no-deps --no-build --force-recreate app || echo ADMIN_ROLLBACK_FAILED;fi
 fi
 echo "BACKUP=$BKP"
 exit "$rc"
}
trap rollback EXIT
CHANGED_BROKER=1
install -m 0700 -o root -g root "$NEW" "$BROKER"
systemctl restart "$SERVICE"
for n in $(seq 1 15);do
 if [[ -S maya_extra_sync/vpn_dash_v1.sock ]] && systemctl is-active --quiet "$SERVICE";then break;fi
 sleep 1
done
CHANGED_UI=1
cat "$BKP/new-ui.py" > "$UI"
compose up -d --no-deps --no-build --force-recreate app
READY=0
for n in $(seq 1 20);do
 if compose exec -T app python - <<'PY'
import json
from app import main as m
from starlette.requests import Request
from fastapi import HTTPException
scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"GET","scheme":"https","path":"/control-room/server-manager/maya4","root_path":"","query_string":b"","headers":[(b"host",b"hesab.filmjadiid.ir")],"server":("hesab.filmjadiid.ir",443),"client":("127.0.0.1",1234),"session":{},"app":m.app}
try:m._sm1_page(Request(scope),"maya4")
except HTTPException as e:assert e.status_code==403
else:raise AssertionError("Unauthenticated page accepted")
scope["session"]={"admin":m.settings.admin_username}
page=m._sm1_page(Request(scope),"maya4")
assert b"id=\"sm1-password\"" in page.body and b"const enabled=true" in page.body
token=scope["session"]["vpn_dash_v1_csrf"]
scope["headers"] += [(b"origin",b"https://hesab.filmjadiid.ir"),(b"x-vpn-dash-csrf",token.encode())]
for n in ("maya1","maya-s3","maya4"):
    page=m._sm1_page(Request(scope),n)
    if b"const enabled=true" in page.body:
        reply=m._sm1_rpc(Request(scope),n,{"op":"ping"})
        assert reply.status_code==200 and json.loads(reply.body).get("ok") is True,n
print("SERVER_MANAGER_AUTH_AND_CONNECTED_NODES_PING=PASS")
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo STOP_ADMIN_VALIDATION_FAILED;false; }
trap - EXIT
echo SUCCESS=MAYA4_PERMANENT_REPLACEMENT_UI_V2
echo MAYA1_MAYA3_REPLACEMENT_BEHAVIOR_PRESERVED=TRUE
echo "BACKUP=$BKP"
