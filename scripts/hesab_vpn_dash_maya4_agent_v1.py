#!/usr/bin/env python3
"""Hesab VPN Dash V1: root-only forced-command RPC, fixed actions, durable jobs."""
import base64
import contextlib
import fcntl
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time

BASE=Path("/var/lib/hesab-vpn-dash-v1")
AGENT=Path("/usr/local/sbin/hesab-vpn-dash-agent")
OP=Path("/opt/solo-backhaul/operator-v2/maya4_solo_operator_v1.py")
OP_BLOB="3a7c29669099b460bbbbc2cb7741732ae25e3b06"
KEY=Path("/root/.ssh/hesab_vpn_candidate")
CONFIRM={"optimizer":"OPTIMIZE"}
READ={"status","health","audit","logs","standby-check","candidate-key"}
PREFIXES=("IRAN_NODE ","XRAY_ACTIVE_SOCKS_PORT ","LOAD_BALANCER ",
 "HEALTH_CONTROLLER ","MODE ","ACTIVE_BACKHAUL ","FOREIGN_CONFIGURED_IP ",
 "TRANSPORT_SERVICE ","UPTIME ","DISK_FREE_GB ","MEM_AVAILABLE_KB ","SERVICE ",
 "PSI ","SOLO_PRIMARY ","SOLO_STANDBY ","SOLO_ACTIVE ","REPLACEMENT_SLOT ","STANDBY_SERVICE ","MAYA4_TRANSPORT_FINGERPRINT_UNCHANGED",
 "SOCKS ","VERIFIED_SOCKS_PATHS ","DIRECTORY ","DPKG_AUDIT ",
 "TUNNEL_NAMED_UNIT_FILES ","CLEANUP_CONCLUSION","KEEP_ALL=",
 "OPTIMIZER_PREFLIGHT","OPTIMIZER_SUCCESS","FREE_DISK_CHANGE_MB ",
 "NETWORK_SYSCTL_FIREWALL_XUI_TUNNEL_RESTARTS","SOLO_TRANSPORT_FINGERPRINT_UNCHANGED",
 "EGRESS_VERIFIED ","SOLO_DIRECT_SWITCH_COMPLETE ","FRESH_STANDBY_STAGED ",
 "NO_USER_ROUTE_CHANGED=","STANDBY_DISABLED","ALREADY_ON ",
 "ROLLBACK_CONFIG_RESTORED","SWITCH_FAILED","ROLLBACK_REQUIRES_MANUAL_REVIEW",
 "LOCAL_CANDIDATE_ROLLBACK_COMPLETE","LOCAL_ROLLBACK_REQUIRES_MANUAL_REVIEW",
 "primary ","standby ","WARNINGS ","CANDIDATE_PUBLIC_KEY ",
 "CANDIDATE_SSH_VERIFIED","DASH_JOB_ERROR ","DASH_JOB_OK")

def need(ok,msg):
    if not ok: raise ValueError(msg)

def cmd(*args,timeout=45):
    return subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout,check=True).stdout.strip()

def jobid(value):
    need(isinstance(value,str) and re.fullmatch(r"[a-f0-9]{32}",value),"Invalid job")
    return value

def valid(req):
    need(isinstance(req,dict),"Invalid request")
    op=req.get("op")
    if op=="ping":
        need(set(req)=={"op"},"Invalid ping");return req
    if op=="get":
        need(set(req)=={"op","job"},"Invalid get");jobid(req["job"]);return req
    need(op=="start","Invalid operation")
    action=req.get("action")
    need(isinstance(action,str),"Invalid action")
    if action in READ:
        need(set(req)=={"op","action"},"Unexpected read fields")
    elif action in CONFIRM:
        need(set(req)=={"op","action","confirm"} and req["confirm"]==CONFIRM[action],"Confirmation mismatch")
    else: raise ValueError("Action not allowed")
    return req

def save(path,doc):
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(doc,f,ensure_ascii=True);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def load(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size<100000,"Job unavailable")
    return json.loads(path.read_text())

def unit(jid):return "hesab-vpn-dash-"+jobid(jid)+".service"

def get(jid):
    folder=BASE/jobid(jid)
    doc=load(folder/"result.json")
    if doc["state"] in ("queued","running") and time.time()-doc["at"]>20:
        p=subprocess.run(["systemctl","is-active","--quiet",unit(jid)],timeout=5)
        if p.returncode:
            doc=load(folder/"result.json")
            if doc["state"] in ("queued","running"):
                doc=dict(doc,state="uncertain",output="Worker ended without confirmed result. Inspect Maya4 before retry.")
                if doc.get("action") not in READ:save(BASE/"review-required.json",{"job":jid})
    return dict(ok=True,job=jid,**doc)

def start(req):
    with (BASE/"submit.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if req["action"] not in READ and (BASE/"review-required.json").exists():
            return {"ok":False,"error":"Prior mutation uncertain; inspect server and clear review latch manually"}
        current=BASE/"current.json"
        if current.exists():
            old=load(current)["job"]
            prior=get(old)
            if prior["state"] in ("queued","running"):
                return {"ok":False,"error":"A server job is running","job":old}
            if prior["state"]=="uncertain" and req["action"] not in READ:
                return {"ok":False,"error":"Previous operation uncertain; inspect server before any mutation"}
        jid=secrets.token_hex(16);folder=BASE/jid;folder.mkdir(mode=0o700)
        save(folder/"request.json",req)
        save(folder/"result.json",{"state":"queued","action":req["action"],"at":time.time(),"output":""})
        save(current,{"job":jid})
        try:
            cmd("systemd-run","--unit="+unit(jid),
                "--property=UMask=0077","--property=RuntimeMaxSec=2400",
                "/usr/bin/python3",str(AGENT),"--worker",jid,timeout=10)
        except (OSError,subprocess.SubprocessError):
            # Start failure can be ambiguous; never automatically retry.
            save(folder/"result.json",{"state":"uncertain","action":req["action"],"at":time.time(),"output":"Unable to confirm worker launch."})
            if req["action"] not in READ:save(BASE/"review-required.json",{"job":jid})
            return {"ok":False,"error":"Worker launch uncertain","job":jid}
        return {"ok":True,"job":jid,"state":"queued"}

def pinned_source():
    need(OP.is_file() and not OP.is_symlink() and OP.stat().st_uid==0,"Operator V2 missing")
    raw=OP.read_bytes()
    need(hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()==OP_BLOB,"Operator version differs; refused")
    return raw.decode()

HEALTH_PREFIXES=("Connection: ","VPN port: ","Internet: ","HTTPS response: ","Download speed: ","Health: ")

def execute(req,folder):
    action=req["action"]
    if action=="candidate-key":
        pub=Path(str(KEY)+".pub").read_text().split()
        need(len(pub)>=2 and pub[0]=="ssh-ed25519","Candidate key unavailable")
        print("CANDIDATE_PUBLIC_KEY "+" ".join(pub[:2]))
        return
    pinned_source()
    need(action in ("status","health","audit","logs","standby-check","optimizer"),"Replacement lane not provisioned")
    subprocess.run([str(OP),action],stdin=subprocess.DEVNULL,check=True,timeout=150)

def safe_output(log,action=None):
    lines=[]
    prefixes=HEALTH_PREFIXES if action=="health" else PREFIXES
    for line in log.read_text(errors="replace").splitlines():
        if line.startswith(prefixes):
            line="".join(c for c in line if c.isprintable())
            lines.append(line[:400])
    return "\n".join(lines[-100:])[:24000]

def worker(jid):
    folder=BASE/jobid(jid);req=valid(load(folder/"request.json"))
    save(folder/"result.json",{"state":"running","action":req["action"],"at":time.time(),"output":""})
    log=folder/"private.log"
    # Root-only raw journal. Browser sees only reviewed summary prefixes.
    with log.open("w") as f:
        os.dup2(f.fileno(),1);os.dup2(f.fileno(),2)
        state="failed"
        try:
            execute(req,folder)
            print("DASH_JOB_OK",flush=True);state="success"
        except BaseException as exc:
            print("DASH_JOB_ERROR "+type(exc).__name__,flush=True)
        finally:
            sys.stdout.flush();sys.stderr.flush()
            output=safe_output(log,req["action"])
            if req["action"]=="health" and not any(line.startswith("Health: ") for line in output.splitlines()):
                output=(output+"\nHealth: UNVERIFIED (check did not complete)").strip()
            if any(x in output for x in ("ROLLBACK_REQUIRES_MANUAL_REVIEW","LOCAL_ROLLBACK_REQUIRES_MANUAL_REVIEW")):
                state="uncertain"
                save(BASE/"review-required.json",{"job":jid})
            save(folder/"result.json",{"state":state,"action":req["action"],"at":time.time(),"output":output})
    return 0 if state=="success" else 1

def self_test():
    assert valid({"op":"start","action":"status"})
    assert valid({"op":"start","action":"optimizer","confirm":"OPTIMIZE"})
    for payload in ({"op":"start","action":"status","shell":"id"},{"op":"start","action":"optimizer"},{"op":"get","job":"../bad"},{"op":"start","action":"switch-primary","confirm":"SWITCH PRIMARY"},{"op":"start","action":"replace","target":"8.8.8.8"}):
        try:valid(payload)
        except (ValueError,TypeError):pass
        else:raise AssertionError("Invalid request accepted")
    compile(pinned_source(),str(OP),"exec")
    subprocess.run([str(OP),"self-test"],check=True)
    print("AGENT_SELF_TEST=PASS")

def main():
    os.umask(0o077);need(os.geteuid()==0,"Root required")
    if sys.argv[1:]==["--self-test"]:self_test();return 0
    if len(sys.argv)==3 and sys.argv[1]=="--worker":return worker(sys.argv[2])
    need(sys.argv[1:]==[] and os.environ.get("SSH_ORIGINAL_COMMAND")=="hesab-vpn-dash-v1","Restricted SSH command required")
    raw=sys.stdin.buffer.readline(4097)
    need(len(raw)<=4096 and raw.endswith(b"\n"),"Invalid request size")
    req=valid(json.loads(raw))
    BASE.mkdir(mode=0o700,exist_ok=True)
    if req["op"]=="ping":answer={"ok":True,"agent":"HESAB_VPN_DASH_V1"}
    elif req["op"]=="get":answer=get(req["job"])
    else:answer=start(req)
    print(json.dumps(answer,ensure_ascii=True));return 0

if __name__=="__main__":
    try:sys.exit(main())
    except Exception:
        print('{"ok":false,"error":"Request refused or server unavailable"}')
        sys.exit(2)
