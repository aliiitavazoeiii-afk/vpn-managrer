#!/usr/bin/env python3
"""Offline tests: dynamic Jalali welcome cutoff and expired Azar campaign."""
import ast
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import sys

ROOT=Path(__file__).resolve().parents[1]
v2=(ROOT/"customer_portal/v2.py").read_text(encoding="utf-8")
page=(ROOT/"customer_portal/dashboard_v2.html").read_text(encoding="utf-8")
aban=(ROOT/"patches/sms_aban_default.py").read_text(encoding="utf-8")
native=(ROOT/"patches/sms_native_v2.py").read_text(encoding="utf-8")
browser=(ROOT/"patches/sms_browser_bridge.py").read_text(encoding="utf-8")
waiting=(ROOT/"patches/waiting_expiry_sms_v2.py").read_text(encoding="utf-8")
sql=(ROOT/"scripts/block_expired_azar_campaign_v1.sql").read_text(encoding="utf-8")
installer=(ROOT/"scripts/install_dynamic_portal_azar_sms_guard_v1.sh").read_text(encoding="utf-8")
for p in ("customer_portal/v2.py","patches/sms_aban_default.py",
          "patches/sms_native_v2.py","patches/sms_browser_bridge.py",
          "patches/waiting_expiry_sms_v2.py"):
    ast.parse((ROOT/p).read_text(encoding="utf-8"), filename=p)
assert page.count("{{ notice_cutoff }}")==1
assert "تمامی اکانت‌ها تا تاریخ یکم آذر" not in page
assert "از این پس سررسید اکانت شما یکم هر ماه خواهد بود." in page
assert 'ctx.setdefault("notice_cutoff", _v2_notice_cutoff())' in v2
assert "Asia/Tehran" in v2 and "current.day > 1" in v2
assert 'if month == 12 else (year, month+1)' in v2
assert "return (\"یکم \"" in v2
assert 'def _ab_is_expired_azar_notice(value):' in aban
assert '_ab_is_expired_azar_notice(_ABAN_SMS_PATTERN)' in aban
assert "اطلاعیه تمدید مربوط به آذر منقضی شده" in aban
assert 'return None,"EXPIRED_AZAR_NOTICE_DISABLED"' in native
assert 'source=="manual" and _ab_is_expired_azar_notice(message)' in native
assert browser.count("EXPIRED_AZAR_NOTICE_DISABLED")>=2
assert 'def _ews_queue_impl(' in waiting
assert 'if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN):' in waiting
assert "CREATE OR REPLACE FUNCTION public.hesab_expired_azar_message_guard_v1" in sql
assert sql.count("CREATE TRIGGER hesab_expired_azar_guard_v1")==3
assert "BEGIN;" in sql and "COMMIT;" in sql
assert "UPDATE public.native_sms_v2_jobs" in sql
assert "UPDATE public.sms_jobs" in sql
assert "UPDATE public.sms_browser_intents" in sql
assert "DELETE FROM" not in sql and "TRUNCATE" not in sql
assert "UPDATE subscriptions" not in sql and "UPDATE payments" not in sql
assert "VERIFIED_FULL_POSTGRES_BACKUP=YES" in installer
assert "DRY_RUN=PASS_NO_CHANGE" in installer
assert "CUSTOMIZED_LIVE_SOURCE" in installer
assert "SOURCE_BACKUP" in installer and "ROLLBACK" in installer
assert "docker compose down" not in installer
assert "CURRENT_APP_AND_PORTAL_HEALTH=PASS" in installer
print("STATIC_PORTAL_JALALI_AND_EXPIRED_AZAR_NOTICE_GUARD=PASS")

try:
    import jdatetime
except ImportError:
    print("SKIP_DYNAMIC_DATE_EXAMPLES=jdatetime_not_installed")
else:
    module=ast.parse(v2)
    relevant=[node for node in module.body if (
      isinstance(node,(ast.Assign,ast.FunctionDef))
      and ((isinstance(node,ast.FunctionDef) and node.name=="_v2_notice_cutoff")
      or (isinstance(node,ast.Assign) and any(
        isinstance(t,ast.Name) and t.id in ("_V2_FA_MONTHS","_V2_FA_DIGITS")
        for t in node.targets))))]
    ns={"_v2_datetime":datetime,"_v2_ZoneInfo":ZoneInfo,"_v2_jdatetime":jdatetime}
    exec(compile(ast.Module(body=relevant,type_ignores=[]),"<safe_test_functions>","exec"),ns)
    f=ns["_v2_notice_cutoff"]
    for raw,expected in (
        ((1405,9,1),"یکم آذر ۱۴۰۵"),
        ((1405,9,2),"یکم دی ۱۴۰۵"),
        ((1405,9,13),"یکم دی ۱۴۰۵"),
        ((1405,10,1),"یکم دی ۱۴۰۵"),
        ((1405,10,2),"یکم بهمن ۱۴۰۵"),
        ((1405,12,29),"یکم فروردین ۱۴۰۶"),
        ((1406,1,1),"یکم فروردین ۱۴۰۶"),
        ((1406,1,2),"یکم اردیبهشت ۱۴۰۶"),
    ):
        value=jdatetime.date(*raw).togregorian()
        actual=f(value)
        assert actual==expected,(raw,expected,actual)
    print("JALALI_FIRST_DAY_AND_YEAR_ROLLOVER_TESTS=PASS")
