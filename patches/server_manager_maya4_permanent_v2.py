# HESAB_SERVER_MANAGER_MAYA4_PERMANENT_V2
# Change only Maya4 replacement UI. All Maya1/Maya3 routes and form behavior remain.
import re as _sm4_re
_sm4_html=TEMPLATES["server_manager_v1.html"]
_sm4_pattern=r'<section class="sm1-detail sm1-hidden" id="sm1-replace">.*?</section>'
_sm4_sections=_sm4_re.findall(_sm4_pattern,_sm4_html,flags=_sm4_re.S)
if len(_sm4_sections)!=1:raise RuntimeError("Unexpected Server Manager replacement form")
_sm4_new=r'''<section class="sm1-detail sm1-hidden" id="sm1-replace">
   <h3>Replace Foreign Permanently</h3>
   <p class="sm1-hint">سرور جدید باید Ubuntu 24.04 amd64 تازه باشد. رمز فقط برای نصب اولیه مصرف می‌شود. نصب نسخه پین‌شده، تست HTTPS، انتقال و جمع‌آوری تنظیمات قبلی در یک عملیات انجام می‌شوند.</p>
   <form id="sm1-replace-form" autocomplete="off">
    <label for="sm1-ip">New Foreign IPv4</label><input id="sm1-ip" required maxlength="15" placeholder="Public IPv4" inputmode="decimal">
    <label for="sm1-password">New Root Password</label><input id="sm1-password" required type="password" maxlength="512" autocomplete="new-password">
    <label for="sm1-fingerprint">Verified SSH ED25519 Host Fingerprint</label><input id="sm1-fingerprint" required maxlength="50" placeholder="SHA256:...">
    <p class="sm1-hint">اثر انگشت را از کنسول دیتاسنتر بگیر. پس از Rebuild تغییر می‌کند. مسیر جدید روی پورت موقت 18444 بررسی می‌شود؛ مسیر نهایی 18443 و SOCKS 21001 باقی می‌ماند. تست سرعت شرط موفقیت نیست.</p>
    <div class="sm1-actions"><button class="sm1-primary" type="submit">Replace Server</button></div>
   </form>
   <p class="sm1-hint">اگر سرور قدیمی از SSH قابل دسترس نباشد، پاک‌سازی فایل‌های روی آن ممکن نیست و حذف VPS باید از دیتاسنتر انجام شود. تنظیمات فعال و کلید اختصاصی محلی آن پس از تأیید مسیر جدید بازنشسته می‌شوند.</p>
  </section>'''
_sm4_html=_sm4_html.replace(_sm4_sections[0],'{% if sm1_node=="maya4" %}'+_sm4_new+'{% else %}'+_sm4_sections[0]+'{% endif %}',1)
_sm4_anchor='   const confirm=document.getElementById("sm1-confirm").value.trim();'
_sm4_js=r'''   if(node==="maya4"){
     const field=document.getElementById("sm1-password");
     const password=field.value;
     if(!/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)||!/^SHA256:[A-Za-z0-9+/]{43}$/.test(fingerprint)||!password){display("IP، رمز و اثرانگشت را بررسی کن.",true);return;}
     if(!window.confirm("تعویض دائمی Foreign به "+ip+"؛ پس از موفقیت تنظیمات قبلی بازنشسته می‌شوند. ادامه می‌دهی؟"))return;
     field.value="";
     start("replace-permanent",{target:ip,fingerprint,password,confirm:"REPLACE "+ip});return;
   }
'''
if _sm4_html.count(_sm4_anchor)!=1:raise RuntimeError("Unexpected replacement submit handler")
_sm4_html=_sm4_html.replace(_sm4_anchor,_sm4_js+_sm4_anchor,1)
_sm1_Jinja().parse(_sm4_html)
TEMPLATES["server_manager_v1.html"]=_sm4_html
if hasattr(env.loader,"mapping"):env.loader.mapping.update(TEMPLATES)
