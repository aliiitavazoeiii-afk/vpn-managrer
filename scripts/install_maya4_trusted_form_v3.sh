#!/usr/bin/env bash
# Deploy only a template change. Existing SSH authentication and broker remain untouched.
set -Eeuo pipefail
umask 077
SRC="$(cd "$(dirname "$0")" && pwd)"
cd /opt/vpn-control-center
UI=patches/maya1_control.py
PATCH="$SRC/server_manager_maya4_trusted_form_v3.py"
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
[[ "$(id -u)" == 0 && -s "$UI" && -s "$PATCH" ]]
grep -Fq '# HESAB_SERVER_MANAGER_MAYA4_PERMANENT_V2' "$UI"
if grep -Fq '# HESAB_SERVER_MANAGER_MAYA4_TRUSTED_FORM_V3' "$UI";then
 echo MAYA4_TRUSTED_FORM_ALREADY_INSTALLED
 exit 0
fi
python3 -m py_compile "$PATCH"
compose config -q
BKP="$(mktemp -d /root/maya4-manager-ui.XXXXXX)"
cp -a "$UI" "$BKP/maya1_control.py"
cat "$UI" > "$BKP/new-ui.py"
printf '\n\n' >> "$BKP/new-ui.py"
cat "$PATCH" >> "$BKP/new-ui.py"
python3 -m py_compile "$BKP/new-ui.py"
# Validate the template against the existing running app, without submitting any jobs.
compose exec -T app python -c '
import sys
from app import main as m
from starlette.requests import Request
exec(compile(sys.stdin.read(),"<trusted-form-check>","exec"),m.__dict__)
scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"GET","scheme":"https","path":"/control-room/server-manager/maya4","root_path":"","query_string":b"","headers":[(b"host",b"hesab.filmjadiid.ir")],"server":("hesab.filmjadiid.ir",443),"client":("127.0.0.1",1234),"session":{"admin":m.settings.admin_username},"app":m.app}
for node in ("maya1","maya-s3","maya4"):
    body=m._sm1_page(Request(scope),node).body
    assert (b"id=\"sm1-fingerprint\"" in body)==(node!="maya4"),node
    assert (b"id=\"sm1-password\"" in body)==(node=="maya4"),node
print("MAYA4_TEMPLATE_PREFLIGHT=PASS")
' < "$PATCH"
changed=0
rollback(){
 rc=$?
 trap - EXIT
 if (( rc!=0 && changed==1 ));then
  cp -a "$BKP/maya1_control.py" "$UI"
  compose up -d --no-deps --no-build --force-recreate app || echo UI_ROLLBACK_RESTART_FAILED
 fi
 echo "BACKUP=$BKP"
 exit "$rc"
}
trap rollback EXIT
changed=1
cat "$BKP/new-ui.py" > "$UI"
compose up -d --no-deps --no-build --force-recreate app
ready=0
for n in $(seq 1 15);do
 if compose exec -T app python -c '
from app import main as m
s=m.TEMPLATES["server_manager_v1.html"]
assert "const approved=Object.freeze" in s and "oXb308FSCpxlqM1iTRDz/8ugDGerCkg68WAzqVkx5xI" in s
print("MAYA4_TRUSTED_TEMPLATE_LOADED=PASS")
';then ready=1;break;fi
 sleep 2
done
[[ "$ready" == 1 ]]
trap - EXIT
echo SUCCESS=MAYA4_TRUSTED_TWO_FIELD_FORM
echo BROKER_AND_TUNNEL_UNCHANGED=TRUE
echo "BACKUP=$BKP"
