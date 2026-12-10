# HESAB_SURVEY_RESULTS_ADMIN_V1
# Read-only admin dashboard; follows existing authenticated /portal-logins report.
from fastapi import Request as _srma_Request, Depends as _srma_Depends
from sqlalchemy.orm import Session as _srma_Session
from sqlalchemy import text as _srma_text

_SRMA_TEMPLATE = r'''{% extends "base.html" %}
{% block title %}نظرسنجی کاربران · حساب VPN{% endblock %}
{% block heading %}نظرسنجی کاربران{% endblock %}
{% block subheading %}پاسخ‌های ثبت‌شده به تفکیک شماره موبایل و نام کاربر{% endblock %}
{% block content %}
<style>
.srv-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:20px 0}
.srv-card{border:1px solid #31415b;border-radius:16px;padding:20px;background:#111b2b;color:#f3f7ff}
.srv-card small{color:#a6b5ca;display:block;font-size:12px}.srv-card strong{display:block;font-size:27px;margin-top:6px}
.srv-toolbar{display:flex;flex-wrap:wrap;gap:9px;margin:14px 0}.srv-toolbar input,.srv-toolbar select,.srv-toolbar button{font:inherit;border-radius:10px;padding:10px;background:#0c1524;color:white;border:1px solid #48536c}.srv-toolbar button{background:#4a37a5;cursor:pointer}
.srv-table{width:100%;border-collapse:collapse;min-width:820px}.srv-table th,.srv-table td{padding:13px 12px;border-bottom:1px solid #334054;text-align:right;vertical-align:top;font-size:12px;color:#dbe5f8}.srv-table th{color:#a4bad5;font-size:11px}
.srv-wrapper{overflow:auto;background:#0d1726;border:1px solid #334054;border-radius:15px}.srv-value{max-width:350px;white-space:pre-wrap;line-height:1.95;word-break:break-word}.srv-empty{color:#aac2db;text-align:center;padding:25px}.srv-muted{color:#97a9c1}.srv-badge{border-radius:30px;display:inline-block;padding:4px 9px;background:#394858;color:#e5effb}.srv-badge.ok{background:#173a30;color:#b8f5d4}.srv-detail{max-width:370px;white-space:pre-wrap;word-break:break-word;color:#c2d4e9}
@media(max-width:700px){.srv-stats{grid-template-columns:1fr}.srv-card{padding:14px}}
</style>
<div class="srv-stats">
  <div class="srv-card"><small>کاربران مشمول نظرسنجی</small><strong>{{ stats.total }}</strong></div>
  <div class="srv-card"><small>نظرسنجی‌های تکمیل‌شده</small><strong>{{ stats.answered }}</strong></div>
  <div class="srv-card"><small>در انتظار ثبت نظر</small><strong>{{ stats.pending }}</strong></div>
</div>
<form class="srv-toolbar" method="get" action="/survey-results">
  <input name="q" type="search" placeholder="جستجوی نام یا شماره موبایل" value="{{ query }}">
  <select name="status">
    <option value="all" {% if status=='all' %}selected{% endif %}>همه کاربران</option>
    <option value="answered" {% if status=='answered' %}selected{% endif %}>ثبت‌شده</option>
    <option value="pending" {% if status=='pending' %}selected{% endif %}>در انتظار پاسخ</option>
  </select>
  <button type="submit">جستجو</button>
</form>
<div class="srv-wrapper"><table class="srv-table">
 <thead><tr><th>شماره</th><th>نام کاربر</th><th>وضعیت</th><th>کیفیت اتصال</th><th>پشتیبانی</th><th>موارد مصرف</th><th>اپراتور / اولویت / زمان</th><th>نظر و دلایل</th><th>تاریخ ثبت</th></tr></thead>
 <tbody>
 {% for row in rows %}
 <tr>
 <td dir="ltr">{{ row.phone }}</td><td>{{ row.display_name }}</td>
 <td>{% if row.submitted_at %}<span class="srv-badge ok">ثبت‌شده</span>{% else %}<span class="srv-badge">ثبت‌نشده</span>{% endif %}</td>
 <td>{{ row.payload.speed if row.payload else '—' }}</td><td>{{ row.payload.support if row.payload else '—' }}</td>
 <td class="srv-value">{{ row.payload.uses|join('، ') if row.payload else '—' }}{% if row.payload and row.payload.usesOther %} ({{ row.payload.usesOther }}){% endif %}</td>
 <td class="srv-value">{% if row.payload %}اینترنت: {{ row.payload.operator|join('، ') }}{% if row.payload.operatorOther %} ({{ row.payload.operatorOther }}){% endif %}
{% if row.payload.priority %}اولویت: {{ row.payload.priority }}{% endif %}
ساعت مصرف: {{ row.payload.hours|join('، ') }}{% else %}—{% endif %}</td>
 <td class="srv-detail">{% if row.payload %}نظر: {{ row.payload.opinion }}
{% if row.payload.speedIssues %}مشکلات: {{ row.payload.speedIssues|join('، ') }}{% endif %}
{% if row.payload.speedDetails %}توضیح اتصال: {{ row.payload.speedDetails }}{% endif %}
{% if row.payload.supportDetails %}توضیح پشتیبانی: {{ row.payload.supportDetails }}{% endif %}{% else %}—{% endif %}</td>
 <td>{{ row.submitted_at_text }}</td>
 </tr>
 {% else %}<tr><td colspan="9" class="srv-empty">موردی یافت نشد.</td></tr>{% endfor %}
 </tbody></table></div>
{% endblock %}'''

if 'survey_admin.html' in TEMPLATES:
    raise RuntimeError('SURVEY_FAIL_ADMIN_ALREADY_INSTALLED')
TEMPLATES['survey_admin.html']=_SRMA_TEMPLATE
_srma_base=TEMPLATES.get('base.html','')
if _srma_base.count('</nav>')!=1:
    raise RuntimeError('SURVEY_FAIL_ADMIN_NAV_NOT_FOUND')
_srma_link='''<a href="/survey-results" class="{{ 'active' if request.url.path.startswith('/survey-results') else '' }}"><i>◉</i><span>نظرسنجی</span></a>\n'''
if 'href="/survey-results"' not in _srma_base:
    TEMPLATES['base.html']=_srma_base.replace('</nav>',_srma_link+'</nav>',1)
if hasattr(env.loader,'mapping'):
    env.loader.mapping.update(TEMPLATES)


def _srma_report(request: _srma_Request, db: _srma_Session = _srma_Depends(get_db)):
    # Existing admin authentication middleware is required and verified
    # with an unauthenticated HTTP check by the installation script.
    query=(request.query_params.get('q') or '').strip()[:75]
    status=(request.query_params.get('status') or 'all').strip()
    if status not in ('all','answered','pending'):
        status='all'
    pattern='%'+query.replace('%','\\%').replace('_','\\_')+'%'
    counts=db.execute(_srma_text('''
        SELECT (SELECT count(*) FROM customer_survey_eligible) AS total,
               (SELECT count(*) FROM customer_survey_responses) AS answered
    ''')).mappings().one()
    stats={'total':int(counts['total']), 'answered':int(counts['answered'])}
    stats['pending']=max(0,stats['total']-stats['answered'])
    results=db.execute(_srma_text('''
       SELECT e.phone, e.display_name, r.payload, r.submitted_at
       FROM customer_survey_eligible e
       LEFT JOIN customer_survey_responses r ON r.phone=e.phone
       WHERE (:q='' OR e.phone ILIKE :pattern
              OR COALESCE(e.display_name,'') ILIKE :pattern)
         AND (:state='all' OR (:state='answered' AND r.phone IS NOT NULL)
              OR (:state='pending' AND r.phone IS NULL))
       ORDER BY r.submitted_at DESC NULLS LAST, e.phone
       LIMIT 500
    '''),{'q':query,'pattern':pattern,'state':status}).mappings().all()
    rows=[]
    for r in results:
        d=dict(r)
        d['submitted_at_text'] = _pla_when(r['submitted_at']) if r['submitted_at'] else '—'
        rows.append(d)
    return render('survey_admin.html',request,rows=rows,stats=stats,query=query,status=status)

app.add_api_route('/survey-results',_srma_report, methods=['GET'],include_in_schema=False)
