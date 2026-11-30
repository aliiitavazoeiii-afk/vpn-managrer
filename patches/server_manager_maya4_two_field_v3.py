# HESAB_SERVER_MANAGER_MAYA4_TWO_FIELD_V3
# Keep existing Maya1/Maya3 manual fingerprint workflow unchanged.
_sm4_v3_html=TEMPLATES["server_manager_v1.html"]
def _sm4_v3_replace(old,new):
    global _sm4_v3_html
    if _sm4_v3_html.count(old)!=1:raise RuntimeError("Unexpected Maya4 V2 template")
    _sm4_v3_html=_sm4_v3_html.replace(old,new,1)
_sm4_v3_replace('    <label for="sm1-fingerprint">Verified SSH ED25519 Host Fingerprint</label><input id="sm1-fingerprint" required maxlength="50" placeholder="SHA256:...">\n','')
_sm4_v3_replace('اثر انگشت را از کنسول دیتاسنتر بگیر. پس از Rebuild تغییر می‌کند. مسیر جدید روی پورت موقت 18444 بررسی می‌شود؛ مسیر نهایی 18443 و SOCKS 21001 باقی می‌ماند. تست سرعت شرط موفقیت نیست.',
                 'کلید SSH سرور جدید به‌صورت خودکار دریافت و برای اتصال ثبت می‌شود. در اولین اتصال، هویت مستقل سرور تأیید نشده است؛ فقط IP سرور خودت را وارد کن. تست سرعت شرط موفقیت نیست.')
_sm4_v3_replace('const fingerprint=document.getElementById("sm1-fingerprint").value.trim();',
                 'const fingerprint=(document.getElementById("sm1-fingerprint")?.value||"").trim();')
_sm4_v3_replace(r'''if(!/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)||!/^SHA256:[A-Za-z0-9+/]{43}$/.test(fingerprint)||!password){display("IP، رمز و اثرانگشت را بررسی کن.",true);return;}''',
                 r'''if(!/^\d{1,3}(\.\d{1,3}){3}$/.test(ip)||!password){display("IP و رمز را بررسی کن.",true);return;}''')
_sm4_v3_replace('start("replace-permanent",{target:ip,fingerprint,password,confirm:"REPLACE "+ip});return;',
                 'start("replace-permanent",{target:ip,password,confirm:"REPLACE "+ip});return;')
_sm1_Jinja().parse(_sm4_v3_html)
TEMPLATES["server_manager_v1.html"]=_sm4_v3_html
if hasattr(env.loader,"mapping"):env.loader.mapping.update(TEMPLATES)
