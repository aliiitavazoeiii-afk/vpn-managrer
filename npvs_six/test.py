import json,base64,runpy
from fastapi import FastAPI
from jinja2 import Environment
from pathlib import Path
class DB:
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def cursor(self):return self
    def execute(self,*a):pass
    def fetchall(self):return [{'subscription_id':4}]
    def fetchone(self):return None
p='09111111111'
def accounts(*args):
    return [dict(id=i,phone=p if i!=3 else '09222222222',display_name='علی <script>',followup_state='cut' if i==5 else None) for i in range(1,6)]
app=FastAPI()
ns=runpy.run_path(str(Path(__file__).with_name('portal.py')),init_globals=dict(app=app,db_conn=DB,jinja=Environment(autoescape=True),_v2_session_phone=lambda req:req,active_subscriptions=accounts,_SV2_HTML='<a href="/my-file/download">دریافت فایل .npvs ←</a>'))
from allocate import allocate,HOSTS
ids=list(range(1,783,2))
a,counts=allocate(ids,{})
assert list(counts.values())==[66,65,65,65,65,65]
assert allocate(reversed(ids),{})[0]==a
assert allocate(ids[1:]+[900],a)[0][900]==HOSTS[0]
ns['_nv_list'].__globals__['_NV_SIX']=allocate(range(1,392),{})[0]
for sid,h in a.items():
 data=ns['_nv_bytes'](dict(host=h,display_name='test',login='maya'+str(sid)))
 profile=json.loads(data.split(b'\n')[1])['configs'][0]
 assert profile['address']==h+':22' and base64.b64decode(profile['sshConfig']['sshHost'][6:]).decode()==h
page=ns['_nv_list'](p).body.decode()
assert page.count('دانلود NPVS')==2 and '<script>' not in page
for i in (1,2):
 r=ns['_nv_get'](p,i)
 assert r.body.startswith(b'NPVO1\n') and 'no-store' in r.headers['cache-control']
 c=json.loads(r.body.split(b'\n')[1])['configs'][0]['sshConfig']
 assert c['sshPassword']=='npvs1:' and base64.b64decode(c['sshUsername'][6:]).decode()=='maya'+str(i)
 assert c['sshPort']==22 and base64.b64decode(c['sshHost'][6:])==HOSTS[i-1].encode()
for i in (3,4,5,6,-1):assert ns['_nv_get'](p,i).status_code==404
assert ns['_nv_get'](None,1).status_code==404
assert ns['_nv_list'](None).status_code==303
print('GROUP_AND_DOWNLOAD_TESTS_OK')
