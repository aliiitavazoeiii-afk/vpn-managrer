# HESAB_SERVER_MANAGER_VPN_DASH_V1
# Add one overlay sibling button to existing V10/V11 cards; no changes to card
# clicks, financial logic, traffic calculations, XUI management or sensors.
import hmac as _sm1_hmac
import json as _sm1_json
import secrets as _sm1_secrets
import socket as _sm1_socket
from pathlib import Path as _sm1_Path
from fastapi import Request as _sm1_Request, HTTPException as _sm1_HTTPException
from fastapi.responses import JSONResponse as _sm1_JSON
from jinja2 import Environment as _sm1_Jinja

_SM1_NODES={"maya1":"MAYA1","maya-s3":"MAYA3","maya4":"MAYA4"}
_SM1_SOCKET=_sm1_Path("/srv/maya-live/vpn_dash_v1.sock")

def _sm1_admin(request):
    admin=request.session.get("admin")
    expected=settings.admin_username
    if not isinstance(admin,str) or not isinstance(expected,str) or not _sm1_hmac.compare_digest(admin.encode(),expected.encode()):
        raise _sm1_HTTPException(status_code=403,detail="Admin session required")

def _sm1_token(request):
    token=request.session.get("vpn_dash_v1_csrf")
    if not isinstance(token,str) or len(token)<32:
        token=_sm1_secrets.token_urlsafe(32)
        request.session["vpn_dash_v1_csrf"]=token
    return token

def _sm1_page(request:_sm1_Request,server:str):
    _sm1_admin(request)
    if server not in _SM1_NODES:raise _sm1_HTTPException(status_code=404)
    result=render("server_manager_v1.html",request,sm1_node=server,
                  sm1_label=_SM1_NODES[server],sm1_csrf=_sm1_token(request),
                  sm1_enabled=server=="maya1")
    result.headers["Cache-Control"]="private, no-store"
    return result

def _sm1_rpc(request:_sm1_Request,server:str,payload:dict):
    _sm1_admin(request)
    token=request.session.get("vpn_dash_v1_csrf","")
    given=request.headers.get("x-vpn-dash-csrf","")
    if (not isinstance(token,str) or len(token)<32 or
        not _sm1_hmac.compare_digest(token.encode(),given.encode()) or
        request.headers.get("origin")!="https://hesab.filmjadiid.ir" or
        request.headers.get("sec-fetch-site") not in (None,"same-origin")):
        raise _sm1_HTTPException(status_code=403,detail="Invalid VPN Dash request")
    if server!="maya1":
        return _sm1_JSON({"ok":False,"error":"Server integration not installed"},status_code=409)
    data=_sm1_json.dumps({"server":server,"request":payload}).encode()+b"\n"
    if len(data)>4096:
        raise _sm1_HTTPException(status_code=400,detail="Request too large")
    try:
        with _sm1_socket.socket(_sm1_socket.AF_UNIX,_sm1_socket.SOCK_STREAM) as sock:
            sock.settimeout(30)
            sock.connect(str(_SM1_SOCKET))
            sock.sendall(data);sock.shutdown(_sm1_socket.SHUT_WR)
            out=bytearray()
            while not out.endswith(b"\n") and len(out)<65536:
                part=sock.recv(min(8192,65536-len(out)))
                if not part:break
                out.extend(part)
        if not out.endswith(b"\n"):raise ValueError("Incomplete response")
        answer=_sm1_json.loads(out)
        if not isinstance(answer,dict) or type(answer.get("ok")) is not bool:raise ValueError("Invalid response")
        return _sm1_JSON(answer,headers={"Cache-Control":"private,no-store"})
    except (OSError,ValueError,TypeError):
        return _sm1_JSON({"ok":False,"error":"Server Manager bridge unavailable; do not retry a mutation blindly"},status_code=503,headers={"Cache-Control":"private,no-store"})

_SM1_HTML=r'''{% extends "base.html" %}
{% block title %}{{ sm1_label }} — Server Manager{% endblock %}
{% block heading %}{% endblock %}
{% block subheading %}{% endblock %}
{% block content %}
<style>
#sm1{max-width:920px;margin:18px auto 36px;padding:0 10px;font-family:inherit;color:#e2e8f0}
#sm1 *{box-sizing:border-box}
#sm1 .sm1-back{display:inline-block;color:#b6bfd0;text-decoration:none;font-size:12px;margin-bottom:13px}
#sm1 .sm1-console{background:#111827;border:1px solid #334155;border-radius:18px;padding:23px 25px;box-shadow:0 10px 30px #0003}
#sm1 .sm1-header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;direction:rtl}
#sm1 .sm1-header strong{font:700 18px system-ui,sans-serif;color:#4ade80;letter-spacing:.3px}
#sm1 .sm1-status{color:#9ca3af;font-size:11px}
#sm1 .sm1-rule{height:1px;background:#374151;margin:18px 0}
#sm1 .sm1-caption{font:500 12px system-ui,sans-serif;color:#9ca3af;text-align:right;direction:rtl;margin-bottom:8px;letter-spacing:.8px}
#sm1 .sm1-menu{display:grid;grid-template-columns:1fr;gap:4px;direction:rtl}
#sm1 button{font:inherit;cursor:pointer;border:1px solid #334155;border-radius:9px;background:#172233;color:#e2e8f0;padding:11px 12px;transition:background .15s}
#sm1 .sm1-menu button{display:flex;gap:12px;align-items:center;text-align:right;background:transparent;border-color:transparent;font:500 14px system-ui,sans-serif}
#sm1 .sm1-menu button span{font:700 14px ui-monospace,monospace;color:#4ade80}
#sm1 button:hover,#sm1 .sm1-menu button:hover{background:#203246;border-color:#425568}
#sm1 button:disabled{opacity:.4;cursor:not-allowed}
#sm1 .sm1-detail{border-top:1px solid #374151;margin-top:18px;padding-top:16px}
#sm1 .sm1-detail h3{margin:0 0 8px;font-size:16px;color:#e5e7eb}
#sm1 .sm1-hint{font-size:12px;color:#aab5c8;line-height:1.9}
#sm1 label{display:block;margin:10px 0 5px;font-size:12px;color:#aab5c8}
#sm1 input{width:100%;padding:10px 12px;background:#0b1220;border:1px solid #475569;border-radius:8px;color:#f1f5f9;direction:ltr;font:13px ui-monospace,monospace}
#sm1 .sm1-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
#sm1 .sm1-primary{background:#166534;color:white;border-color:#22c55e}
#sm1 .sm1-result{min-height:110px;max-height:420px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;direction:ltr;text-align:left;
 font:12px/1.75 ui-monospace,monospace;background:#0b1220;color:#b6e4cc;border:1px solid #273548;padding:15px;border-radius:10px;margin:12px 0 0}
#sm1 .sm1-hidden{display:none!important}
#sm1 .sm1-error{color:#fca5a5}
@media(max-width:600px){ #sm1 .sm1-console{padding:16px}#sm1 .sm1-menu{grid-template-columns:1fr}#sm1 .sm1-header strong{font-size:16px}}
</style>
<div id="sm1">
 <a class="sm1-back" href="/control-room">بازگشت به اتاق کنترل ←</a>
 <div class="sm1-console">
  <div class="sm1-header"><strong>{{ sm1_label }} — SOLO OPERATOR</strong><span class="sm1-status" id="sm1-state">VPN DASH V1</span></div>
  <div class="sm1-rule"></div>
  {% if not sm1_enabled %}<p class="sm1-hint">اتصال Server Manager این سرور هنوز نصب نشده است. هیچ عملیاتی اجرا نمی‌شود.</p>{% endif %}
  <div class="sm1-caption">COMMAND MENU</div>
  <div class="sm1-menu">
   <button type="button" data-action="status"><span>[1]</span>Status &amp; Public IPs</button>
   <button type="button" data-action="health"><span>[2]</span>Full Health Check</button>
   <button type="button" data-panel="replace"><span>[3]</span>Replace Foreign Server</button>
   <button type="button" data-panel="switch"><span>[4]</span>Switch Primary / Standby</button>
   <button type="button" data-action="optimizer"><span>[5]</span>Safe Optimizer</button>
   <button type="button" data-action="audit"><span>[6]</span>Cleanup Audit</button>
   <button type="button" data-action="standby-off"><span>[7]</span>Disable Standby</button>
   <button type="button" data-action="logs"><span>[8]</span>Service Logs</button>
  </div>
  <section class="sm1-detail sm1-hidden" id="sm1-replace">
   <h3>Replace Foreign Server</h3>
   <p class="sm1-hint">ابتدا Public Key اختصاصی را هنگام ساخت VPS جدید در پنل دیتاسنتر وارد کن. اثرانگشت ED25519 را مستقلاً از کنسول یا دیتاسنتر دریافت کن. این مرحله صرفاً سرور جدید را آماده می‌کند؛ انتقال ترافیک جداگانه تأیید می‌شود.</p>
   <button type="button" data-action="candidate-key">Show Candidate Public Key</button>
   <form id="sm1-replace-form" autocomplete="off">
    <label for="sm1-ip">New Foreign IPv4</label><input id="sm1-ip" required maxlength="15" placeholder="Public IPv4" inputmode="decimal">
    <label for="sm1-fingerprint">Verified SSH Host Fingerprint (ED25519)</label><input id="sm1-fingerprint" required maxlength="50" placeholder="SHA256:...">
    <label for="sm1-confirm">Confirmation: REPLACE + IP</label><input id="sm1-confirm" required maxlength="24" placeholder="REPLACE 1.2.3.4">
    <div class="sm1-actions"><button class="sm1-primary" type="submit">Stage New Foreign Server</button></div>
   </form>
   <p class="sm1-hint">ورود با رمز عبور پشتیبانی نمی‌شود. کلید خصوصی فقط روی سرور ایران نگهداری می‌شود.</p>
  </section>
  <section class="sm1-detail sm1-hidden" id="sm1-switch">
   <h3>Switch Primary / Standby</h3>
   <p class="sm1-hint">تغییر مسیر Xray ممکن است اتصال کاربران را کوتاه‌مدت قطع کند. پیش از انتقال، مقصد بررسی می‌شود. در صورت شکست، موتور Helper تلاش می‌کند تنظیم قبلی را برگرداند.</p>
   <div class="sm1-actions">
    <button type="button" data-action="standby-check">Check Both Lanes</button>
    <button type="button" data-action="switch-primary">Switch Primary</button>
    <button type="button" data-action="switch-standby">Switch Standby</button>
   </div>
  </section>
  <div class="sm1-rule"></div>
  <div class="sm1-caption">OPERATION OUTPUT</div>
  <div id="sm1-message" class="sm1-hint" aria-live="polite"></div>
  <pre class="sm1-result" id="sm1-output" tabindex="0">Select an operation.</pre>
  <p class="sm1-hint">گزارش‌های حساس فیلتر می‌شوند. Service Logs شمارش هشدارهای سرویس‌های فعال را نمایش می‌دهد، نه متن خام حاوی اطلاعات محرمانه.</p>
 </div>
</div>
<script>
(()=>{
 const enabled={{ sm1_enabled|tojson }};
 const node={{ sm1_node|tojson }},csrf={{ sm1_csrf|tojson }};
 const root=document.getElementById("sm1"), output=document.getElementById("sm1-output");
 const message=document.getElementById("sm1-message"),state=document.getElementById("sm1-state");
 const endpoint="/control-room/server-manager/"+encodeURIComponent(node)+"/rpc";
 const store="hesab-vpn-dash-job-"+node;
 const phrases={"optimizer":"OPTIMIZE","switch-primary":"SWITCH PRIMARY","switch-standby":"SWITCH STANDBY","standby-off":"STANDBY OFF"};
 let busy=false;
 function display(text,error=false){message.textContent=text;message.classList.toggle("sm1-error",error);}
 function lock(value){busy=value;root.querySelectorAll("button,input").forEach(el=>el.disabled=!enabled||busy);}
 async function rpc(payload){
  const res=await fetch(endpoint,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-VPN-Dash-CSRF":csrf},body:JSON.stringify(payload)});
  const data=await res.json();if(!data||typeof data.ok!=="boolean")throw Error("Invalid reply");return data;
 }
 function remember(id){try{sessionStorage.setItem(store,id)}catch(_){}}
 function forget(){try{sessionStorage.removeItem(store)}catch(_){}}
 async function poll(id){
  lock(true);state.textContent="JOB "+id.slice(0,8);
  try{
   const data=await rpc({op:"get",job:id});
   if(!data.ok)throw Error(data.error||"Job unavailable");
   if(data.output)output.textContent=data.output;
   state.textContent=String(data.state||"unknown").toUpperCase();
   if(data.state==="queued"||data.state==="running"){
     display("عملیات روی سرور در حال اجراست؛ بستن صفحه آن را لغو نمی‌کند.");
     setTimeout(()=>poll(id),2200);return;
   }
   if(data.state==="success")display("عملیات با موفقیت ثبت شد.");
   else if(data.state==="uncertain")display("نتیجه نامشخص است. عملیات حساس را بدون بررسی تکرار نکن.",true);
   else display("عملیات تأیید نشد. خروجی را بررسی کن.",true);
   forget();lock(false);
  }catch(e){display("ارتباط با Job قطع شد؛ برای بررسی وضعیت دوباره صفحه را باز کن.",true);lock(false);}
 }
 async function start(action,extra={}){
  if(!enabled||busy)return;
  lock(true);output.textContent="Submitting request...";display("");state.textContent="SUBMITTING";
  try{
   const data=await rpc({op:"start",action,...extra});
   if(data.job&&/^[a-f0-9]{32}$/.test(data.job)){remember(data.job);await poll(data.job);return;}
   display(data.error||"Request not confirmed",true);state.textContent="NOT CONFIRMED";lock(false);
  }catch(e){display("ارسال درخواست تأیید نشد؛ عملیات حساس را دوباره اجرا نکن.",true);state.textContent="UNCERTAIN";lock(false);}
 }
 root.querySelectorAll("[data-panel]").forEach(button=>button.addEventListener("click",()=>{
   document.getElementById("sm1-replace").classList.toggle("sm1-hidden",button.dataset.panel!=="replace");
   document.getElementById("sm1-switch").classList.toggle("sm1-hidden",button.dataset.panel!=="switch");
 }));
 root.querySelectorAll("[data-action]").forEach(button=>button.addEventListener("click",()=>{
   const action=button.dataset.action,phrase=phrases[action];
   if(phrase){
     const value=window.prompt("برای تأیید دقیقاً تایپ کن: "+phrase,"");
     if(value!==phrase)return;start(action,{confirm:value});
   }else start(action);
 }));
 document.getElementById("sm1-replace-form").addEventListener("submit",e=>{
   e.preventDefault();const ip=document.getElementById("sm1-ip").value.trim();
   const fingerprint=document.getElementById("sm1-fingerprint").value.trim();
   const confirm=document.getElementById("sm1-confirm").value.trim();
   if(!/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)||!/^SHA256:[A-Za-z0-9+/]{43}$/.test(fingerprint)||confirm!=="REPLACE "+ip){display("IP، اثرانگشت و تأیید را بررسی کن.",true);return;}
   start("replace",{target:ip,fingerprint,confirm});
 });
 lock(false);
 if(enabled){
  let id=null;try{id=sessionStorage.getItem(store)}catch(_){}
  if(id&&/^[a-f0-9]{32}$/.test(id))poll(id);else start("status");
 }else state.textContent="NOT CONNECTED";
})();
</script>
{% endblock %}
'''

_SM1_MAIN=TEMPLATES.get("control_room.html","")
_SM1_TOP='   const top=create("div",undefined,btn,"c4-card-top");'
_SM1_REACH='   const reach=create("div",undefined,top,"c4-reach "+(online?"is-ok":report.ok===false?"is-error":""));'
if ("t10-compact-css" not in _SM1_MAIN or "th11-traffic-link" not in _SM1_MAIN or
    _SM1_MAIN.count(_SM1_TOP)!=1 or _SM1_MAIN.count(_SM1_REACH)!=1 or
    "sm1-open" in _SM1_MAIN):
    raise RuntimeError("Server Manager requires unique live V10/V11 card layout")
_SM1_TOP_NEW=_SM1_TOP+r'''
   const manager=create("button","Server Manager",wrap,"sm1-open");
   manager.type="button";
   manager.setAttribute("aria-label","Server Manager "+c4HostLabel[id]);
   manager.onclick=e=>{e.stopPropagation();e.preventDefault();
     window.location.assign("/control-room/server-manager/"+encodeURIComponent(id));};
'''
_SM1_STYLE=r'''
<style id="sm1-card-style">
#c2-root .t10-wrapper{position:relative}
#c2-root .sm1-open{position:absolute;top:17px;left:50%;transform:translateX(-50%);z-index:3;
 border:1px solid #8b78db88;border-radius:9px;background:#262344;color:#f0edff;
 padding:7px 10px;font:600 11px system-ui,sans-serif;white-space:nowrap;cursor:pointer}
#c2-root .sm1-open:hover,#c2-root .sm1-open:focus-visible{background:#40366c;border-color:#b4a2ff;outline:2px solid #9580ff44}
#c2-root .sm1-space{flex:0 0 98px;min-width:0}
@media(max-width:900px){ #c2-root .sm1-open{font-size:10px;padding:6px 7px}#c2-root .sm1-space{flex-basis:88px}}
@media(max-width:390px){ #c2-root .sm1-open{top:65px;left:50%}#c2-root .sm1-space{display:none}#c2-root .c4-card-top{margin-bottom:34px}}
</style>
'''
_SM1_MAIN=_SM1_MAIN.replace(_SM1_TOP,_SM1_TOP_NEW,1).replace(_SM1_REACH,'   create("span","",top,"sm1-space");\n'+_SM1_REACH,1)
_SM1_MAIN=_SM1_MAIN.replace("{% block content %}","{% block content %}"+_SM1_STYLE,1)
_sm1_Jinja().parse(_SM1_MAIN);_sm1_Jinja().parse(_SM1_HTML)
TEMPLATES["control_room.html"]=_SM1_MAIN
TEMPLATES["server_manager_v1.html"]=_SM1_HTML
if hasattr(env.loader,"mapping"):env.loader.mapping.update(TEMPLATES)
for _sm1_route in ("/control-room/server-manager/{server}","/control-room/server-manager/{server}/rpc"):
    if any(r.path==_sm1_route for r in app.router.routes):raise RuntimeError("Duplicate Server Manager route")
app.add_api_route("/control-room/server-manager/{server}",_sm1_page,methods=["GET"])
app.add_api_route("/control-room/server-manager/{server}/rpc",_sm1_rpc,methods=["POST"])
