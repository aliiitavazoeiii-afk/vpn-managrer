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
         'sshConfig':{'sshHost':enc(row['host']),'sshPort':22,'sshUsername':enc(row['login']),'sshPassword':enc(row.get('key',''))}}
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
import hashlib as _nv_hash, hmac as _nv_hmac
def _nv_key(request):
    with open('/run/maya383-link',encoding='ascii') as f:
        key=f.read().strip().partition('#')[2]
    if not _re.fullmatch(r'[A-Za-z0-9_-]{24}',key) or not _nv_hmac.compare_digest(_nv_hash.sha256(key.encode()).hexdigest(),_NV_CHECK):
        raise RuntimeError("Download configuration mismatch")
    return key

@app.get('/my-file/start',include_in_schema=False)
def _nv_start():
    return _Go('/my-file/accounts#accounts',303,headers=_NV_HEADERS)

_NV_TEMPLATE="""<!doctype html><html dir="rtl" lang="fa"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>دریافت فایل</title>
<link rel="stylesheet" href="/assets/v2.css"><style>
body{background:#f4f6fa;color:#172238;margin:0;font-family:Vazirmatn,Tahoma,sans-serif}
main{max-width:620px;margin:20px auto;padding:20px}article{background:white;padding:20px;border-radius:20px}
h1{font-size:22px}p{font-size:14px;line-height:2}a{color:#2452ae;text-decoration:none}
.nv{display:flex;align-items:center;justify-content:space-between;border-top:1px solid #e5eaf2;gap:10px;padding:16px 0;overflow-wrap:anywhere}
.btn{font:inherit;font-size:14px;background:#193c91;color:white;border:0;padding:12px 16px;border-radius:12px;white-space:nowrap}
small{display:block;color:#63728b;margin-top:4px}
.notice{background:#fff8e8;border:1px solid #eed9a5;border-radius:16px;padding:16px;margin-bottom:16px;font-size:15px;line-height:1.95}
.notice h2{font-size:19px;color:#854600;margin:0}
.notice p,.notice ol{font-size:inherit;margin:8px 0}
.notice ol{padding-inline-start:23px}
.nv>div{min-width:0}.btn{flex-shrink:0}
@media(max-width:420px){main{padding:8px}article{padding:14px}.nv{align-items:stretch;flex-direction:column;gap:9px}.btn{text-align:center}}
</style><main><a href="/">بازگشت به حساب من</a>
<h1>دریافت فایل اتصال</h1>
<section class="notice"><h2>توجه کنید</h2>
<p>با توجه به احتمال محدود شدن دسترسی به اینترنت بین‌الملل، این سرورها به‌صورت موقت در اختیار شما قرار گرفته‌اند.</p>
<p><strong>سرورها و فایل‌های قبلی‌تان را به هیچ عنوان پاک نکنید.</strong> امکان ارسال دوبارهٔ آن‌ها را ندارم.</p>
<p>کاربران زیرمجموعه می‌توانند با شماره همراه سرگروه وارد پنل شوند و فایل خودشان را از فهرست پایین دریافت کنند.</p>
<strong>روش نصب در NPV Tunnel</strong>
<ol><li>کنار نام خودتان روی «دانلود NPVS» بزنید.</li>
<li>فایل دانلودشده را باز کنید و برنامهٔ NPV Tunnel را برای باز کردن آن انتخاب کنید.</li>
<li>سرور به‌صورت خودکار به فهرست کانفیگ‌ها اضافه می‌شود. روی آن بزنید تا انتخاب شود، سپس اتصال را برقرار کنید.</li></ol>
<p>لطفاً نصب را طبق همین مراحل انجام دهید. به دلیل تعداد زیاد کاربران، امکان راهنمایی تلفنی برای نصب ندارم.</p>
<p>اگر سرور قطع و وصل شد یا مشکلی داشت، لطفاً پیام ندهید. خودم مرتب اتصال‌ها را بررسی می‌کنم.</p>
<p>بابت محدودیت‌ها و مشکلات پیش‌آمده عذر می‌خواهم. امیدوارم به‌زودی دوباره اتصال پایداری داشته باشیم.</p></section>
<article>
{% if msg %}<p>{{ msg|e }}</p>{% endif %}
{% if rows %}<strong>فایل‌های شما</strong>
{% for r in rows %}<div class="nv"><div>{{ (r.display_name or r.login)|e }}<small>اشتراک {{ r.id }} · <bdi>{{ r.host }}</bdi></small></div>
<a class="btn" href="/my-file/account/{{ r.id }}" download="{{ (r.display_name or r.login)|e }}-{{ r.id }}.npvs">دانلود NPVS</a></div>{% endfor %}{% endif %}
{{ extra|safe }}</article></main></html>"""
def _nv_page(msg='',rows=(),extra='',status=200):
    return _HTML(jinja.from_string(_NV_TEMPLATE).render(msg=msg,rows=rows,extra=extra),headers=_NV_HEADERS,status_code=status)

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
                if int(row['id'])==sid:
                    return _nv_attachment(dict(row,key=_nv_key(request)))
    return _Res(status_code=404,headers=_NV_HEADERS)

if _SV2_HTML.count('href="/my-file/download"')!=1:
    raise RuntimeError('Expected one v1 download link')
_SV2_HTML=_SV2_HTML.replace('href="/my-file/download"','href="/my-file/accounts"',1).replace('دریافت فایل .npvs ←','انتخاب و دانلود فایل ←',1)
for _nv_path,_nv_fn in [('/my-file/accounts',_nv_list),('/my-file/account/{sid}',_nv_get)]:
    if any(r.path==_nv_path for r in app.router.routes):raise RuntimeError('Duplicate NPV route')
    app.add_api_route(_nv_path,_nv_fn,methods=['GET'],include_in_schema=False)

def _nv_first(page):
    link='href="/my-file/accounts"'
    if page.count(link)!=1:
        raise RuntimeError("Expected one account download link")
    pos=page.index(link)
    stack=[]
    for tag in _re.finditer(r'</?section\b[^>]*>',page[:pos],_re.I):
        if tag.group()[1]=='/':
            if stack: stack.pop()
        else:
            stack.append(tag.start())
    if not stack: raise RuntimeError("File card section missing")
    start=stack[-1]
    end=_re.search(r'</section\s*>',page[pos:],_re.I)
    if not end: raise RuntimeError("Unclosed file card")
    stop=pos+end.end()
    card=page[start:stop]
    rest=page[:start]+page[stop:]
    root=_re.search(r'<main\b[^>]*>',rest,_re.I) or _re.search(r'<body\b[^>]*>',rest,_re.I)
    at=root.end() if root else 0
    first=_re.search(r'<section\b|href=["\x27]/\?view=payments',rest[at:],_re.I)
    limit=at+first.start() if first else len(rest)
    head=_re.search(r'</header\s*>',rest[at:limit],_re.I)
    if head: at+=head.end()
    elif not root: at=limit
    return rest[:at]+card+rest[at:]
_SV2_HTML=_nv_first(_SV2_HTML)
if callable(globals().get('_pla_previous_home')):
    _nv_old_home=_pla_previous_home
    def _nv_home(request):
        if set(request.query_params)=={'welcome'} and request.query_params.get('welcome')=='1' and not request.cookies.get('moshtarakin_checkout') and _nv_phone(request):
            return _Go('/',303)
        return _nv_old_home(request)
    _pla_previous_home=_nv_home
