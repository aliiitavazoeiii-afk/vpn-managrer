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
