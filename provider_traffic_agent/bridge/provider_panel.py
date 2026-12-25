# HESAB_PROVIDER_PANEL_2
import math as _pp_math

def _pp_read(now):
    p = _th11_Path('/srv/provider-v2/balances.json')
    out = {}
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 12000:
            return out
        rows = _th11_json.loads(p.read_text())['servers']
        for sid in _TH11_NAMES:
            row = rows[sid]
            sample = row.get('last_observation') or {}
            ts = sample.get('fetched_at')
            n = row.get('remaining_gb')
            if (row.get('state') == 'observed' and type(ts) is int and
                type(n) in (int,float) and _pp_math.isfinite(n) and 0 <= n <= 1e9 and
                0 <= now-ts <= (300 if n<30 else 900 if n<=100 else 1800)+180):
                out[sid] = [n,ts]
    except Exception:
        return {}
    return out

def _pp_balances(request: _th11_Request):
    if not _th11_json_auth(request):
        return _th11_JSON({},status_code=403)
    return _th11_JSON(_pp_read(int(_th11_time.time())),headers={'Cache-Control':'private,no-store'})

# Keep the existing V10/V11 cards and their render lifecycle. Never substitute
# NIC estimates for missing provider readings.
_pp_js = r'''
const ppProviderBalances=Object.create(null);
let ppProviderBusy=false;
async function ppRefreshProvider(){
 if(ppProviderBusy)return;
 ppProviderBusy=true;
 let data={};
 try{
  const res=await fetch("/control-room/provider-v2/balances",{
    credentials:"same-origin",cache:"no-store",
    headers:{"X-Control-CSRF":t10CSRF},signal:AbortSignal.timeout(12000)});
  if(res.ok)data=await res.json();
 }catch(e){}
 for(const id of ["maya1","maya-s3","maya4"]){
  const row=data?.[id];
  const value=Array.isArray(row)?row[0]:null;
  ppProviderBalances[id]=typeof value==="number"&&Number.isFinite(value)&&value>=0?value:null;
 }
 ppProviderBusy=false;
 renderCards();
}
'''

def _pp_apply(template):
    changes = (
        ('const t9State={};', 'const t9State={};'+_pp_js),
        ('''const quotaUsable=quota.state==="ok"&&
      ["verified","estimated"].includes(quota.traffic_state)&&
      Number.isFinite(Number(quota.remaining_gb));
   const estimateOK=estimate.state==="provisional"&&
      typeof estimate.estimated_remaining_gb==="number"&&
      Number.isFinite(estimate.estimated_remaining_gb);
   const remaining=quotaUsable?Number(quota.remaining_gb):
      estimateOK?Number(estimate.estimated_remaining_gb):null;''',
         'const remaining=ppProviderBalances[id]??null;'),
        ('strong.title=estimateOK&&!quotaUsable?"مانده تخمینی از RX؛ هنوز تأییدشده دیتاسنتر نیست":"مانده ترافیک";',
         ''),
        ('if(low)create("div","کمتر از ۱۰ گیگ · تخمینی",btn,"t10-low");',
         ''),
        ('setInterval(t9Refresh,60000);',
         'setInterval(t9Refresh,60000);\nppRefreshProvider();\nsetInterval(ppRefreshProvider,60000);'),
    )
    if ('pp-balances' in template or 'ppProviderBalances' in template or
        't10-compact-css' not in template or 'th11-traffic-link' not in template or
        template.count('create("small","گیگ مانده",ringCore);') != 1 or
        template.count('const low=remaining!==null&&remaining<=10;') != 1):
        raise RuntimeError('Unsupported Control Room ring template')
    for before, after in changes:
        if template.count(before) != 1:
            raise RuntimeError('Provider ring anchor changed: '+before[:65])
        template=template.replace(before,after,1)
    _th11_Jinja().parse(template)
    return template

_pp_base=TEMPLATES['control_room.html']
if not callable(_th11_json_auth):
    raise RuntimeError('Unsupported Control Room authentication')
_pp_text=_pp_apply(_pp_base)
TEMPLATES['control_room.html']=_pp_text
if hasattr(env.loader,'mapping'):
    env.loader.mapping.update(TEMPLATES)
env.cache.clear()
app.add_api_route('/control-room/provider-v2/balances',_pp_balances,methods=['GET'])
