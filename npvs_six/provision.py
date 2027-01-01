"""Run on the panel host only. No secrets go to git."""
import json, os, secrets, subprocess, sys, tempfile, base64
from pathlib import Path
from collections import Counter
hosts=[n+'.biya2film.top' for n in 'yek do se chahar panj shish'.split()]

installer=r'''#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
host=__HOST__
[[ $EUID == 0 ]]
exec 8>/run/maya-six-install.lock
flock -n 8
ip4=$(getent ahostsv4 "$host" | awk '{print $1}' | sort -u)
[[ "$ip4" =~ ^[0-9.]+$ ]] && ip -o -4 addr show | awk '{split($4,a,"/");print a[1]}' | grep -Fxq "$ip4" || { echo "STOP_DNS_OR_HOST $host"; exit 1; }
test -x /usr/sbin/nologin
systemctl is-active --quiet ssh
sshd -t
dir=/root/maya-six-users
if [[ -e "$dir" ]]; then
  if [[ -f "$dir/done" ]] && cmp -s "$dir/done" <(printf '%s\n' "__BATCH__");then echo ALREADY_INSTALLED;exit 0;fi
  echo STOP_REVIEW_PREVIOUS_INSTALL;exit 1
fi
getent group mayanpv >/dev/null && { echo STOP_EXISTING_GROUP; exit 1; }
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
cat > "$tmp" <<'LIST'
__LIST__
LIST
while IFS=: read -r login digest; do
 [[ $login =~ ^maya[0-9]+$ && $digest == '$6$'* ]]
 if getent passwd "$login" >/dev/null;then echo "STOP_EXISTING_USER $login";exit 1;fi
done < "$tmp"
if ! command -v iptables >/dev/null || ! command -v ip6tables >/dev/null;then
 apt-get update
 NEEDRESTART_MODE=l DEBIAN_FRONTEND=noninteractive apt-get install -y iptables
fi
test ! -e /etc/systemd/system/maya-npv-filter.service
cfg=/etc/ssh/sshd_config
test -f "$cfg" && test ! -L "$cfg"
mkdir -m 700 "$dir"
cp -a "$cfg" "$dir/sshd_config.before"
cut -d: -f1 "$tmp" > "$dir/users"
touch "$dir/created"
groupadd --system mayanpv
rollback(){
 trap - ERR
 set +e
 while read -r u;do usermod -L "$u";done < "$dir/created"
 cat "$dir/sshd_config.before" > "$cfg"
 sshd -t && systemctl reload ssh
 echo "STOP_REVIEW $dir (created accounts locked)"
 exit 1
}
trap rollback ERR
cat > "$dir/filter" <<'FILTER'
#!/bin/bash
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
rule(){
 local cmd=$1
 shift
 "$cmd" -w -C OUTPUT -m owner --gid-owner mayanpv "$@" -j REJECT 2>/dev/null ||
 "$cmd" -w -I OUTPUT 1 -m owner --gid-owner mayanpv "$@" -j REJECT
}
for cmd in iptables ip6tables;do
 rule "$cmd" -m addrtype --dst-type LOCAL
 rule "$cmd" -p tcp --dport 25
done
for net in 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 172.16.0.0/12 192.168.0.0/16 224.0.0.0/4;do rule iptables -d "$net";done
for net in ::/128 ::1/128 fc00::/7 fe80::/10 ff00::/8;do rule ip6tables -d "$net";done
# Allow local DNS stub only.
for cmd in iptables ip6tables;do
 for proto in udp tcp;do
  "$cmd" -w -C OUTPUT -m owner --gid-owner mayanpv -o lo -p "$proto" --dport 53 -j ACCEPT 2>/dev/null ||
  "$cmd" -w -I OUTPUT 1 -m owner --gid-owner mayanpv -o lo -p "$proto" --dport 53 -j ACCEPT
 done
done
FILTER
cat > /etc/systemd/system/maya-npv-filter.service <<'UNIT'
[Unit]
Description=Restrict Maya SSH forwards
After=local-fs.target netfilter-persistent.service ufw.service
Before=ssh.service
[Service]
Type=oneshot
ExecStart=/bin/bash /root/maya-six-users/filter
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now maya-npv-filter.service
while read -r u;do
 useradd -M -d /nonexistent -s /usr/sbin/nologin -g mayanpv "$u"
 echo "$u" >> "$dir/created"
done < "$dir/users"
sshd -T -C user=root,host=localhost,addr=127.0.0.1 > "$dir/root.before"
cat >> "$cfg" <<'CFG'

# Maya temporary forwarding accounts
Match Group mayanpv
    PasswordAuthentication yes
    AuthenticationMethods password
    AllowTcpForwarding local
    AllowStreamLocalForwarding no
    AllowAgentForwarding no
    X11Forwarding no
    PermitTTY no
    PermitTunnel no
    PermitUserRC no
    MaxSessions 0
    ForceCommand /usr/sbin/nologin
CFG
sshd -t
sshd -T -C user=root,host=localhost,addr=127.0.0.1 > "$dir/root.after"
cmp "$dir/root.before" "$dir/root.after"
u=$(head -1 "$dir/users")
sshd -T -C user="$u",host=localhost,addr=127.0.0.1 > "$dir/effective"
for line in 'maxsessions 0' 'passwordauthentication yes' 'allowtcpforwarding local' 'disableforwarding no' 'permittty no' 'allowstreamlocalforwarding no' 'forcecommand /usr/sbin/nologin';do
 grep -Fxq "$line" "$dir/effective"
done
systemctl reload ssh
chpasswd -e < "$tmp"
while IFS=: read -r u digest;do
 getent shadow "$u" | cut -d: -f2 | grep -Fxq -f <(printf '%s\n' "$digest")
done < "$tmp"
printf '%s\n' "__BATCH__" > "$dir/done"
trap - ERR
echo "INSTALLED=$host USERS=$(wc -l < "$dir/users")"
'''

def build(work):
    os.umask(0o077)
    data=next(l[9:] for l in (work/'data').read_text().splitlines() if l.startswith('NPV_DATA='))
    mapping,ids=json.loads(data)
    if len(set(ids))!=383 or len(ids)!=383 or not all(type(i)==int and i>0 for i in ids):raise ValueError('unexpected snapshot')
    if Counter(mapping[str(i)] for i in ids)!=dict(zip(hosts,[64]*5+[63])):raise ValueError('unexpected distribution')
    dest=work/'ssh383'
    if dest.exists():raise SystemExit('STOP_ALREADY_GENERATED '+str(dest))
    stage=Path(tempfile.mkdtemp(dir=work,prefix='building-'))
    (stage/'private').mkdir()
    batch=secrets.token_hex(16)
    def enc(s):return 'npvs1:'+base64.b64encode(s.encode()).decode()
    with (stage/'credentials.tsv').open('x') as f:
        for h in hosts:
            name=h.split('.')[0]
            users=['maya'+str(i) for i in ids if mapping[str(i)]==h]
            keys=[secrets.token_urlsafe(18) for u in users]
            hashes=subprocess.check_output(['openssl','passwd','-6','-stdin'],input=''.join(k+'\n' for k in keys),text=True).splitlines()
            if len(hashes)!=len(users) or any(not x.startswith('$6$') for x in hashes):raise ValueError('hash failure')
            for u,k in zip(users,keys):
                f.write(f'{h}\t{u}\t{k}\n')
                config={'name':u,'address':h+':22','type':'SSH','sshConfig':{'sshHost':enc(h),'sshPort':22,'sshUsername':enc(u),'sshPassword':enc(k)}}
                (stage/'private'/(u+'.npvs')).write_bytes(b'NPVO1\n'+json.dumps({'configs':[config]},separators=(',',':')).encode())
            script=installer.replace('__HOST__',h).replace('__BATCH__',batch).replace('__LIST__','\n'.join(u+':'+v for u,v in zip(users,hashes)))
            target=stage/(name+'.sh')
            target.write_text(script)
            subprocess.run(['bash','-n',target],check=True)
            print(name,len(users))
    stage.rename(dest)
    print('GENERATED',dest)
if __name__=='__main__':build(Path(sys.argv[1]))
