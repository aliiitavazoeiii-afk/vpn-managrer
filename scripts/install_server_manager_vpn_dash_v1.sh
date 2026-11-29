#!/usr/bin/env bash
# HESAB_SERVER_MANAGER_VPN_DASH_V1_INSTALLER
# Management host only. No changes to existing users, finance, NIC meters or VPN transport.
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo STOP_ROOT_REQUIRED;exit 2; }
[[ $# == 1 && ( "$1" == --prepare || "$1" == --apply ) ]] || { echo 'Usage: --prepare | --apply';exit 2; }
SOURCE="$(cd "$(dirname "$0")/.." && pwd)"
ROOT=/opt/vpn-control-center
HOST=94.184.4.38
KEY=/root/.ssh/hesab_vpn_dash_maya1
KNOWN=/root/.ssh/known_hosts
cd "$ROOT"
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
[[ -s docker-compose.yml && -s docker-compose.sms.yml && -d maya_extra_sync ]] || { echo STOP_WRONG_MANAGEMENT_HOST;exit 3; }
mkdir -p -m 700 /root/.ssh
[[ ! -L /root/.ssh && -f "$KNOWN" && ! -L "$KNOWN" ]] || { echo STOP_VERIFIED_KNOWN_HOSTS_REQUIRED;exit 3; }
ssh-keygen -F "$HOST" -f "$KNOWN" >/dev/null || { echo STOP_MAYA1_HOST_KEY_NOT_PREVERIFIED;exit 3; }
if [[ -e "$KEY" || -L "$KEY" || -e "$KEY.pub" || -L "$KEY.pub" ]];then
 [[ -f "$KEY" && ! -L "$KEY" && -f "$KEY.pub" && ! -L "$KEY.pub" ]]
 [[ "$(stat -c '%a:%u' "$KEY")" == 600:0 ]]
else
 ssh-keygen -q -t ed25519 -N '' -f "$KEY" -C hesab-vpn-dash-maya1
fi
if [[ "$1" == --prepare ]];then
 echo "========== MANAGEMENT PUBLIC KEY =========="
 cat "$KEY.pub"
 echo "NEXT=INSTALL_AGENT_ON_MAYA1_WITH_THIS_PUBLIC_KEY"
 exit 0
fi
UI=patches/maya1_control.py
PATCH="$SOURCE/patches/server_manager_vpn_dash_v1.py"
BROKER="$SOURCE/scripts/hesab_vpn_dash_broker_v1.py"
LOCAL=scripts/hesab_vpn_dash_broker_v1.py
SERVICE=/etc/systemd/system/hesab-vpn-dash-v1.service
SOCKET="$ROOT/maya_extra_sync/vpn_dash_v1.sock"
for f in "$UI" "$PATCH" "$BROKER";do
 [[ -s "$f" && ! -L "$f" ]] || { echo "STOP_MISSING $f";exit 3; }
done
grep -Fq '# HESAB_CONTROL_ROOM_TRAFFIC_ANALYTICS_V11' "$UI" || { echo STOP_REQUIRES_EXISTING_TRAFFIC_V11;exit 3; }
grep -Fq './maya_extra_sync:/srv/maya-live:ro' docker-compose.sms.yml || { echo STOP_EXPECTED_ADMIN_MOUNT_MISSING;exit 3; }
echo "========== RESTRICTED SSH AGENT =========="
printf '%s\n' '{"op":"ping"}' | ssh -T -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$KNOWN" -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 root@"$HOST" hesab-vpn-dash-v1 | python3 -c 'import sys,json; assert json.load(sys.stdin)=={"ok":True,"agent":"HESAB_VPN_DASH_V1"};print("MAYA1_AGENT_PING=PASS")'
if grep -Fq '# HESAB_SERVER_MANAGER_VPN_DASH_V1' "$UI";then
 systemctl is-active --quiet hesab-vpn-dash-v1.service && [[ -S "$SOCKET" ]] || { echo STOP_EXISTING_INSTALL_NOT_HEALTHY;exit 3; }
 echo ALREADY_INSTALLED=YES
 exit 0
fi
for f in "$LOCAL" "$SERVICE" "$SOCKET";do
 [[ ! -e "$f" && ! -L "$f" ]] || { echo "STOP_EXISTING_PATH $f";exit 3; }
done
python3 -m py_compile "$PATCH" "$BROKER" "$UI"
compose config -q
OLD="$(compose ps -q app)"
[[ -n "$OLD" && "$(docker inspect -f '{{.State.Running}}' "$OLD")" == true ]] || { echo STOP_ADMIN_APP_NOT_RUNNING;exit 3; }

echo "========== LIVE TEMPLATE AND AUTH PREFLIGHT =========="
cat "$PATCH" | compose exec -T app python -c '
import sys
from app import main as m
from starlette.requests import Request
from fastapi import HTTPException
from jinja2 import Environment
before=[r.path for r in m.app.router.routes]
assert before.count("/control-room")==1 and before.count("/control-room/traffic/{server}")==1
exec(compile(sys.stdin.read(),"<server-manager-preflight>","exec"),vars(m))
after=[r.path for r in m.app.router.routes]
assert len(after)==len(before)+2
assert after.count("/control-room/server-manager/{server}")==1
assert after.count("/control-room/server-manager/{server}/rpc")==1
for tag in ("t10-compact-css","th11-traffic-link","sm1-open"):
 assert tag in m.TEMPLATES["control_room.html"]
Environment().parse(m.TEMPLATES["control_room.html"])
Environment().parse(m.TEMPLATES["server_manager_v1.html"])
scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"GET","scheme":"https","path":"/control-room/server-manager/maya1","root_path":"","query_string":b"","headers":[(b"host",b"hesab.filmjadiid.ir")],"server":("hesab.filmjadiid.ir",443),"client":("127.0.0.1",1234),"session":{},"app":m.app}
for fn in (lambda:m._sm1_page(Request(scope),"maya1"),lambda:m._sm1_rpc(Request(scope),"maya1",{"op":"ping"})):
 try:fn()
 except HTTPException as exc:assert exc.status_code==403
 else:raise AssertionError("Unauthenticated access accepted")
scope["session"]={"admin":m.settings.admin_username}
assert m._sm1_page(Request(scope),"maya1").status_code==200
assert m._sm1_page(Request(scope),"maya-s3").status_code==200
try:m._sm1_rpc(Request(scope),"maya1",{"op":"ping"})
except HTTPException as exc:assert exc.status_code==403
else:raise AssertionError("CSRF missing")
print("SERVER_MANAGER_TEMPLATE_AUTH_CSRF_PREFLIGHT=PASS")
'
BACKUP="/root/hesab-vpn-dash-v1-backup-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -m 700 "$BACKUP"
cp -a "$UI" "$BACKUP/maya1_control.py"
docker inspect -f '{{.Image}}' "$OLD" >"$BACKUP/app-image-id"
echo "BACKUP=$BACKUP"

BROKER_CREATED=0
UI_CHANGED=0
rollback(){
 code=$?
 trap - EXIT
 if (( code != 0 ));then
  echo INSTALL_FAILED_ROLLBACK
  if (( UI_CHANGED ));then
   cp -a "$BACKUP/maya1_control.py" "$UI"
   compose up -d --no-deps --no-build --force-recreate app || echo ADMIN_APP_ROLLBACK_RECREATE_FAILED
  fi
  if (( BROKER_CREATED ));then
   systemctl disable --now hesab-vpn-dash-v1.service >/dev/null 2>&1 || true
   rm -f "$SERVICE" "$LOCAL"
   if [[ -S "$SOCKET" && ! -L "$SOCKET" ]];then rm -f "$SOCKET";fi
   systemctl daemon-reload || true
  fi
  echo "BACKUP=$BACKUP"
 fi
 exit "$code"
}
trap rollback EXIT
BROKER_CREATED=1
install -m 0700 -o root -g root "$BROKER" "$LOCAL"
cat >"$SERVICE" <<'UNIT'
# HESAB_SERVER_MANAGER_VPN_DASH_V1
[Unit]
Description=Hesab Server Manager restricted VPN Dash broker
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/vpn-control-center
ExecStart=/usr/bin/python3 /opt/vpn-control-center/scripts/hesab_vpn_dash_broker_v1.py
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
UNIT
chmod 0644 "$SERVICE"
systemctl daemon-reload
systemctl enable --now hesab-vpn-dash-v1.service
for n in $(seq 1 15);do [[ -S "$SOCKET" ]] && break;sleep 1;done
[[ -S "$SOCKET" ]]
echo "========== CONTAINER TO AGENT PING =========="
compose exec -T app python - <<'PY'
import json,socket
with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
    sock.settimeout(30);sock.connect("/srv/maya-live/vpn_dash_v1.sock")
    sock.sendall(b'{"server":"maya1","request":{"op":"ping"}}\n')
    sock.shutdown(socket.SHUT_WR)
    data=sock.makefile("rb").readline(65536)
assert json.loads(data)=={"ok":True,"agent":"HESAB_VPN_DASH_V1"}
print("CONTAINER_BROKER_AGENT_PING=PASS")
PY

UI_CHANGED=1
printf '\n\n' >>"$UI"
cat "$PATCH" >>"$UI"
python3 -m py_compile "$UI"
echo "========== RECREATE ONLY MANAGEMENT ADMIN APP =========="
compose up -d --no-deps --no-build --force-recreate app
READY=0
for n in $(seq 1 30);do
 if compose exec -T app python - <<'PY'
import http.client
from app import main as m
from starlette.requests import Request
paths=[r.path for r in m.app.router.routes]
for p in ("/control-room","/control-room/traffic/{server}","/control-room/server-manager/{server}","/control-room/server-manager/{server}/rpc"):
    assert paths.count(p)==1,p
assert "sm1-open" in m.TEMPLATES["control_room.html"]
assert "th11-traffic-link" in m.TEMPLATES["control_room.html"]
scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"GET","scheme":"https","path":"/control-room/server-manager/maya1","root_path":"","query_string":b"","headers":[(b"host",b"hesab.filmjadiid.ir")],"server":("hesab.filmjadiid.ir",443),"client":("127.0.0.1",1234),"session":{"admin":m.settings.admin_username},"app":m.app}
req=Request(scope)
assert m._sm1_page(req,"maya1").status_code==200
token=scope["session"]["vpn_dash_v1_csrf"]
scope["headers"] += [(b"origin",b"https://hesab.filmjadiid.ir"),(b"x-vpn-dash-csrf",token.encode())]
assert m._sm1_rpc(Request(scope),"maya1",{"op":"ping"}).status_code==200
for method,path in (("GET","/control-room/server-manager/maya1"),("POST","/control-room/server-manager/maya1/rpc")):
    conn=http.client.HTTPConnection("127.0.0.1",8000,timeout=4)
    conn.request(method,path,body=b'{"op":"ping"}' if method=="POST" else None,headers={"Host":"hesab.filmjadiid.ir","Content-Type":"application/json"})
    resp=conn.getresponse()
    assert resp.status in (302,303,307,401,403),resp.status
    resp.read();conn.close()
print("ADMIN_ROUTES_AUTH_AND_LIVE_PING=PASS")
PY
 then READY=1;break;fi
 sleep 2
done
[[ "$READY" == 1 ]] || { echo STOP_ADMIN_RUNTIME_VALIDATION_FAILED;false; }
trap - EXIT
echo SUCCESS=HESAB_SERVER_MANAGER_VPN_DASH_V1_INSTALLED
echo MAYA1_REMOTE_AGENT_CONNECTED=YES
echo MAYA3_MAYA4_UI_ONLY=YES
echo NO_FINANCE_USER_METER_OR_TUNNEL_CHANGES=TRUE
echo "BACKUP=$BACKUP"
