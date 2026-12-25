# HESAB_PROVIDER_PANEL_2
import math as _pp_math

def _pp_read(now):
    p = _th11_Path('/srv/maya-live/phase1/provider-v2/balances.json')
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

_pp_html = r"""
<section dir="rtl" style="padding:14px;margin:12px 0;background:#192339;color:#edf3ff;border-radius:16px">
<strong>مانده به گزارش دیتاسنتر</strong>
<div id="pp-balances" style="display:flex;flex-wrap:wrap;gap:12px;margin-top:10px">در حال دریافت…</div>
<small>ساعت‌ها زمان خواندن پنل به وقت تهران هستند. آمار کارت شبکه جداست.</small>
</section>
<script>
(()=>{
const root=document.getElementById('pp-balances');
async function read(){
 let data={};
 try{
 const res=await fetch('/control-room/provider-v2/balances',{cache:'no-store',headers:{'X-Control-CSRF':'{{ ctrl_csrf }}'},signal:AbortSignal.timeout(12000)});
 if(res.ok)data=await res.json();
 }catch{}
 root.replaceChildren();
 for(const [id,name] of [['maya1','مایا ۱'],['maya-s3','مایا ۳'],['maya4','مایا ۴']]){
 const el=document.createElement('div'),row=data[id];
 el.style.cssText='flex:1;min-width:155px;background:#26344f;border-radius:12px;padding:12px';
 el.textContent=name+' · ';
 const value=document.createElement('strong');
 value.style.color=!row?'#cbd5e1':row[0]<10?'#ffa39f':row[0]<30?'#ffd580':'#79ede2';
 value.textContent=row?row[0].toLocaleString('fa-IR',{maximumFractionDigits:3})+' گیگ':'دادهٔ تازه نداریم';
 el.append(value);
 if(row){const t=document.createElement('div');t.style.fontSize='12px';t.textContent='خوانده‌شده در '+new Date(row[1]*1000).toLocaleTimeString('fa-IR',{timeZone:'Asia/Tehran'});el.append(t)}
 root.append(el);
 }
}
read();setInterval(read,60000);
})();
</script>
"""
_pp_base=TEMPLATES['control_room.html']
if _pp_base.count('{% block content %}') != 1 or 'ctrl_csrf' not in _pp_base or not callable(_th11_json_auth):
    raise RuntimeError('Unsupported Control Room template')
_pp_text=_pp_base.replace('{% block content %}','{% block content %}'+_pp_html,1)
_th11_Jinja().parse(_pp_text)
TEMPLATES['control_room.html']=_pp_text
if hasattr(env.loader,'mapping'):
    env.loader.mapping.update(TEMPLATES)
env.cache.clear()
app.add_api_route('/control-room/provider-v2/balances',_pp_balances,methods=['GET'])
