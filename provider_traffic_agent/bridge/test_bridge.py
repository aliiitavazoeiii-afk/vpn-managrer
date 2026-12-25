import json,tempfile,math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    dest=root/'provider-v2'
    dest.mkdir()
    path=dest/'balances.json'
    names=['maya1','maya-s3','maya4']
    scope=dict(_ma12_Path=lambda x:path,_MA12_ROOT=root,_ma12_json=json,_MA12_NAMES=names,_ma12_nonnegative=lambda x:float(x),_th11_Path=lambda x:path,_th11_json=json,_TH11_NAMES=names,_pp_math=math)
    exec(Path('gateway.py').read_text().split('@app.get')[0],scope)
    exec(Path('provider_panel.py').read_text().split('def _pp_balances')[0],scope)
    for n,age,valid in [(0,2,True),(9,481,False),(30,800,True),(120,1981,False),(100,-1,False),(None,0,False)]:
        path.write_text(json.dumps(dict(servers={s:dict(state='observed',remaining_gb=n,last_observation=dict(fetched_at=3000-age)) for s in names})))
        assert bool(scope['_pp_read'](3000))==valid
        assert all((r['state']=='observed')==valid for r in scope['_pp_gateway_rows'](3000).values())
    path.write_text('bad')
    assert not scope['_pp_read'](3000)
    assert all(r['state']=='unavailable' for r in scope['_pp_gateway_rows'](3000).values())
print('BRIDGE_TESTS_OK')
