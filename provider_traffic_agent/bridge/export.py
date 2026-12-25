from pathlib import Path
import os,json,tempfile
root=Path('/opt/vpn-control-center/maya_extra_sync/phase1/provider-v2')
source=Path('/var/lib/hesab-provider-traffic-agent/state/snapshot.json')
data=json.loads(source.read_text())
assert data['format']=='HESAB_PROVIDER_TRAFFIC_AGENT_V1'
rows={}
for sid in ('maya1','maya-s3','maya4'):
    r=data['servers'][sid]
    ts=(r.get('last_observation') or {}).get('fetched_at')
    n=r.get('remaining_gb')
    rows[sid]={'state':'observed' if r['state']=='observed' else 'unknown',
               'last_observation':{'fetched_at':ts if type(ts) is int else None},
               'remaining_gb':n if type(n) in (int,float) else None}
fd,tmp=tempfile.mkstemp(dir=root)
try:
    with os.fdopen(fd,'w') as stream:
        json.dump({'servers':rows},stream,allow_nan=False)
    os.chmod(tmp,0o644)
    os.replace(tmp,root/'balances.json')
finally:
    Path(tmp).unlink(missing_ok=True)
