#!/usr/bin/env bash
# On Maya3 Iran only. Installs a dedicated restricted SSH key and agent.
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo STOP_ROOT_REQUIRED;exit 2; }
SOURCE="$(cd "$(dirname "$0")" && pwd)/hesab_vpn_dash_maya3_agent_v1.py"
DEST=/usr/local/sbin/hesab-vpn-dash-agent
KEY=/root/.ssh/hesab_vpn_candidate
[[ -s "$SOURCE" ]] || { echo STOP_AGENT_SOURCE_MISSING;exit 2; }
ip -j -4 address show | python3 -c 'import json,sys;assert any(a.get("local")=="185.215.230.221" for i in json.load(sys.stdin) for a in i.get("addr_info",[]))'
python3 /root/maya3-solo-v1/maya3_solo_migration_v1.py verify
python3 -m py_compile "$SOURCE"
python3 "$SOURCE" --self-test
test "$(readlink -f /usr/local/bin/dual)" = /opt/solo-backhaul/operator-v2/maya3_solo_operator_v2.py
if [[ -e "$DEST" || -L "$DEST" ]];then
 [[ -f "$DEST" && ! -L "$DEST" ]] && cmp -s "$SOURCE" "$DEST" || { echo STOP_UNEXPECTED_EXISTING_AGENT;exit 3; }
fi
mkdir -p -m 700 /root/.ssh
[[ ! -L /root/.ssh ]]
echo "Paste ONLY the public key printed by management --prepare (ssh-ed25519 ...):"
IFS= read -r PUB </dev/tty
python3 - "$PUB" <<'PY'
import base64,sys,struct
p=sys.argv[1].split()
assert len(p) in (2,3) and p[0]=="ssh-ed25519","Only a dedicated ED25519 public key accepted"
raw=base64.b64decode(p[1],validate=True)
assert raw[:15]==b"\x00\x00\x00\x0bssh-ed25519" and len(raw)==51
PY
if [[ -e "$KEY" || -L "$KEY" || -e "$KEY.pub" || -L "$KEY.pub" ]];then
 [[ -f "$KEY" && ! -L "$KEY" && -f "$KEY.pub" && ! -L "$KEY.pub" ]]
 [[ "$(stat -c '%a:%u' "$KEY")" == 600:0 ]]
else
 ssh-keygen -q -t ed25519 -N '' -f "$KEY" -C hesab-vpn-fresh-foreign
fi
install -m 0700 -o root -g root "$SOURCE" "$DEST"
install -d -m 0700 -o root -g root /var/lib/hesab-vpn-dash-v1
python3 - "$PUB" <<'PY'
import os,sys,fcntl
from pathlib import Path
pub=" ".join(sys.argv[1].split()[:2])
line='restrict,command="/usr/local/sbin/hesab-vpn-dash-agent" '+pub
path=Path("/root/.ssh/authorized_keys")
assert not path.is_symlink()
fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,"r+") as f:
    fcntl.flock(f,fcntl.LOCK_EX)
    assert os.fstat(f.fileno()).st_uid==0 and not os.fstat(f.fileno()).st_mode&0o022
    text=f.read()
    matches=[x for x in text.splitlines() if pub.split()[1] in x.split()]
    assert not matches or matches==[line],"Public key already authorized with unexpected permissions"
    if not matches:
        f.seek(0,os.SEEK_END)
        f.write(("" if not text or text.endswith("\n") else "\n")+line+"\n")
        f.flush();os.fsync(f.fileno())
PY
python3 /root/maya3-solo-v1/maya3_solo_migration_v1.py verify
echo SUCCESS=MAYA3_VPN_DASH_AGENT_READY
echo NO_XUI_BACKHAUL_FIREWALL_SERVICE_CHANGES=TRUE
