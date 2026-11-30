#!/usr/bin/env bash
# Expand existing Server Manager V1 to Maya3; no changes to finance or tunnels.
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo STOP_ROOT_REQUIRED;exit 2; }
[[ $# == 1 && ( "$1" == --prepare || "$1" == --apply ) ]] || { echo 'Usage: --prepare | --apply';exit 2; }
SOURCE="$(cd "$(dirname "$0")" && pwd)"
cd /opt/vpn-control-center
KEY=/root/.ssh/hesab_vpn_dash_maya3
KNOWN=/root/.ssh/known_hosts
HOST=185.215.230.221
UI=patches/maya1_control.py
BROKER=scripts/hesab_vpn_dash_broker_v1.py
NEW="$SOURCE/hesab_vpn_dash_broker_maya3_v1.py"
SERVICE=hesab-vpn-dash-v1.service
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
[[ -s "$UI" && -s "$BROKER" && -s "$NEW" && -f "$KNOWN" ]]
grep -Fq '# HESAB_SERVER_MANAGER_VPN_DASH_V1' "$UI"
systemctl is-active --quiet "$SERVICE"
ssh-keygen -F "$HOST" -f "$KNOWN" >/dev/null || { echo STOP_MAYA3_VERIFIED_HOST_KEY_MISSING;exit 3; }
if [[ -e "$KEY" || -L "$KEY" || -e "$KEY.pub" || -L "$KEY.pub" ]];then
 [[ -f "$KEY" && ! -L "$KEY" && -f "$KEY.pub" && ! -L "$KEY.pub" ]]
 [[ "$(stat -c '%a:%u' "$KEY")" == 600:0 ]]
else
 ssh-keygen -q -t ed25519 -N '' -f "$KEY" -C hesab-vpn-dash-maya3
fi
if [[ "$1" == --prepare ]];then
 echo "========== MAYA3 MANAGEMENT PUBLIC KEY =========="
 cat "$KEY.pub"
 exit 0
fi
printf '%s\n' '{"op":"ping"}' | ssh -T -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$KNOWN" -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 root@"$HOST" hesab-vpn-dash-v1 | python3 -c 'import json,sys;assert json.load(sys.stdin)=={"ok":True,"agent":"HESAB_VPN_DASH_V1"};print("MAYA3_AGENT_PING=PASS")'
if grep -Fq '# HESAB_SERVER_MANAGER_MAYA3_CONNECTED_V1' "$UI";then
 cmp -s "$NEW" "$BROKER" || { echo STOP_EXISTING_BROKER_DIFFERS;exit 3; }
 echo ALREADY_INSTALLED=YES;exit 0
fi
python3 -m py_compile "$NEW"
python3 - "$NEW" <<'PY'
import importlib.util,sys
spec=importlib.util.spec_from_file_location("vpn_dash",sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
assert set(m.NODES)=={"maya1","maya-s3"}
assert m.NODES["maya1"][0]=="94.184.4.38"
assert m.NODES["maya-s3"][0]=="185.215.230.221"
assert m.NODES["maya1"][1]!=m.NODES["maya-s3"][1]
for n in m.NODES:assert m.verify_message({"server":n,"request":{"op":"ping"}})=={"op":"ping"}
for msg in ({"server":"maya4","request":{"op":"ping"}},{"server":"maya-s3","request":{"op":"start","action":"shell"}},{"server":"maya-s3","request":{"op":"ping","host":"8.8.8.8"}}):
    try:m.verify_message(msg)
    except ValueError:pass
    else:raise AssertionError("Invalid request accepted")
print("BROKER_NODE_ALLOWLIST_TEST=PASS")
PY
BKP="$(mktemp -d /root/hesab-vpn-dash-maya3.XXXXXX)"
cp -a "$UI" "$BKP/maya1_control.py"
cp -a "$BROKER" "$BKP/broker.py"
python3 - "$UI" "$BKP/new-ui.py" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
pairs=[
 ('sm1_enabled=server=="maya1")','sm1_enabled=server in ("maya1","maya-s3"))'),
 ('    if server!="maya1":\n        return _sm1_JSON({"ok":False,"error":"Server integration not installed"},status_code=409)',
  '    if server not in ("maya1","maya-s3"):\n        return _sm1_JSON({"ok":False,"error":"Server integration not installed"},status_code=409)')]
for old,new in pairs:
    assert s.count(old)==1,"Unexpected live Server Manager source"
    s=s.replace(old,new,1)
s+="\n# HESAB_SERVER_MANAGER_MAYA3_CONNECTED_V1\n"
compile(s,str(p),"exec")
Path(sys.argv[2]).write_text(s)
PY
compose config -q
OLD="$(compose ps -q app)"
[[ -n "$OLD" && "$(docker inspect -f '{{.State.Running}}' "$OLD")" == true ]]
ping_container(){
 compose exec -T app python - <<'PY'
import json,socket
for node in ("maya1","maya-s3"):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(30);s.connect("/srv/maya-live/vpn_dash_v1.sock")
        s.sendall(json.dumps({"server":node,"request":{"op":"ping"}}).encode()+b"\n")
        s.shutdown(socket.SHUT_WR)
        result=json.loads(s.makefile("rb").readline(65536))
    assert result=={"ok":True,"agent":"HESAB_VPN_DASH_V1"},node
    print("CONTAINER_AGENT_PING=PASS",node)
PY
}
CHANGED_BROKER=0
CHANGED_UI=0
rollback(){
 rc=$?
 trap - EXIT
 if (( rc != 0 ));then
  echo INSTALL_FAILED_ROLLBACK
  if (( CHANGED_BROKER ));then
   cp -a "$BKP/broker.py" "$BROKER"
   systemctl restart "$SERVICE" || echo BROKER_ROLLBACK_RESTART_FAILED
  fi
  if (( CHANGED_UI ));then
   cp -a "$BKP/maya1_control.py" "$UI"
   compose up -d --no-deps --no-build --force-recreate app || echo ADMIN_ROLLBACK_FAILED
  fi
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
ping_container
CHANGED_UI=1
cat "$BKP/new-ui.py" > "$UI"
python3 -m py_compile "$UI"
compose up -d --no-deps --no-build --force-recreate app
READY=0
for n in $(seq 1 30);do
 if compose exec -T app python - <<'PY'
import json
from app import main as m
from starlette.requests import Request
from fastapi import HTTPException
routes=[r.path for r in m.app.router.routes]
for p in ("/control-room","/control-room/traffic/{server}","/control-room/server-manager/{server}","/control-room/server-manager/{server}/rpc"):
    assert routes.count(p)==1,p
assert "sm1-open" in m.TEMPLATES["control_room.html"]
scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"GET","scheme":"https","path":"/control-room/server-manager/maya-s3","root_path":"","query_string":b"","headers":[(b"host",b"hesab.filmjadiid.ir")],"server":("hesab.filmjadiid.ir",443),"client":("127.0.0.1",1234),"session":{},"app":m.app}
try:m._sm1_page(Request(scope),"maya-s3")
except HTTPException as e:assert e.status_code==403
else:raise AssertionError("Unauthenticated page accepted")
scope["session"]={"admin":m.settings.admin_username}
for node in ("maya1","maya-s3"):
    response=m._sm1_page(Request(scope),node)
    assert response.status_code==200 and b"const enabled=true" in response.body,node
assert b"const enabled=false" in m._sm1_page(Request(scope),"maya4").body
token=scope["session"]["vpn_dash_v1_csrf"]
scope["headers"] += [(b"origin",b"https://hesab.filmjadiid.ir"),(b"x-vpn-dash-csrf",token.encode())]
for node in ("maya1","maya-s3"):
    reply=m._sm1_rpc(Request(scope),node,{"op":"ping"})
    assert reply.status_code==200 and json.loads(reply.body).get("ok") is True,node
assert m._sm1_rpc(Request(scope),"maya4",{"op":"ping"}).status_code==409
print("SERVER_MANAGER_MAYA1_MAYA3_AUTH_AND_PING=PASS")
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo STOP_ADMIN_VALIDATION_FAILED;false; }
trap - EXIT
echo SUCCESS=MAYA3_SERVER_MANAGER_CONNECTED
echo MAYA1_PRESERVED=YES
echo MAYA4_UI_ONLY=YES
echo "BACKUP=$BKP"
