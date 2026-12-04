#!/usr/bin/env python3
"""Offline regression for strict semantic-only SMS guard fallback.

Do not depend on production data or SMS gateway. Check that operator's
customized text stays byte-for-byte unchanged and every dispatch path blocks
expired 1/2 Azar renewal before database changes.
"""
from pathlib import Path
import ast
import importlib.util
import sys
ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/"scripts/sms_azar_semantic_overlay_v3.py"
STAGER=ROOT/"scripts/stage_dynamic_portal_azar_guard_v2.py"
spec=importlib.util.spec_from_file_location("sms_overlay_v3",MODULE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

old_text="متن تست شخصی من برای مهلت ۲ آذر usersmanager.ir"
aban=(
 "# SMS_DEBT_DEFAULT_ABAN_V1\n"
 "_ABAN_SMS_PATTERN = (\n"
 "    'متن تست شخصی من برای مهلت ۲ آذر usersmanager.ir'\n"
 ")\n"
 "CUSTOM_TAILORED_RULE='preserve this rule'\n"
 "_aban_display_text = _ABAN_SMS_PATTERN.replace('{expiry}','date')\n"
 "_aban_tpl, _aban_count = _aban_textarea.subn(lambda m:m.group(0),_aban_tpl)\n"
 "def _aban_debt_send(phone=None):\n"
 "    '''operator route'''\n"
 "    return _ABAN_SMS_PATTERN\n"
)
out=m.overlay_sms("patches/sms_aban_default.py",aban.encode()).decode()
assert old_text in out and "CUSTOM_TAILORED_RULE='preserve this rule'" in out
assert "if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN):" in out
assert "sms_error=expired_azar_campaign" in out
assert out.count("def _ab_is_expired_azar_notice(")==1
assert out.count("اطلاعیه تمدید مربوط به آذر منقضی شده")==1
assert m.overlay_sms("patches/sms_aban_default.py",out.encode()).decode()==out
ast.parse(out)

native=(
 "def _ns_enqueue(db, phone, source, message=''):\n"
 "    _ns_setup(db)\n"
 "    original = _ABAN_SMS_PATTERN\n"
 "    BILLING_RULE='preserved'\n"
 "    return original\n"
)
out=m.overlay_sms("patches/sms_native_v2.py",native.encode()).decode()
assert "BILLING_RULE='preserved'" in out
assert "EXPIRED_AZAR_NOTICE_DISABLED" in out
assert out.index("EXPIRED_AZAR_NOTICE_DISABLED") < out.index("_ns_setup(db)")
assert m.overlay_sms("patches/sms_native_v2.py",out.encode()).decode()==out

browser=(
 "async def _bs_begin(request,db):\n"
 "    if bad: return _bs_fail('BAD',400)\n"
 "    _bs_init(db)\n"
 "    _bs_lock(db, phone)\n"
 "    source='debt'\n"
 "    return True\n"
 "async def _bs_finish(request,db):\n"
 "    if bad: return _bs_fail('BAD',400)\n"
 "    if row['status']=='notready': return _bs_fail('BAD',400)\n"
 '    if row["status"] == "browser_submitted":\n'
 "        return True\n"
 "    return True\n"
)
out=m.overlay_sms("patches/sms_browser_bridge.py",browser.encode()).decode()
assert out.count("EXPIRED_AZAR_NOTICE_DISABLED")==2
assert out.count("_bs_lock(db, phone)")==1
assert m.overlay_sms("patches/sms_browser_bridge.py",out.encode()).decode()==out

waiting=(
 "# HESAB_WAITING_EXPIRY_SMS_V2\n"
 "def _ews_message(expiry):\n"
 "    return _ABAN_SMS_PATTERN\n"
 "def _ews_queue_impl(request,phone,db):\n"
 "    return _ns_enqueue(db,phone,'manual',_ews_message(None))\n"
)
out=m.overlay_sms("patches/waiting_expiry_sms_v2.py",waiting.encode()).decode()
assert out.count("EXPIRED_AZAR_NOTICE_DISABLED")==1
assert "if _ab_is_expired_azar_notice" in out
assert m.overlay_sms("patches/waiting_expiry_sms_v2.py",out.encode()).decode()==out

# A modified body that no longer has the reviewed landmarks must fail,
# never attempt to add unrelated lines or overwrite the operator's code.
unexpected="def _aban_debt_send():\n    return 'unknown'\n"
try:
    m.overlay_sms("patches/sms_aban_default.py",unexpected.encode())
except RuntimeError as err:
    assert "SMS_SEMANTIC_ANCHOR_UNSAFE" in str(err)
else:
    raise AssertionError("an unrecognized SMS module was not refused")

stager=STAGER.read_text(encoding="utf-8")
assert "from sms_azar_semantic_overlay_v3 import overlay_sms" in stager
assert 'not path.startswith("patches/")' in stager
assert "AST_ANCHORED_SMS_GUARD_PRESERVED_LIVE_TEXT" in stager
print("CUSTOMIZED_SMS_SEMANTIC_FALLBACK_TEST=PASS")
