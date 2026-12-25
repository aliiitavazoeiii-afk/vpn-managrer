#!/bin/bash
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)
cd /opt/vpn-control-center
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
ui=patches/maya1_control.py
gw=sms_gateway/server.py
base=/var/lib/hesab-provider-export-v3
drop=/etc/systemd/system/hesab-provider-traffic.service.d
agent=/opt/hesab-provider-traffic-agent
stop(){ echo "STOP=$1"; exit 1; }
[[ $EUID == 0 ]] || stop root
systemctl is-active --quiet hesab-provider-traffic.timer || stop TIMER
grep -q 'def _th11_json_auth' "$ui" || stop PANEL_V11_REQUIRED
grep -q 'def _ma12_owner_low_traffic' "$gw" || stop GATEWAY_V12_REQUIRED
grep -q '/srv/maya-live/phase1:ro' docker-compose.sms.yml || stop GATEWAY_MOUNT
grep -q '/srv/maya-live:ro' docker-compose.sms.yml || stop PANEL_MOUNT
if grep -q HESAB_PROVIDER_PANEL_2 "$ui" || grep -q HESAB_PROVIDER_GATEWAY_2 "$gw"; then stop ALREADY_PATCHED; fi
[[ ! -e "$drop/export.conf" && ! -e "$agent/export.py" && ! -e "$base" && ! -L "$base" ]] || stop EXISTING_EXPORT
[[ -x /usr/sbin/runuser && -x /usr/bin/head ]] || stop READER_MISSING
for dir in "$agent" /var/lib; do
  [[ "$(realpath "$dir")" == "$dir" && "$(stat -c %u "$dir")" == 0 && -z "$(find "$dir" -maxdepth 0 -perm /022 -print)" ]] || stop "CHECK_PATH_$dir"
done
compose config -q
for service in app sms-gateway; do
  [[ -n "$(compose ps -q "$service")" ]] || stop "OFFLINE_$service"
done
compose exec -T app python -c 'from app import main as m;import sys;exec(sys.stdin.read(),vars(m));assert "ppProviderBalances" in m.TEMPLATES["control_room.html"] and "pp-balances" not in m.TEMPLATES["control_room.html"];print("PANEL_PREFLIGHT_OK")' < "$src/provider_panel.py"
compose exec -T sms-gateway python -c 'import server,sys;exec(sys.stdin.read(),vars(server));assert len(server._pp_gateway_rows(0))==3;print("GATEWAY_PREFLIGHT_OK")' < "$src/gateway.py"
echo PREFLIGHT_OK
[[ ${1:-} == --apply ]] || exit 0
backup=$(mktemp -d /root/provider-v2.XXXXXXXX)
echo "BACKUP=$backup"
cp -a "$ui" "$gw" docker-compose.sms.yml "$backup/"
old=$(docker inspect -f '{{.Image}}' "$(compose ps -q sms-gateway)")
tag=$(docker inspect -f '{{.Config.Image}}' "$(compose ps -q sms-gateway)")
[[ "$tag" != sha256:* && "$tag" != *@* ]] || stop IMAGE_REFERENCE
docker tag "$old" "hesab-provider-backup:${backup##*.}"
recreate=0
rollback(){
  rc=$?
  trap - EXIT
  set +e
  cp -a "$backup/docker-compose.sms.yml" docker-compose.sms.yml
  cp -a "$backup/server.py" "$gw"
  cp -a "$backup/maya1_control.py" "$ui"
  docker tag "$old" "$tag"
  rm -f "$drop/export.conf" "$agent/export.py"
  if [[ -d "$base" && ! -L "$base" ]]; then rm -f "$base/balances.json"; rmdir "$base"; fi
  systemctl daemon-reload
  if ((recreate)); then compose up -d --no-deps --no-build --force-recreate app sms-gateway; fi
  echo "INSTALL_FAILED_CHECK_ROLLBACK=$backup"
  exit "$rc"
}
trap rollback EXIT
install -d -m 0755 "$drop"
install -d -m 0755 -o hesab-provider "$base"
install -m 0644 "$src/export.py" "$agent/export.py"
printf '[Service]\nExecStartPost=/usr/bin/python3 -I %s/export.py\n' "$agent" > "$drop/export.conf"
systemctl daemon-reload
runuser -u hesab-provider -- /usr/bin/python3 -I "$agent/export.py"
echo EXPORT_OK
python3 -I "$src/mount.py"
compose config -q
printf '\n\n' >> "$gw"
cat "$src/gateway.py" >> "$gw"
compose build sms-gateway
printf '\n\n' >> "$ui"
cat "$src/provider_panel.py" >> "$ui"
recreate=1
compose up -d --no-deps --no-build --force-recreate app sms-gateway
for attempt in {1..30}; do
  if compose exec -T app python -c 'import urllib.request;urllib.request.urlopen("http://localhost:8000/health",timeout=3);from app import main as m;assert hasattr(m,"_pp_balances");assert m._th11_Path("/srv/provider-v2/balances.json").is_file()' >/dev/null 2>&1 &&
     compose exec -T sms-gateway python -c 'import urllib.request,urllib.error,server;assert (server._ma12_Path("/srv/provider-v2/balances.json")).is_file()
try: urllib.request.urlopen("http://localhost:8090/v6/maya/provider",timeout=3)
except urllib.error.HTTPError as e: assert e.code in (401,403)
else: raise RuntimeError("missing auth")' >/dev/null 2>&1; then
    trap - EXIT
    echo PROVIDER_V2_INSTALLED
    exit 0
  fi
  sleep 2
done
stop HEALTH
