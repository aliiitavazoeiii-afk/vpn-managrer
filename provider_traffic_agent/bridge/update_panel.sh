#!/bin/bash
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)
cd /opt/vpn-control-center
ui=patches/maya1_control.py
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
stop(){ echo "STOP=$1"; exit 1; }
[[ $EUID == 0 ]] || stop ROOT_REQUIRED
[[ ${1:-} == --apply || ${1:-} == "" ]] || stop BAD_ARGUMENT
exec 9>/run/lock/hesab-provider-ring-update.lock
flock -n 9 || stop UPDATE_RUNNING
[[ -f "$ui" && ! -L "$ui" ]] || stop PANEL_PATH
compose config -q
cid=$(compose ps -q app)
[[ -n "$cid" ]] || stop APP_OFFLINE
docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$cid" | grep -Fxq "$(realpath "$ui")" || stop PANEL_MOUNT
stage=$(mktemp "$(dirname "$ui")/.provider-ring.XXXXXXXX")
trap 'rm -f "$stage"' EXIT
cp -a "$ui" "$stage"
python3 -I - "$stage" "$src/provider_panel.py" <<'PY'
import hashlib,sys
from pathlib import Path
p,new=map(Path,sys.argv[1:])
orig=p.read_bytes()
patch=new.read_bytes()
marker=b'# HESAB_PROVIDER_PANEL_2\n'
if orig.count(marker)!=1 or not patch.startswith(marker):
    raise SystemExit('STOP=PANEL_MARKER')
prefix,tail=orig.split(marker,1)
if marker+tail==patch:
    print('RING_PATCH_ALREADY_PRESENT')
elif hashlib.sha256(marker+tail).hexdigest()!='6e29fca7e03ca1aa94a7ec55e670eac7810da5d5dacefcac7ce4a940922fefbd':
    raise SystemExit('STOP=UNRECOGNIZED_INSTALLED_PROVIDER_PATCH')
else:
    p.write_bytes(prefix+patch)
compile(p.read_bytes(),str(p),'exec')
PY
# Validate against the actual installed V11 template, before touching the host.
compose exec -T app python -c '
from app import main as m
import sys
scope=dict(vars(m))
exec(sys.stdin.read().split("_pp_base=TEMPLATES",1)[0],scope)
result=scope["_pp_apply"](m._pp_base)
assert "pp-balances" not in result and "ppProviderBalances" in result
assert result.count("گیگ مانده")==m._pp_base.count("گیگ مانده")
assert sum(r.path=="/control-room/provider-v2/balances" for r in m.app.router.routes)==1
print("RING_PREFLIGHT_OK")
' < "$src/provider_panel.py"
[[ ${1:-} == --apply ]] || exit 0
if cmp -s "$ui" "$stage"; then
    compose exec -T app python -c 'from app import main as m;assert "ppProviderBalances" in m.TEMPLATES["control_room.html"] and "pp-balances" not in m.TEMPLATES["control_room.html"]' || stop APP_PATCH_NOT_ACTIVE
    echo PROVIDER_RING_ALREADY_INSTALLED
    exit 0
fi
backup=$(mktemp -d /root/provider-ring.XXXXXXXX)
cp -a "$ui" "$backup/maya1_control.py"
echo "BACKUP=$backup"
rollback(){
    rc=$?
    trap - EXIT
    set +e
    rm -f "$stage"
    if cp -a "$backup/maya1_control.py" "$stage" && mv -f "$stage" "$ui" && compose up -d --no-deps --no-build --force-recreate app; then
        echo "UPDATE_FAILED_ROLLBACK_STARTED=$backup"
    else
        echo "UPDATE_FAILED_MANUAL_ROLLBACK_REQUIRED=$backup"
    fi
    exit "$rc"
}
trap rollback EXIT
mv -f "$stage" "$ui"
compose up -d --no-deps --no-build --force-recreate app
for attempt in {1..30}; do
    if compose exec -T app python -c '
import urllib.request
urllib.request.urlopen("http://localhost:8000/health",timeout=3).close()
from app import main as m
html=m.TEMPLATES["control_room.html"]
assert "ppProviderBalances" in html and "pp-balances" not in html
assert sum(r.path=="/control-room/provider-v2/balances" for r in m.app.router.routes)==1
assert m._th11_Path("/srv/provider-v2/balances.json").is_file()
' >/dev/null 2>&1; then
        trap - EXIT
        echo PROVIDER_RING_INSTALLED
        exit 0
    fi
    sleep 2
done
stop HEALTH
