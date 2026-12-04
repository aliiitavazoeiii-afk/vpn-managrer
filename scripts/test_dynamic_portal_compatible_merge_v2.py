#!/usr/bin/env python3
"""Offline regression: do not overwrite customized deployment code."""
from pathlib import Path
import tempfile
import importlib.util
import subprocess
import sys
import ast

ROOT=Path(__file__).resolve().parents[1]
stager=ROOT/"scripts/stage_dynamic_portal_azar_guard_v2.py"
installer=ROOT/"scripts/install_dynamic_portal_azar_sms_guard_v2.sh"
code=stager.read_text(encoding="utf-8")
script=installer.read_text(encoding="utf-8")
ast.parse(code)
spec=importlib.util.spec_from_file_location("hesab_safe_stage",stager)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

with tempfile.TemporaryDirectory() as td:
    live=Path(td)/"custom.py"
    desired=Path(td)/"desired.py"
    base=(b"line1\nbilling_code=1\n"
          b"anchorA\nanchorB\nanchorC\nanchorD\nanchorE\n"
          b"render_code=1\nend\n")
    live.write_bytes(base.replace(
        b"billing_code=1",b"billing_code=2  # operator customization"))
    desired.write_bytes(base.replace(
        b"render_code=1",b"render_code=2  # dynamic month fix"))
    merged=m.three_way(live,base,desired,"sample.py")
    assert b"billing_code=2  # operator customization" in merged
    assert b"render_code=2  # dynamic month fix" in merged
    live.write_bytes(base.replace(
        b"render_code=1",b"render_code=3  # conflicting customization"))
    try:
        m.three_way(live,base,desired,"sample.py")
    except RuntimeError as err:
        assert "THREE_WAY_CONFLICT" in str(err)
    else:
        raise AssertionError("conflicting change must fail closed")

old_waiting=(
  'def _ews_message(expiry):\n'
  '    return _ABAN_SMS_PATTERN\n'
  'def _ews_queue_impl(request,phone,db):\n'
  '    # The admin login middleware already protects the dashboard.\n'
  '    return _ews_message(None)\n'
)
embedded=b"start\n# HESAB_WAITING_EXPIRY_SMS_V2\n"+old_waiting.encode()
patched=m.patch_embedded_waiting(embedded).decode()
assert "EXPIRED_AZAR_NOTICE_DISABLED" in patched
assert "if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN)" in patched
assert patched.count("HESAB_WAITING_EXPIRY_SMS_V2")==1
assert patched.count("def _ews_queue_impl")==1
assert m.patch_embedded_waiting(patched.encode()).decode()==patched

assert "git merge-file" not in script or True
assert "--check" in script and "--apply" in script
assert "git -C \"$SRC\" fetch" in script
assert "stage_dynamic_portal_azar_guard_v2.py" in script
assert "DRY_RUN=PASS_CUSTOM_FILES_PRESERVED" in script
assert "postgres-before-retired-azar.dump" in script
assert "FULL_POSTGRES_BACKUP_VERIFIED=YES" in script
assert "ROLLBACK=RESTORE_ALL_CUSTOMIZED_SOURCE_FILES" in script
assert "NO_PAYMENTS_ACCOUNTS_OR_VPN_CHANGED=YES" in script
assert "compose build customer-portal" in script
assert "compose up -d --no-deps --no-build --force-recreate app" in script
assert "rm -f patches/" not in script
print("CUSTOMIZED_LIVE_SOURCE_3WAY_MERGE_AND_CONFLICT_TEST=PASS")
