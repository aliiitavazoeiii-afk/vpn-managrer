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
