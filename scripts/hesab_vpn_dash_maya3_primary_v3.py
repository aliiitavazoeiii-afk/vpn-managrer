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
OP=Path("/opt/solo-backhaul/operator-v2/maya3_solo_operator_v2.py")
OP_BLOB="7e0628356645b02e2d17cd2abad62a3ab50c48e7"
KEY=Path("/root/.ssh/hesab_vpn_candidate")
CONFIRM={"optimizer":"OPTIMIZE","switch-primary":"SWITCH PRIMARY",
         "switch-standby":"SWITCH STANDBY","standby-off":"STANDBY OFF"}
READ={"status","health","audit","logs","standby-check","candidate-key"}
PREFIXES=("IRAN_NODE ","XRAY_ACTIVE_SOCKS_PORT ","LOAD_BALANCER ",
 "HEALTH_CONTROLLER ","MODE ","ACTIVE_BACKHAUL ","FOREIGN_CONFIGURED_IP ",
 "TRANSPORT_SERVICE ","UPTIME ","DISK_FREE_GB ","MEM_AVAILABLE_KB ","SERVICE ",
 "PSI ","SOLO_PRIMARY ","SOLO_STANDBY ","SOLO_ACTIVE ","REPLACEMENT_SLOT ","STANDBY_SERVICE ","MAYA3_TRANSPORT_FINGERPRINT_UNCHANGED",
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
    elif action=="replace":
        need(set(req)=={"op","action","target","fingerprint","confirm"},"Invalid replacement fields")
        ip=ipaddress.IPv4Address(req["target"])
        need(ip.is_global and str(ip)==req["target"],"Public IPv4 required")
        need(isinstance(req["fingerprint"],str) and re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}",req["fingerprint"]),"Verified ED25519 SHA256 fingerprint required")
        need(req["confirm"]=="REPLACE "+str(ip),"Confirmation mismatch")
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
                doc=dict(doc,state="uncertain",output="Worker ended without confirmed result. Inspect Maya3 before retry.")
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

def candidate_options(req,folder):
    ip=req["target"]
    reserved={"94.184.4.38","185.215.230.221","5.10.249.206","152.237.230.159","82.152.132.159","152.237.230.77","152.237.230.140"}
    lane=json.loads(Path("/etc/dual-ha/bh2-experiment/state.json").read_text())
    reserved.update((lane["foreign_ip"],lane.get("old_mieru_ip")))
    need(ip not in reserved,"Candidate must be distinct from known servers")
    # Only independently supplied fingerprint can authorize the candidate.
    scan=cmd("ssh-keyscan","-T","8","-t","ed25519",ip,timeout=12)
    keys=[]
    for line in scan.splitlines():
        parts=line.split()
        if len(parts)==3 and parts[0]==ip and parts[1]=="ssh-ed25519":
            actual="SHA256:"+base64.b64encode(hashlib.sha256(base64.b64decode(parts[2],validate=True)).digest()).decode().rstrip("=")
            if actual==req["fingerprint"]: keys.append(line)
    need(len(set(keys))==1,"Candidate host fingerprint mismatch")
    known=folder/"known_hosts";known.write_text(keys[0]+"\n")
    need(KEY.is_file() and not KEY.is_symlink() and KEY.stat().st_uid==0 and KEY.stat().st_mode&0o077==0,"Candidate identity missing")
    return ["-F","/dev/null","-i",str(KEY),"-o","IdentitiesOnly=yes",
            "-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
            "-o","HostKeyAlgorithms=ssh-ed25519","-o","UserKnownHostsFile="+str(known),
            "-o","GlobalKnownHostsFile=/dev/null","-o","ConnectTimeout=10",
            "-o","ServerAliveInterval=10","-o","ServerAliveCountMax=3"]

def operator(req,folder):
    source=pinned_source()
    ns={"__name__":"hesab_vpn_dash_operator","__file__":str(OP)}
    if req["action"]=="replace":
        # The reviewed V2 uses plain SSH. Bind its three fixed call sites to
        # this job's independently verified host key and dedicated identity.
        opts=candidate_options(req,folder)
        a='ssh=["ssh","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=10","root@"+target]'
        b='["scp","-o","StrictHostKeyChecking=yes",'
        need(source.count(a)==1 and source.count(b)==2,"V2 SSH layout changed")
        source=source.replace(a,'ssh=["ssh",*DASH_SSH_OPTIONS,"root@"+target]').replace(b,'["scp",*DASH_SSH_OPTIONS,')
        ns["DASH_SSH_OPTIONS"]=opts
    exec(compile(source,str(OP),"exec"),ns)
    def confirmed(phrase):
        need(req.get("confirm")==phrase,"Confirmation mismatch")
    ns["confirm"]=confirmed
    return ns

HEALTH_PREFIXES=("Connection: ","VPN port: ","Internet: ","HTTPS response: ","Download speed: ","Health: ")

def health_metrics(text):
    parts=text.strip().split()
    if len(parts)!=3:raise ValueError("Invalid speed measurement")
    code,size,speed=parts
    size=float(size);speed=float(speed)
    if code!="200" or size!=5000000 or not math.isfinite(speed) or speed<=0:
        raise ValueError("Incomplete download")
    return speed*8/1000000

def simple_health(op):
    """One active route only, bounded 5 MB HTTPS download; read-only."""
    try:
        _,_,_,route=op["configs"]()
        port=op["PORTS"][route]
        expected=op["meta"](route)["foreign_ip"]
    except (RuntimeError,OSError,ValueError,KeyError,subprocess.SubprocessError):
        print("Health: UNVERIFIED (active route could not be identified)",flush=True)
        raise
    listeners=cmd("ss","-Hlnpt","( sport = :443 )",timeout=5)
    vpn_ready="xray" in listeners.lower()
    print("VPN port: 443 - "+("LISTENING" if vpn_ready else "NOT VERIFIED"),flush=True)
    base=["curl","-q","-4","--noproxy","","--socks5-hostname","127.0.0.1:"+str(port),
          "--connect-timeout","5","--max-time","15","-fsS"]
    try:
        trace=cmd(*base,"-w","\nDASH_TTFB=%{time_starttransfer}\n","https://www.cloudflare.com/cdn-cgi/trace",timeout=18)
        ips=[x[3:] for x in trace.splitlines() if x.startswith("ip=")]
        timings=[float(x.split("=",1)[1]) for x in trace.splitlines() if x.startswith("DASH_TTFB=")]
        if ips!=[expected] or len(timings)!=1 or not math.isfinite(timings[0]) or timings[0]<=0:
            raise ValueError("Unexpected egress or timing")
    except (OSError,ValueError,subprocess.SubprocessError):
        print("Connection: FAILED",flush=True)
        print("Internet: NOT VERIFIED",flush=True)
        print("HTTPS response: N/A",flush=True)
        print("Download speed: N/A",flush=True)
        print("Health: FAILED",flush=True)
        raise
    print("Connection: CONNECTED",flush=True)
    print("Internet: HTTPS VERIFIED",flush=True)
    print("HTTPS response: "+str(round(timings[0]*1000))+" ms",flush=True)
    speed_ok=False
    try:
        result=cmd(*base,"--max-time","25","--max-filesize","5000000",
                   "-o","/dev/null","-w","%{http_code} %{size_download} %{speed_download}",
                   "https://speed.cloudflare.com/__down?bytes=5000000",timeout=28)
        mbps=health_metrics(result)
        print("Download speed: "+format(mbps,".2f")+" Mbps (5 MB sample)",flush=True)
        speed_ok=True
    except (OSError,ValueError,subprocess.SubprocessError):
        print("Download speed: N/A (test incomplete)",flush=True)
    if not vpn_ready:
        print("Health: FAILED (VPN listener missing)",flush=True)
        raise ValueError("VPN listener missing")
    print("Health: "+("HEALTHY" if speed_ok else "PARTIAL (speed unavailable)"),flush=True)

def promoted_operator():
    import importlib.util
    p=Path("/opt/solo-backhaul/operator-v3/maya3_primary_promotion_v3.py")
    need(p.is_file() and not p.is_symlink() and p.stat().st_uid==0 and not p.stat().st_mode&0o022,"Promoted operator missing")
    raw=p.read_bytes()
    need(hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()=="f396e4abf3b686b3bce7b3638a0cf8062493ab33","Promoted operator version differs")
    spec=importlib.util.spec_from_file_location("maya3_promoted_operator",p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m

def execute(req,folder):
    action=req["action"]
    if os.path.lexists("/etc/solo-backhaul/maya3-primary-v3.json"):
        # Reject obsolete fixed-role mutations following explicit promotion.
        with open("/run/solo-direct-operator-v2.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            m=promoted_operator()
            if action=="health":
                m.verify()
                simple_health(vars(m))
            elif action=="status":
                m.status()
            elif action=="standby-check":
                m.status()
                print("standby UNCONFIGURED")
            else:
                print("REPLACEMENT_SLOT NOT_CONFIGURED",flush=True)
                raise ValueError("Legacy operation disabled after role promotion")
        return
    if action=="candidate-key":
        pub=Path(str(KEY)+".pub").read_text().split()
        need(len(pub)>=2 and pub[0]=="ssh-ed25519","Candidate key unavailable")
        print("CANDIDATE_PUBLIC_KEY "+" ".join(pub[:2]))
        return
    if action=="logs":
        # Do not expose raw transport journal contents or credentials.
        for name in ("x-ui.service","dual-ha-backhaul.service","dual-ha-backhaul-router.service","dual-ha-backhaul-tls.service","dual-ha-bh2-server.service","dual-ha-bh2-router.service","dual-ha-bh2-tls.service"):
            out=cmd("journalctl","-u",name,"-p","warning","--since","24 hours ago","-n","50","-o","json","--no-pager")
            rows=[json.loads(line) for line in out.splitlines() if line.startswith("{")]
            print("WARNINGS",name,"last_24h_count_up_to_50="+str(len(rows)))
        return
    op=operator(req,folder)
    if action=="health":
        with open("/run/solo-direct-operator-v2.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            simple_health(op)
        return
    if action in ("status","audit","standby-check","optimizer"):
        # Maya3 CLI optimizer obtains the shared lock and verifies its own guard.
        subprocess.run([str(OP),action],stdin=subprocess.DEVNULL,check=True,timeout=150)
        return
    with open("/run/solo-direct-operator-v2.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=="replace":op["stage_replace"](req["target"])
        elif action=="switch-primary":op["switch"]("primary")
        elif action=="switch-standby":op["switch"]("standby")
        elif action=="standby-off":op["standby_off"]()
        else:raise ValueError("Unsupported operation")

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
    assert health_metrics("200 5000000 1000000")==8.0
    for bad in ("200 4999999 1000000","404 5000000 1000000","200 5000000 nan","200 5000000 0"):
        try:health_metrics(bad)
        except ValueError:pass
        else:raise AssertionError("Invalid speed measurement accepted")
    with tempfile.TemporaryDirectory() as tmp:
        log=Path(tmp)/"health.log"
        log.write_text("SERVICE old ACTIVE\nSOCKS 18080 NOT_VERIFIED\nHealth: HEALTHY\nDASH_JOB_OK\n")
        assert safe_output(log,"health")=="Health: HEALTHY"
    from unittest.mock import patch
    import io
    fake={"configs":lambda:(None,None,None,"primary"),
          "PORTS":{"primary":21001},
          "meta":lambda role:{"foreign_ip":"152.237.230.140"}}
    capture=io.StringIO()
    with patch.object(sys.modules[__name__],"cmd",side_effect=[
        'LISTEN users:(("xray",pid=1))',
        "ip=152.237.230.140\nDASH_TTFB=0.185",
        "200 5000000 1000000"]) as command,contextlib.redirect_stdout(capture):
        simple_health(fake)
    assert "Health: HEALTHY" in capture.getvalue() and "Download speed: 8.00 Mbps" in capture.getvalue()
    assert all("127.0.0.1:21001" in c.args for c in command.call_args_list[1:])
    for payload in ({"op":"start","action":"status","shell":"id"},{"op":"start","action":"optimizer"},{"op":"get","job":"../bad"},{"op":"start","action":"replace","target":"127.0.0.1","fingerprint":"SHA256:"+"a"*43,"confirm":"REPLACE 127.0.0.1"}):
        try:valid(payload)
        except (ValueError,TypeError):pass
        else:raise AssertionError("Invalid request accepted")
    assert valid({"op":"start","action":"switch-primary","confirm":"SWITCH PRIMARY"})
    source=pinned_source()
    assert source.count('["scp","-o","StrictHostKeyChecking=yes",')==2
    compile(source,str(OP),"exec")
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
