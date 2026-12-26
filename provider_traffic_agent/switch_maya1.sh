#!/bin/bash
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)
app=/opt/hesab-provider-traffic-agent
state=/var/lib/hesab-provider-traffic-agent/state
out=/var/lib/hesab-provider-export-v3/balances.json
timer=hesab-provider-traffic.timer
fail(){ echo "STOP=$1"; exit 1; }
[[ $EUID == 0 && ${1:-} =~ ^[1-9][0-9]{0,11}$ ]] || fail INPUT
exec 8>/run/lock/hesab-provider-switch.lock
flock -n 8 || fail BUSY
cd /opt/vpn-control-center
compose(){ docker compose -f docker-compose.yml -f docker-compose.sms.yml "$@"; }
[[ -f $app/export.py && -f $app/agent.py && -f $state/config.json && -d $state && ! -L $state ]] || fail PATH
systemctl is-active --quiet "$timer" || fail TIMER
for unit in app sms-gateway; do
 compose exec -T "$unit" python -c 'import pathlib;assert pathlib.Path("/srv/provider-v2/balances.json").is_file()' || fail MOUNT
done
# Only migrate the reviewed version or refresh an already updated installation.
if ! cmp -s "$src/agent.py" "$app/agent.py"; then
 [[ $(sha256sum "$app/agent.py" | cut -d' ' -f1) == 7ebc6b63e718752da776bffdcc689d3e5f2bb28f8ea0f280cb7a6b6cbd0241f8 ]] || fail UNKNOWN_AGENT_VERSION
fi
backup=$(mktemp -d /root/maya1-provider.XXXXXXXX)
echo "BACKUP=$backup"
changed=0
finish(){
 rc=$?
 trap - EXIT
 set +e
 if ((changed)); then
   ok=1
   cp -aT "$backup/agent.py" "$app/agent.py" || ok=0
   for name in config.json state.json snapshot.json; do
     cp -aT "$backup/$name" "$state/$name" || ok=0
   done
   cp -aT "$backup/balances.json" "$out" || ok=0
   echo "ROLLBACK_OK=$ok"
 fi
 systemctl start "$timer" || { echo TIMER_RESTART_FAILED; exit 1; }
 exit "$rc"
}
trap finish EXIT
systemctl stop "$timer"
for i in {1..160}; do
 status=$(systemctl show -p ActiveState --value hesab-provider-traffic.service)
 [[ $status == inactive || $status == failed ]] && break
 sleep 2
done
[[ $status == inactive || $status == failed ]] || fail COLLECTOR_BUSY
for path in "$app/agent.py" "$state/config.json" "$state/state.json" "$state/snapshot.json" "$out"; do
 [[ -f $path && ! -L $path ]] || fail PRIVATE_FILE
 cp -a "$path" "$backup/"
done
changed=1
install -m 0644 "$src/agent.py" "$app/agent.py"
hesab-provider-traffic switch-maya1 "$1"
runuser -u hesab-provider -- /usr/bin/python3 -I "$app/export.py"
digest=$(sha256sum "$out" | cut -d' ' -f1)
for unit in app sms-gateway; do
 compose exec -T "$unit" python -c '
import hashlib,json,sys,time
b=open("/srv/provider-v2/balances.json","rb").read()
r=json.loads(b)["servers"]["maya1"]
assert hashlib.sha256(b).hexdigest()==sys.argv[1]
assert r["state"]=="observed" and 0<=time.time()-r["last_observation"]["fetched_at"]<180
print(sys.argv[2],"MAYA1_BALANCE_GB",r["remaining_gb"])
' "$digest" "$unit" || fail DELIVERY
done
changed=0
echo MAYA1_PROVIDER_SWITCH_OK
