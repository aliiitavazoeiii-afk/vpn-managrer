# HESAB_NPVS_SIX_V1
import base64 as _b64, json as _json, re as _re
from urllib.parse import quote as _quote
from fastapi import Request as _Req
from fastapi.responses import HTMLResponse as _HTML, Response as _Res, RedirectResponse as _Go

_NV_SIX={} # mapping
_NV_HEADERS={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'}
def _nv_bytes(row):
    def enc(v):
        return 'npvs1:'+_b64.b64encode(v.encode()).decode()
    obj={'name':row['display_name'] or row['login'],'type':'SSH','address':row['host']+':22',
         'sshConfig':{'sshHost':enc(row['host']),'sshPort':22,'sshUsername':enc(row['login']),'sshPassword':enc('')}}
    return b'NPVO1\n'+_json.dumps({'configs':[obj]},ensure_ascii=False,separators=(',',':')).encode()

def _nv_attachment(row):
    name=_re.sub(r'[^\w -]','_',row['display_name'] or '').strip()[:55] or 'SSH'
    sid=int(row['id'])
    fn=_quote(f'{name}-{sid}.npvs',safe='')
    return _Res(_nv_bytes(row), media_type='application/octet-stream',
       headers={**_NV_HEADERS,'Content-Disposition':f"""attachment; filename="SSH-{sid}.npvs"; filename*=UTF-8''{fn}"""})

def _nv_phone(request):
    p=_v2_session_phone(request)
    return p if p and _re.fullmatch('09[0-9]{9}',p) else None

def _nv_rows(conn,p):
    accounts=active_subscriptions(conn,p)
    rows=[dict(a,login=_NV_LOGINS[int(a['id'])],host=_NV_SIX[int(a['id'])]) for a in accounts
          if a.get('phone')==p and int(a['id']) in _NV_SIX and a.get('followup_state')!='cut']
    if not rows:return []
    with conn.cursor() as cur:
        cur.execute("""SELECT DISTINCT subscription_id FROM waiting_vpn_controls
            WHERE subscription_id=ANY(%s) AND state IS DISTINCT FROM 'restored'""",
            ([int(a['id']) for a in rows],))
        blocked={int(r['subscription_id']) for r in cur.fetchall()}
    return [r for r in rows if int(r['id']) not in blocked]

_NV_CHECK='__CHECK__'
_NV_LOGINS=__LOGINS__
_NV_JS="""<script>
(async()=>{
 const key="maya383", expected="__CHECK__";
 const start=location.pathname==="/my-file/start";
 const pw=start?location.hash.slice(1):sessionStorage.getItem(key);
 if(start)history.replaceState(null,"",location.pathname);
 const msg=document.getElementById("nvmsg");
 if(!pw || !/^[a-zA-Z0-9_-]{24}$/.test(pw) ||
 Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(pw))),v=>v.toString(16).padStart(2,"0")).join("")!==expected){
 msg.textContent="لینک اختصاصی دریافت فایل را در همین مرورگر باز کنید.";return;}
 if(start){sessionStorage.setItem(key,pw);location.replace("/");return;}
 msg.textContent="فایل هر نفر را دانلود و در NPV Tunnel وارد کنید.";
 for(const a of document.querySelectorAll("a[data-file]")){
 a.onclick=async(e)=>{
 e.preventDefault();
 try{
 const r=await fetch(a.dataset.file,{cache:"no-store",redirect:"error"});
 if(!r.ok)throw Error();
 const text=await r.text();
 if(!text.startsWith("NPVO1\\n"))throw Error();
 const obj=JSON.parse(text.slice(6));
 obj.configs[0].sshConfig.sshPassword="npvs1:"+btoa(pw);
 const url=URL.createObjectURL(new Blob(["NPVO1\\n",JSON.stringify(obj)],{type:"application/octet-stream"}));
 const b=document.createElement("a");b.href=url;b.download=a.dataset.name;document.body.appendChild(b);b.click();b.remove();
 setTimeout(()=>URL.revokeObjectURL(url),60000);
 }catch{msg.textContent="دانلود انجام نشد. دوباره وارد پنل شوید.";}
 };
 a.hidden=false;
 }
})().catch(()=>{document.getElementById("nvmsg").textContent="لینک را در مرورگر اصلی گوشی باز کنید.";});
</script>"""
@app.get('/my-file/start',include_in_schema=False)
def _nv_start():
    return _HTML('<!doctype html><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><p dir="rtl" id="nvmsg">در حال ورود به پنل</p>'+_NV_JS,headers=_NV_HEADERS)

_NV_TEMPLATE="""<!doctype html><html dir="rtl" lang="fa"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>دریافت فایل</title>
<link rel="stylesheet" href="/assets/v2.css"><style>
body{background:#f4f6fa;color:#172238;margin:0;font-family:Vazirmatn,Tahoma,sans-serif}
main{max-width:560px;margin:6vh auto;padding:20px}article{background:white;padding:20px;border-radius:20px}
h1{font-size:22px}p{font-size:14px;line-height:2}a{color:#2452ae;text-decoration:none}
.nv{display:flex;align-items:center;justify-content:space-between;border-top:1px solid #e5eaf2;gap:10px;padding:16px 0;overflow-wrap:anywhere}
.btn{font:inherit;font-size:14px;background:#193c91;color:white;border:0;padding:12px 16px;border-radius:12px;white-space:nowrap}
small{display:block;color:#63728b;margin-top:4px}</style><main><a href="/">بازگشت به حساب من</a>
<h1>دریافت فایل اتصال</h1><article>
{% if msg %}<p>{{ msg|e }}</p>{% endif %}
{% if rows %}<p><span id="nvmsg">لینک اختصاصی را در همین مرورگر باز کنید.</span></p>
{% for r in rows %}<div class="nv"><div>{{ (r.display_name or r.login)|e }}<small>اشتراک {{ r.id }} · <bdi>{{ r.host }}</bdi></small></div>
<a hidden class="btn" href="#" data-file="/my-file/account/{{ r.id }}" data-name="{{ (r.display_name or r.login)|e }}-{{ r.id }}.npvs">دانلود NPVS</a></div>{% endfor %}{% endif %}
{{ extra|safe }}</article></main></html>"""
def _nv_page(msg='',rows=(),extra='',status=200):
    return _HTML(jinja.from_string(_NV_TEMPLATE).render(msg=msg,rows=rows,extra=extra)+_NV_JS,headers=_NV_HEADERS,status_code=status)

def _nv_list(request:_Req):
    p=_nv_phone(request)
    if not p:return _Go('/',303)
    with db_conn() as conn:
        rows=_nv_rows(conn,p)
        with conn.cursor() as cur:
            cur.execute('SELECT 1 FROM customer_private_npvs WHERE phone=%s',(p,))
            legacy=bool(cur.fetchone())
    return _nv_page('' if rows else 'اشتراک فعالی برای دریافت فایل پیدا نشد.',rows,
      '<a href="/my-file/download">فایل قبلی پشتیبانی</a>' if legacy else '')

def _nv_get(request:_Req,sid:int):
    p=_nv_phone(request)
    if p and 0<sid<2**63:
        with db_conn() as conn:
            for row in _nv_rows(conn,p):
                if int(row['id'])==sid:return _nv_attachment(row)
    return _Res(status_code=404,headers=_NV_HEADERS)

if _SV2_HTML.count('href="/my-file/download"')!=1:
    raise RuntimeError('Expected one v1 download link')
_SV2_HTML=_SV2_HTML.replace('href="/my-file/download"','href="/my-file/accounts"',1).replace('دریافت فایل .npvs ←','انتخاب و دانلود فایل ←',1)
for _nv_path,_nv_fn in [('/my-file/accounts',_nv_list),('/my-file/account/{sid}',_nv_get)]:
    if any(r.path==_nv_path for r in app.router.routes):raise RuntimeError('Duplicate NPV route')
    app.add_api_route(_nv_path,_nv_fn,methods=['GET'],include_in_schema=False)
