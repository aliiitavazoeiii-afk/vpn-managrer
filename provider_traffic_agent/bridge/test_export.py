import json, tempfile
from pathlib import Path
from export import publish
with tempfile.TemporaryDirectory() as d:
    out=Path(d)
    def test(n):
        data={'format':'HESAB_PROVIDER_TRAFFIC_AGENT_V1','servers':{s:dict(state='observed',remaining_gb=n,last_observation=dict(fetched_at=1234),secret='private') for s in ('maya1','maya-s3','maya4')}}
        publish(out,data)
        raw=(out/'balances.json').read_text()
        assert 'private' not in raw
        return json.loads(raw)['servers']['maya1']['remaining_gb']
    for n in (0,134.16,526): assert test(n)==n
    for n in (None,-1,True,float('nan'),'12'): assert test(n) is None
    out.chmod(0o777)
    try: test(1)
    except RuntimeError: pass
    else: raise AssertionError
print('EXPORT_TESTS_OK')
