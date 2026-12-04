#!/usr/bin/env python3
"""Fail-closed semantic overlay for customized Hesab SMS Python patches.

Only add narrow stale-Azar checks; never overwrite/change existing handler
bodies, canonical SMS, billing, archived accounts, payment or SMS history.
This is used only if Git's pinned three-way merge conflicts.
"""
import ast

_MARK="EXPIRED_AZAR_NOTICE_DISABLED"
_ABAN_FUNC = '''
def _ab_is_expired_azar_notice(value):
    """Retired 1/2 Azar 1405 renewal campaign; never enqueue it again."""
    body=str(value or "")
    return ("usersmanager.ir" in body and
            any(term in body for term in
                ("۲ آذر", "۱ آذر", "یکم آذر", "2 آذر", "1 آذر")))
'''
_ABAN_PREVIEW = '''
if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN):
    _aban_display_text = "اطلاعیه تمدید مربوط به آذر منقضی شده و ارسال آن غیرفعال است."
'''
_ABAN_SEND = '''
    if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN):
        return _SmsRedirectResponse("/debts?sms_error=expired_azar_campaign",303)
'''
_NATIVE_QUEUE = '''
    # Retired Azar renewal notices must never enter a new phone draft queue.
    if ((source=="debt" and _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN))
            or (source=="manual" and _ab_is_expired_azar_notice(message))):
        return None,"EXPIRED_AZAR_NOTICE_DISABLED"
'''
_BROWSER_CREATE = '''
    if ((source=="debt" and _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN))
            or (source=="manual" and _ab_is_expired_azar_notice(requested_body))):
        return _bs_fail("EXPIRED_AZAR_NOTICE_DISABLED",409)
'''
_BROWSER_FINISH = '''
    if _ab_is_expired_azar_notice(row["body"]):
        db.rollback()
        return _bs_fail("EXPIRED_AZAR_NOTICE_DISABLED",409)
'''
_WAITING_PREVIEW = '''
    return ("اطلاعیه تمدید قدیمی آذر منقضی شده و ارسال آن غیرفعال است."
            if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN)
            else _ABAN_SMS_PATTERN)
'''
_WAITING_QUEUE = '''
    if _ab_is_expired_azar_notice(_ABAN_SMS_PATTERN):
        return _ews_JSON({"ok":False,"code":"EXPIRED_AZAR_NOTICE_DISABLED"},status_code=409)
'''

def require(ok, label):
    if not ok:
        raise RuntimeError("SMS_SEMANTIC_ANCHOR_UNSAFE: "+label)

def parse(code):
    return ast.parse(code)

def function(code,name):
    nodes=[x for x in parse(code).body
           if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))
           and x.name==name]
    require(len(nodes)==1,"function "+name)
    return nodes[0]

def assignment(code,name):
    out=[]
    for node in parse(code).body:
        if isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            if any(isinstance(t,ast.Name) and t.id==name for t in targets):
                out.append(node)
    require(len(out)==1,"assignment "+name)
    return out[0]

def insert_before(code,needle,payload):
    require(code.count(needle)==1,"before anchor "+needle[:60])
    return code.replace(needle,payload.rstrip()+"\n\n"+needle,1)

def insert_after_line(code,lineno,payload):
    lines=code.splitlines(keepends=True)
    require(1<=lineno<=len(lines),"line number")
    new="".join(lines[:lineno])+payload.strip("\n")+"\n\n"+"".join(lines[lineno:])
    parse(new)
    return new

def inject_at_function_entry(code,name,payload,guard_marker):
    node=function(code,name)
    body=node.body
    require(bool(body),"empty "+name)
    if guard_marker in ast.get_source_segment(code,node):
        return code
    # After docstring, before any mutation/call. No existing code overwritten.
    first=body[0]
    is_doc=(isinstance(first,ast.Expr) and
            isinstance(first.value,ast.Constant) and
            isinstance(first.value.value,str))
    insertion_line=first.end_lineno if is_doc else first.lineno-1
    return insert_after_line(code,insertion_line,payload)

def patch_aban(code):
    node=assignment(code,"_ABAN_SMS_PATTERN")
    require(isinstance(node,ast.Assign),"literal SMS assignment shape")
    try:
        msg=ast.literal_eval(node.value)
    except (ValueError,TypeError):
        raise RuntimeError("SMS_SEMANTIC_ANCHOR_UNSAFE: dynamic original message")
    require(isinstance(msg,str),"canonical SMS string expected")
    require("usersmanager.ir" in msg,"unknown SMS template; manual review")
    # Keep the existing canonical text 100% as supplied by operator.
    if "def _ab_is_expired_azar_notice(" not in code:
        code=insert_after_line(code,node.end_lineno,_ABAN_FUNC)
    else:
        f=function(code,"_ab_is_expired_azar_notice")
        snippet=ast.get_source_segment(code,f)
        require("usersmanager.ir" in snippet and "۲ آذر" in snippet,
                "unexpected previous expired Azar guard")
    disp=assignment(code,"_aban_display_text")
    require(disp.lineno < code[:code.index("_aban_tpl, _aban_count = _aban_textarea.subn(")].count("\n")+1,
            "display assignment after textarea substitution")
    if "_aban_display_text = \"اطلاعیه تمدید مربوط به آذر منقضی" not in code:
        code=insert_before(code,
             "_aban_tpl, _aban_count = _aban_textarea.subn(",
             _ABAN_PREVIEW)
    node=function(code,"_aban_debt_send")
    require("_ABAN_SMS_PATTERN" in ast.get_source_segment(code,node),
            "different debt send function")
    if "expired_azar_campaign" not in ast.get_source_segment(code,node):
        code=inject_at_function_entry(code,"_aban_debt_send",
                                      _ABAN_SEND,"expired_azar_campaign")
    return code

def patch_native(code):
    node=function(code,"_ns_enqueue")
    snippet=ast.get_source_segment(code,node)
    require("_ns_setup(db)" in snippet and "_ABAN_SMS_PATTERN" in snippet,
            "unexpected native SMS queue implementation")
    if _MARK not in snippet:
        code=inject_at_function_entry(code,"_ns_enqueue",
                                      _NATIVE_QUEUE,_MARK)
    # May have embedded waiting expiry patch appended to this file.
    if "# HESAB_WAITING_EXPIRY_SMS_V2" in code:
        code=patch_waiting(code)
    return code

def patch_browser(code):
    for name in ("_bs_begin","_bs_finish"):
        node=function(code,name)
        require("_bs_fail(" in ast.get_source_segment(code,node),
                "unexpected browser handler "+name)
    begin=ast.get_source_segment(code,function(code,"_bs_begin"))
    if _MARK not in begin:
        require("    _bs_init(db)\n    _bs_lock(db, phone)" in begin,
                "browser creation sequence changed")
        code=insert_before(code,
                "    _bs_init(db)\n    _bs_lock(db, phone)",
                _BROWSER_CREATE)
    finish=ast.get_source_segment(code,function(code,"_bs_finish"))
    if _MARK not in finish:
        require('if row["status"] == "browser_submitted":' in finish,
                "browser finish state sequence changed")
        code=insert_before(code,
                '    if row["status"] == "browser_submitted":',
                _BROWSER_FINISH)
    return code

def patch_waiting(code):
    function(code,"_ews_message")
    function(code,"_ews_queue_impl")
    msg=ast.get_source_segment(code,function(code,"_ews_message"))
    if "_ab_is_expired_azar_notice" not in msg:
        require(msg.count("    return _ABAN_SMS_PATTERN")==1,
                "waiting reminder body customized")
        code=code.replace("    return _ABAN_SMS_PATTERN\n",
                          _WAITING_PREVIEW.strip("\n")+"\n",1)
    queue=ast.get_source_segment(code,function(code,"_ews_queue_impl"))
    if _MARK not in queue:
        code=inject_at_function_entry(code,"_ews_queue_impl",
                                      _WAITING_QUEUE,_MARK)
    return code

def overlay_sms(path,raw):
    code=raw.decode("utf8")
    initial=code
    require(code.endswith("\n"),"original file has no final newline")
    if path=="patches/sms_aban_default.py":
        code=patch_aban(code)
    elif path=="patches/sms_native_v2.py":
        code=patch_native(code)
    elif path=="patches/sms_browser_bridge.py":
        code=patch_browser(code)
    elif path=="patches/waiting_expiry_sms_v2.py":
        code=patch_waiting(code)
    else:
        raise RuntimeError("SMS_SEMANTIC_ANCHOR_UNSAFE: unknown target "+path)
    parse(code)
    print("SMS_SEMANTIC_OVERLAY_APPLIED",path,"original_bytes",len(initial.encode()),
          "new_bytes",len(code.encode()))
    return code.encode("utf8")
