"""Publish only reduced numeric observations; read private state as the collector."""
import json, os, subprocess, tempfile, math
from pathlib import Path

root = Path('/opt/vpn-control-center/maya_extra_sync/phase1/provider-v2')
source = Path('/var/lib/hesab-provider-traffic-agent/state/snapshot.json')

def reduced(data):
    if data.get('format') != 'HESAB_PROVIDER_TRAFFIC_AGENT_V1':
        raise ValueError('unexpected snapshot format')
    rows = {}
    for sid in ('maya1','maya-s3','maya4'):
        r = data['servers'][sid]
        ts = (r.get('last_observation') or {}).get('fetched_at')
        n = r.get('remaining_gb')
        good = (r.get('state') == 'observed' and type(ts) is int and 0 < ts < 10**11
                and type(n) in (int,float) and 0 <= n <= 1e9 and math.isfinite(n))
        rows[sid] = {'state':'observed' if good else 'unknown',
                     'last_observation':{'fetched_at':ts if good else None},
                     'remaining_gb':n if good else None}
    return {'servers':rows}

def publish(dest, data):
    if dest.resolve(strict=True) != dest or dest.stat().st_uid != os.geteuid() or dest.stat().st_mode & 0o022:
        raise RuntimeError('UNSAFE_EXPORT_PATH')
    fd,tmp=tempfile.mkstemp(dir=dest)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(reduced(data),stream,allow_nan=False)
        os.chmod(tmp,0o644)
        os.replace(tmp,dest/'balances.json')
    finally:
        Path(tmp).unlink(missing_ok=True)

if __name__=='__main__':
    result=subprocess.run(['/usr/sbin/runuser','-u','hesab-provider','--','/usr/bin/head','-c','12001',str(source)],
                          cwd='/',stdout=subprocess.PIPE,check=True,timeout=10)
    if len(result.stdout)>12000:
        raise ValueError('snapshot too large')
    publish(root,json.loads(result.stdout))
