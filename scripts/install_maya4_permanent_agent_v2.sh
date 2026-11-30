#!/usr/bin/env bash
# Install Maya4 permanent replacement operator and restricted agent.
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo STOP_ROOT_REQUIRED;exit 2; }
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/solo-backhaul/operator-v2
AGENT=/usr/local/sbin/hesab-vpn-dash-agent
DUAL=/usr/local/bin/dual
[[ -f "$AGENT" && ! -L "$AGENT" && -L "$DUAL" ]]
case "$(readlink -f "$DUAL")" in
 "$DEST/maya4_solo_operator_v1.py"|"$DEST/maya4_solo_operator_v2.py") ;;
 *) echo STOP_UNEXPECTED_HELPER;exit 3 ;;
esac
ip -j -4 address | python3 -c 'import json,sys;assert any(a.get("local")=="5.10.249.206" for i in json.load(sys.stdin) for a in i.get("addr_info",[]))'
for f in maya4_rotation_v2.py maya4_solo_operator_v2.py hesab_vpn_dash_maya4_agent_v2.py;do
 [[ -s "$SRC/$f" ]]
 python3 -m py_compile "$SRC/$f"
done
exec 8>/var/lib/hesab-vpn-dash-v1/submit.lock
flock -n 8
exec 9>/run/solo-direct-operator-v2.lock
flock -n 9
[[ -z "$(systemctl list-units 'hesab-vpn-dash-*.service' --state=running,activating --no-legend --no-pager --plain)" ]] || { echo STOP_ACTIVE_PANEL_JOB;exit 3; }
[[ ! -e /etc/solo-backhaul/maya4-rotation.json && ! -e /var/lib/hesab-vpn-dash-v1/review-required.json ]] || { echo STOP_EXISTING_ROTATION_REQUIRES_REVIEW;exit 3; }
BKP="$(mktemp -d /root/maya4-permanent-v2-install.XXXXXX)"
cp -a "$AGENT" "$BKP/agent"
cp -a "$DUAL" "$BKP/dual"
for f in maya4_rotation_v2.py maya4_solo_operator_v2.py;do
 if [[ -e "$DEST/$f" ]];then cp -a "$DEST/$f" "$BKP/$f";fi
done
DONE=0
rollback(){
 rc=$?
 trap - EXIT
 if (( DONE == 0 ));then
  cp -a "$BKP/agent" "$AGENT"
  ln -s "$(readlink "$BKP/dual")" "$DUAL.rollback-$$"
  mv -Tf "$DUAL.rollback-$$" "$DUAL"
  for f in maya4_rotation_v2.py maya4_solo_operator_v2.py;do
   if [[ -f "$BKP/$f" ]];then cp -a "$BKP/$f" "$DEST/$f";else rm -f "$DEST/$f";fi
  done
  echo INSTALL_ROLLBACK_COMPLETE
 fi
 echo "BACKUP=$BKP"
 exit "$rc"
}
trap rollback EXIT
install -m 0700 -o root -g root "$SRC/maya4_rotation_v2.py" "$DEST/maya4_rotation_v2.py"
install -m 0700 -o root -g root "$SRC/maya4_solo_operator_v2.py" "$DEST/maya4_solo_operator_v2.py"
python3 "$DEST/maya4_solo_operator_v2.py" self-test
python3 "$DEST/maya4_solo_operator_v2.py" rotation-preflight
python3 "$SRC/hesab_vpn_dash_maya4_agent_v2.py" --self-test
install -m 0700 -o root -g root "$SRC/hesab_vpn_dash_maya4_agent_v2.py" "$AGENT.new-$$"
mv -Tf "$AGENT.new-$$" "$AGENT"
ln -s "$DEST/maya4_solo_operator_v2.py" "$DUAL.next-$$"
mv -Tf "$DUAL.next-$$" "$DUAL"
DONE=1
flock -u 9
flock -u 8
echo SUCCESS=MAYA4_PERMANENT_ROTATION_AGENT_V2
echo NO_TUNNEL_OR_FIREWALL_CHANGES_DURING_INSTALL=TRUE
