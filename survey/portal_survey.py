# HESAB_CUSTOMER_SURVEY_GATE_V1
# Additive customer survey + server-side one-time gate.
# Loaded last, after v2.py, login_activity.py, service overlays and billing.
import base64 as _srv_base64
import gzip as _srv_gzip
import json as _srv_json
from urllib.parse import urlsplit as _srv_urlsplit
from fastapi.responses import HTMLResponse as _srv_HTMLResponse
from fastapi.responses import RedirectResponse as _srv_Redirect
from fastapi.responses import JSONResponse as _srv_JSON
from fastapi import Form as _srv_Form, Request as _srv_Request

_SURV_HTML_GZIP64 = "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"
_SURV_HTML = _srv_gzip.decompress(_srv_base64.b64decode(_SURV_HTML_GZIP64)).decode('utf-8')
_SURV_SESSION_VERSION = 1

# Old cookies do not carry survey_v. Signed cookies remain cryptographically
# valid in isolation, but are no longer accepted by the V2 portal.
_surv_old_session_phone = _v2_session_phone

def _surv_cookie_phone(request):
    phone = _surv_old_session_phone(request)
    if not phone:
        return None
    try:
        data = session_signer.loads(
            request.cookies.get('moshtarakin_customer', ''),
            max_age=60 * 60 * 24 * 30,
        )
    except (BadSignature, SignatureExpired):
        return None
    if data.get('survey_v') != _SURV_SESSION_VERSION:
        return None
    return phone

_v2_session_phone = _surv_cookie_phone


def _surv_status(phone):
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute('''
                SELECT CASE
                    WHEN EXISTS (SELECT 1 FROM customer_survey_responses WHERE phone=e.phone)
                    THEN 'finished' ELSE 'questions'
                END AS status
                FROM customer_survey_eligible e WHERE e.phone=%s
            ''', (phone,))
            row = cur.fetchone()
            return row['status'] if row else 'unavailable'


def _surv_has_to_answer(phone):
    return _surv_status(phone) == 'questions'


# Retain existing portal login validation and audit logging, but reissue
# the portal cookie with a new signed survey_v claim. Do not rotate the
# shared signing secret: that would break other payment-related signatures.
_surv_login_routes = [r for r in app.router.routes if getattr(r,'path',None)=='/login'
                      and 'POST' in (getattr(r,'methods',set()) or set())]
if len(_surv_login_routes) != 1 or not callable(globals().get('_pla_login_with_activity')):
    raise RuntimeError('SURVEY_FAIL_UNEXPECTED_LOGIN_ROUTE')
if _surv_login_routes[0].endpoint is not _pla_login_with_activity:
    raise RuntimeError('SURVEY_FAIL_UNEXPECTED_LOGIN_WRAPPER')
_surv_previous_login = _pla_login_with_activity

def _surv_login(request: _srv_Request, phone: str = _srv_Form(...)):
    response = _surv_previous_login(request, phone)
    original_cookie = response.headers.get('set-cookie', '')
    normalized = normalize_phone(phone)
    if response.status_code not in (302, 303) or not normalized \
            or not original_cookie.startswith('moshtarakin_customer='):
        return response
    # Replace—not duplicate—the existing Set-Cookie header.
    response.raw_headers[:] = [(k,v) for k,v in response.raw_headers
                            if not (k.lower() == b'set-cookie' and
                                    v.lstrip().startswith(b'moshtarakin_customer='))]
    response.set_cookie(
        'moshtarakin_customer',
        session_signer.dumps({'phone': normalized, 'survey_v':_SURV_SESSION_VERSION}),
        max_age=60*60*24*30, httponly=True, secure=True, samesite='lax', path='/'
    )
    if _surv_has_to_answer(normalized):
        response.headers['location'] = '/survey'
    return response

app.router.routes.remove(_surv_login_routes[0])
app.add_api_route('/login', _surv_login, methods=['POST'])


_SURV_HEADERS = {
    'Cache-Control': 'private,no-store',
    'Referrer-Policy': 'same-origin',
    'X-Content-Type-Options': 'nosniff',
}
_SURV_DIRECT_COOKIE = 'hesab_survey'
_SURV_DIRECT_MAX_AGE = 3600


def _surv_direct_phone(request):
    try:
        data = session_signer.loads(
            request.cookies.get(_SURV_DIRECT_COOKIE, ''),
            salt='hesab-direct-survey',
            max_age=_SURV_DIRECT_MAX_AGE,
        )
    except (BadSignature, SignatureExpired):
        return None
    return data['phone']


@app.get('/survey', include_in_schema=False)
def _surv_page(request: _srv_Request):
    portal_phone = _v2_session_phone(request)
    phone = portal_phone or _surv_direct_phone(request)
    mode = 'identify'
    if phone:
        mode = _surv_status(phone)
    if portal_phone and mode != 'questions' and request.query_params.get('direct') != '1':
        return _srv_Redirect('/', status_code=303, headers=_SURV_HEADERS)
    html = (_SURV_HTML.replace('__SURVEY_CSRF__', csrf_for(phone) if phone else '')
            .replace('__SURVEY_MODE__', mode)
            .replace('__SURVEY_PORTAL__', 'true' if portal_phone else 'false')
            .replace('__SURVEY_LOGIN_ERROR__', 'true' if request.query_params.get('error') == 'phone' else 'false'))
    return _srv_HTMLResponse(html, headers=_SURV_HEADERS)


@app.post('/survey/identify', include_in_schema=False)
def _surv_identify(request: _srv_Request, phone: str = _srv_Form(...)):
    origin = request.headers.get('origin')
    if origin and _srv_urlsplit(origin).netloc != request.url.netloc:
        return _srv_JSON({'error': 'bad_origin'}, status_code=403)
    normalized = normalize_phone(phone)
    if normalized:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute('SELECT 1 FROM customer_survey_eligible WHERE phone=%s', (normalized,))
                if not cur.fetchone() or not phone_exists(conn, normalized):
                    normalized = None
    if not normalized:
        return _srv_Redirect('/survey?direct=1&error=phone', status_code=303, headers=_SURV_HEADERS)
    response = _srv_Redirect('/survey?direct=1', status_code=303, headers=_SURV_HEADERS)
    response.set_cookie(
        _SURV_DIRECT_COOKIE,
        session_signer.dumps({'phone': normalized}, salt='hesab-direct-survey'),
        max_age=_SURV_DIRECT_MAX_AGE, httponly=True, secure=True,
        samesite='lax', path='/survey',
    )
    return response


_SURV_SINGLE = {
    'speed': {'عالی','متوسط','ضعیف'},
    'support': {'عالی','متوسط','ضعیف'},
    'priority': {'سرعت بالای دانلود و آپلود','پایداری اتصال و قطع نشدن',
                 'پینگ پایین','اتصال سریع به VPN',
                 'باز شدن بدون مشکل سایت‌ها و اپلیکیشن‌ها'},
}
_SURV_MULTI = {
    'speedIssues': {'سرعت پایین','قطع و وصل شدن مکرر','وصل نشدن به VPN',
                    'پینگ بالا','مشکل در باز شدن بعضی برنامه‌ها و سایت‌ها'},
    'uses': {'اینستاگرام','ترید و بازارهای مالی','فریلنسری و دورکاری',
             'بازی‌های آنلاین','کاربر حرفه‌ای اینستاگرام',
             'سرویس‌های پخش موسیقی','هوش مصنوعی',
             'خرید آنلاین از سایت‌های خارجی','موارد دیگر'},
    'operator': {'همراه اول','ایرانسل','رایتل','مخابرات','شاتل',
                 'سایر ارائه‌دهندگان'},
    'hours': {'صبح (۶ تا ۱۲)','ظهر (۱۲ تا ۱۶)','عصر (۱۶ تا ۲۰)',
              'شب (۲۰ تا ۲۴)','نیمه‌شب (۰۰ تا ۶)','در تمام ساعات روز'},
}
_SURV_TEXT = {'speedDetails':1600,'supportDetails':1600,
              'usesOther':600,'operatorOther':600,'opinion':2000}

def _surv_validate(data):
    if not isinstance(data, dict) or len(data)>18:
        return None
    clean = {}
    for name, choices in _SURV_SINGLE.items():
        value = data.get(name, '')
        if not isinstance(value,str) or value not in choices:
            return None
        clean[name] = value
    for name, choices in _SURV_MULTI.items():
        value = data.get(name, [])
        if not isinstance(value,list) or len(value)>len(choices) or \
                not all(isinstance(x,str) and x in choices for x in value) \
                or len(value)!=len(set(value)):
            return None
        clean[name]=value
    for name, max_len in _SURV_TEXT.items():
        value = data.get(name, '')
        if not isinstance(value,str) or len(value)>max_len:
            return None
        clean[name]=value.strip()
    if not clean['uses'] or not clean['operator'] or not clean['hours']:
        return None
    if not clean['opinion']:
        return None
    if 'موارد دیگر' in clean['uses'] and not clean['usesOther']:
        return None
    if 'سایر ارائه‌دهندگان' in clean['operator'] and not clean['operatorOther']:
        return None
    if 'در تمام ساعات روز' in clean['hours'] and len(clean['hours'])>1:
        return None
    if clean['speed']=='عالی':
        clean['speedIssues']=[]; clean['speedDetails']=''
    if clean['support']=='عالی':
        clean['supportDetails']=''
    if 'موارد دیگر' not in clean['uses']:
        clean['usesOther']=''
    if 'سایر ارائه‌دهندگان' not in clean['operator']:
        clean['operatorOther']=''
    return clean


@app.post('/survey/submit', include_in_schema=False)
async def _surv_submit(request: _srv_Request):
    phone = _v2_session_phone(request) or _surv_direct_phone(request)
    if not phone:
        return _srv_JSON({'error':'login_required'}, status_code=401)
    if not verify_csrf(phone, request.headers.get('x-csrf-token','')):
        return _srv_JSON({'error':'bad_token'}, status_code=403)
    content_length = request.headers.get('content-length','')
    if content_length.isdigit() and int(content_length)>24000:
        return _srv_JSON({'error':'too_large'},status_code=413)
    raw = await request.body()
    if len(raw)>24000:
        return _srv_JSON({'error':'too_large'},status_code=413)
    try:
        parsed = _srv_json.loads(raw)
    except (UnicodeError,ValueError):
        return _srv_JSON({'error':'bad_json'},status_code=400)
    payload = _surv_validate(parsed)
    if payload is None:
        return _srv_JSON({'error':'invalid_response'},status_code=422)
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute('''
                INSERT INTO customer_survey_responses (phone,display_name,payload)
                SELECT e.phone, e.display_name, %s::jsonb
                FROM customer_survey_eligible e WHERE e.phone=%s
                ON CONFLICT(phone) DO NOTHING
                RETURNING phone
            ''',(_srv_json.dumps(payload,ensure_ascii=False),phone))
            inserted=cur.fetchone()
            if not inserted:
                cur.execute('SELECT 1 FROM customer_survey_responses WHERE phone=%s', (phone,))
                if not cur.fetchone():
                    return _srv_JSON({'error':'account_unavailable'},status_code=403)
        conn.commit()
    return _srv_JSON({'ok':True},headers=_SURV_HEADERS)


# Scope the gate to customer-facing paths. Do not intercept payment provider
# callbacks/webhooks, admin panel, health, login, or public static files.
_SURV_GATED_EXACT = {'/','/payments/history','/pay','/pay-all',
                     '/payment/return','/payment/status','/payment/dismiss'}
_SURV_GATED_PREFIXES = ('/pay/','/disable/','/my-file/','/my/',
                        '/payment/success/','/jafari/',)

@app.middleware('http')
async def _surv_gate(request: _srv_Request, call_next):
    path = request.url.path
    if path == '/my' or path.startswith('/my/'):
        # Legacy V1 account portal is retired for customers: do not allow
        # old V1 cookies to serve as an alternative to mandatory survey.
        return _srv_Redirect('/',status_code=303)
    gated = path in _SURV_GATED_EXACT or any(path.startswith(p) for p in _SURV_GATED_PREFIXES)
    if gated:
        phone = _v2_session_phone(request)
        if phone and _surv_has_to_answer(phone):
            if request.method.upper() in ('GET','HEAD'):
                return _srv_Redirect('/survey',status_code=303,
                                     headers={'Cache-Control':'private,no-store'})
            return _srv_JSON({'error':'survey_required'},status_code=403)
    return await call_next(request)
