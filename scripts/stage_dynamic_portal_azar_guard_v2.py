#!/usr/bin/env python3
"""Stage merge of expired-Azar guard into locally customized Hesab files.

Uses *exact pinned* base (before fix), desired GitHub source (after fix), and
current live files. Never overwrites live on its own. Rejects any merge
conflict, missing edited anchors, or syntax failure, before DB or service
changes. Includes the real deployment's appended Waiting SMS V2 overlay.
"""
import argparse
import ast
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from sms_azar_semantic_overlay_v3 import overlay_sms

BASE_SHA="a61ddc9dd8cbf2363bedf2bbd73c3b10c63a29b3"
BASE_BLOBS={
 "customer_portal/v2.py":"5bd4c76bc970937c7b157c7689858cb12c49f572",
 "customer_portal/dashboard_v2.html":"4fbd47de0a58f8dea4f837ee77bc4514d2f12c5a",
 "patches/sms_aban_default.py":"a618c505e3d61c5b2dda93d71a9cefd8de326370",
 "patches/sms_native_v2.py":"bac86f29f771477b4da52033509623f9b9505829",
 "patches/sms_browser_bridge.py":"73859eeca59a3014af46fa1c14acf64c8c61fdaf",
 "patches/waiting_expiry_sms_v2.py":"d9c17aa248f3519264f4a5f224e4d06b6d0f60c5",
}
TARGET_BLOBS={
 "customer_portal/v2.py":"44903d5bc087b2abfb73423fbbe0a0a0c6ee65f6",
 "customer_portal/dashboard_v2.html":"841456e031027635c59e9e8e4902ed39cecfdc0c",
 "patches/sms_aban_default.py":"ba3b5e475a11a999178034370ce5c65b7cdb77ef",
 "patches/sms_native_v2.py":"df42a2a4f343a1e16a0b2e38d7bc4f74f199a0d9",
 "patches/sms_browser_bridge.py":"dddf24e48aaaa6040a227a584ba43ad605c8ea35",
 "patches/waiting_expiry_sms_v2.py":"fc97605fe7bfd28ab2aaabb325825190473a7a96",
}
REQUIRED=tuple(x for x in BASE_BLOBS if not x.endswith("waiting_expiry_sms_v2.py"))

def git_blob(data):
    return hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()

def demand(ok,msg):
    if not ok:
        raise RuntimeError(msg)

def git_file(checkout,commit,path):
    p=subprocess.run(["git","-C",str(checkout),"show",commit+":"+path],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    demand(p.returncode==0,"PINNED_GITHUB_BASE_NOT_AVAILABLE "+path)
    demand(git_blob(p.stdout)==BASE_BLOBS[path],"BASE_GIT_BLOB_MISMATCH "+path)
    return p.stdout

def three_way(live,base,desired,path):
    with tempfile.TemporaryDirectory(prefix="hesab-3way-") as tmp:
        basepath=Path(tmp)/"base"
        basepath.write_bytes(base)
        result=subprocess.run(
            ["git","merge-file","-p",str(live),str(basepath),str(desired)],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        demand(result.returncode==0,
            "THREE_WAY_CONFLICT "+path+" - no production changes; "
            "review customized hunks before applying")
        demand(b"<<<<<<<" not in result.stdout and b">>>>>>>" not in result.stdout,
            "UNRESOLVED_MERGE_CONFLICT "+path)
        return result.stdout

def patch_embedded_waiting(source):
    text=source.decode("utf-8")
    mark="# HESAB_WAITING_EXPIRY_SMS_V2"
    if mark not in text:
        return source
    head,tail=text.split(mark,1)
    if "EXPIRED_AZAR_NOTICE_DISABLED" in tail:
        return source
    anchor="    return _ABAN_SMS_PATTERN\n"
    start="def _ews_queue_impl(request,phone,db):\n    # The admin login middleware already protects the dashboard."
    demand(tail.count(anchor)==1 and tail.count(start)==1,
           "EMBEDDED_WAITING_CODE_UNEXPECTED; no auto modification")
    tail=tail.replace(anchor,
        '    return ("اطلاعیه تمدید قدیمی آذر منقضی شده و ارسال آن غیرفعال است."'
        '\n            if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN)'
        '\n            else _ABAN_SMS_PATTERN)\n',1)
    tail=tail.replace(start,
        'def _ews_queue_impl(request,phone,db):\n'
        '    if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN):\n'
        '        return _ews_JSON({"ok":False,"code":"EXPIRED_AZAR_NOTICE_DISABLED"},status_code=409)\n'
        '    # The admin login middleware already protects the dashboard.',1)
    print("EMBEDDED_WAITING_V2=SAFE_GUARD_MERGED")
    return (head+mark+tail).encode("utf-8")

def check_outputs(stage,paths):
    read=lambda p:(stage/p).read_text(encoding="utf-8")
    portal=read("customer_portal/v2.py")
    template=read("customer_portal/dashboard_v2.html")
    aban=read("patches/sms_aban_default.py")
    native=read("patches/sms_native_v2.py")
    browser=read("patches/sms_browser_bridge.py")
    demand('def _v2_notice_cutoff(' in portal and
           'ctx.setdefault("notice_cutoff", _v2_notice_cutoff())' in portal,
           "PORTAL_RENDER_GUARD_MISSING")
    demand("{{ notice_cutoff }}" in template and
           "تمامی اکانت‌ها تا تاریخ یکم آذر" not in template,
           "STATIC_AZAR_PORTAL_TEXT_REMAINED")
    demand("def _ab_is_expired_azar_notice" in aban and
           "expired_azar_campaign" in aban,
           "OLD_SMS_CANONICAL_GUARD_MISSING")
    demand('return None,"EXPIRED_AZAR_NOTICE_DISABLED"' in native,
           "NATIVE_SMS_QUEUE_GUARD_MISSING")
    demand(browser.count("EXPIRED_AZAR_NOTICE_DISABLED")>=2,
           "BROWSER_SMS_CREATE_OR_FINISH_GUARD_MISSING")
    if "# HESAB_WAITING_EXPIRY_SMS_V2" in native:
        demand(native.count("EXPIRED_AZAR_NOTICE_DISABLED")>=2,
               "EMBEDDED_WAITING_GUARD_MISSING")
    for p in paths:
        if p.endswith(".py"):
            ast.parse(read(p),filename=p)
    print("STAGED_ALL_SYNTAX_AND_SAFETY=PASS")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--live",type=Path,required=True)
    parser.add_argument("--stage",type=Path,required=True)
    args=parser.parse_args()
    source=args.source.resolve()
    live=args.live.resolve()
    stage=args.stage.resolve()
    demand(source!=live and stage!=live and stage!=source,
           "STAGING_MUST_BE_SEPARATE_FROM_LIVE")
    demand(stage.is_dir() and not stage.is_symlink(),
           "STAGING_DESTINATION_MUST_EXIST")
    paths=list(REQUIRED)
    optional="patches/waiting_expiry_sms_v2.py"
    if (live/optional).exists():
        paths.append(optional)
    # Fetch pinned base separately in installer BEFORE running this script.
    subprocess.run(["git","-C",str(source),"cat-file","-e",
                    BASE_SHA+"^{commit}"],check=True,
                   stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    for path in paths:
        in_live=live/path
        in_src=source/path
        demand(in_live.is_file() and not in_live.is_symlink() and in_src.is_file(),
               "MISSING_OR_SYMLINK_LIVE_SOURCE "+path)
        baseline=git_file(source,BASE_SHA,path)
        desired=in_src.read_bytes()
        demand(git_blob(desired)==TARGET_BLOBS[path],
               "UNPINNED_TARGET_SOURCE "+path)
        current=in_live.read_bytes()
        if current==desired:
            out=current
            typ="ALREADY_PATCHED"
        elif current==baseline:
            out=desired
            typ="EXACT_BASE"
        else:
            try:
                out=three_way(in_live,baseline,in_src,path)
                typ="THREE_WAY_PRESERVED_CUSTOMIZATIONS"
            except RuntimeError as err:
                if (not str(err).startswith("THREE_WAY_CONFLICT ") or
                    not path.startswith("patches/")):
                    raise
                # A customized operator SMS message might conflict with
                # Git's old canonical copy. Never replace that message:
                # only inject a small guard into its existing AST functions.
                out=overlay_sms(path,current)
                typ="AST_ANCHORED_SMS_GUARD_PRESERVED_LIVE_TEXT"
        if path=="patches/sms_native_v2.py":
            out=patch_embedded_waiting(out)
        destination=stage/path
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes(out)
        print("MERGED_FILE",path,typ,"bytes",len(out))
    check_outputs(stage,paths)
    for p in paths:
        print("INSTALL_PATH",p)

if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError,
            SyntaxError,UnicodeDecodeError) as exc:
        print("SAFE_MERGE_STOP",str(exc)[:420],file=sys.stderr)
        sys.exit(3)
