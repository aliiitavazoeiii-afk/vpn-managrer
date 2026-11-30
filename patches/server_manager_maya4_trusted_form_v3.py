# HESAB_SERVER_MANAGER_MAYA4_TRUSTED_FORM_V3
# UI-only: auto-fill the previously verified host fingerprint for approved
# hosts. Do not change the existing RPC, bridge, SSH validation or other nodes.
_sm4_trusted_html=TEMPLATES["server_manager_v1.html"]
def _sm4_trusted_replace(old,new):
    global _sm4_trusted_html
    if _sm4_trusted_html.count(old)!=1:
        raise RuntimeError("Unexpected Maya4 permanent form")
    _sm4_trusted_html=_sm4_trusted_html.replace(old,new,1)
_sm4_trusted_replace('    <label for="sm1-fingerprint">Verified SSH ED25519 Host Fingerprint</label><input id="sm1-fingerprint" required maxlength="50" placeholder="SHA256:...">\n','')
_sm4_trusted_replace('اثر انگشت را از کنسول دیتاسنتر بگیر. پس از Rebuild تغییر می‌کند. مسیر جدید روی پورت موقت 18444 بررسی می‌شود؛ مسیر نهایی 18443 و SOCKS 21001 باقی می‌ماند. تست سرعت شرط موفقیت نیست.',
    'کلید SSH میزبان تأییدشده به‌صورت خودکار از فهرست معتبر خوانده می‌شود. در صورت تغییر کلید پس از Rebuild یا استفاده از IP جدید، ابتدا باید هویت میزبان در فهرست معتبر به‌روزرسانی شود.')
_sm4_trusted_replace('const fingerprint=document.getElementById("sm1-fingerprint").value.trim();',
    'let fingerprint=(document.getElementById("sm1-fingerprint")?.value||"").trim();')
_sm4_trusted_replace('     const password=field.value;',
    '''     const password=field.value;
     const approved=Object.freeze({"152.237.230.77":"SHA256:oXb308FSCpxlqM1iTRDz/8ugDGerCkg68WAzqVkx5xI"});
     fingerprint=Object.prototype.hasOwnProperty.call(approved,ip)?approved[ip]:"";
     if(!fingerprint){display("این IP هنوز در فهرست میزبان‌های تأییدشده نیست.",true);return;}''')
_sm4_trusted_replace('display("IP، رمز و اثرانگشت را بررسی کن.",true);','display("IP و رمز را بررسی کن.",true);')
_sm1_Jinja().parse(_sm4_trusted_html)
TEMPLATES["server_manager_v1.html"]=_sm4_trusted_html
if hasattr(env.loader,"mapping"):env.loader.mapping.update(TEMPLATES)
