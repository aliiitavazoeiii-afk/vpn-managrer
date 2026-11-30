#!/usr/bin/env python3
"""Fixed Maya1/Maya3/Maya4 SSH command bridge over an existing private bind-mounted directory."""
import json
import os
from pathlib import Path
import re
import socketserver
import stat
import subprocess
import threading
import time

ROOT=Path("/opt/vpn-control-center/maya_extra_sync")
SOCK=ROOT/"vpn_dash_v1.sock"
NODES={"maya1":("94.184.4.38",Path("/root/.ssh/hesab_vpn_dash_maya1")),
       "maya-s3":("185.215.230.221",Path("/root/.ssh/hesab_vpn_dash_maya3")),
       "maya4":("5.10.249.206",Path("/root/.ssh/hesab_vpn_dash_maya4"))}
KNOWN=Path("/root/.ssh/known_hosts")
AUDIT=Path("/var/lib/hesab-vpn-dash-v1/audit.jsonl")
LOCKS={node:threading.Lock() for node in NODES}
AUDIT_LOCK=threading.Lock()

def verify_message(data):
    if not isinstance(data,dict) or set(data)!={"server","request"} or data["server"] not in NODES:
        raise ValueError("Server not connected")
    req=data["request"]
    if not isinstance(req,dict) or req.get("op") not in ("ping","start","get"):
        raise ValueError("Invalid request")
    if req["op"]=="ping" and set(req)!={"op"}:raise ValueError("Invalid ping")
    if req["op"]=="get" and (set(req)!={"op","job"} or not isinstance(req["job"],str) or not re.fullmatch(r"[a-f0-9]{32}",req["job"])):
        raise ValueError("Invalid job")
    if req["op"]=="start":
        action=req.get("action")
        if data["server"]=="maya4" and action not in ("status","health","audit","logs","standby-check","candidate-key","optimizer","replace-permanent"):
            raise ValueError("Maya4 permanent single-primary mode")
        if action=="replace-permanent":
            if data["server"]!="maya4" or set(req) not in ({"op","action","target","password","confirm"},{"op","action","target","fingerprint","password","confirm"}):
                raise ValueError("Invalid permanent replacement")
            if not isinstance(req["password"],str) or not 0<len(req["password"])<=512:
                raise ValueError("Invalid password")
            return req
        if action in ("status","health","audit","logs","standby-check","candidate-key"):
            if set(req)!={"op","action"}:raise ValueError("Invalid read action")
        elif action in ("optimizer","switch-primary","switch-standby","standby-off"):
            if set(req)!={"op","action","confirm"}:raise ValueError("Invalid mutation")
        elif action=="replace":
            if set(req)!={"op","action","confirm","target","fingerprint"}:raise ValueError("Invalid replacement")
        else:raise ValueError("Action not allowed")
    return req

def audit(node,req,answer):
    if req["op"]!="start":return
    event={"at":int(time.time()),"node":node,"action":req.get("action"),
           "ok":answer.get("ok") is True,"job":answer.get("job")}
    with AUDIT_LOCK:
        fd=os.open(AUDIT,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"a") as f:f.write(json.dumps(event)+"\n")

def handle(data):
    req=verify_message(data)
    node=data["server"];host,key=NODES[node];lock=LOCKS[node]
    if not lock.acquire(timeout=2):
        return {"ok":False,"error":"Server bridge busy; retry status"}
    try:
        if not key.is_file() or key.is_symlink() or key.stat().st_mode&0o077:
            raise ValueError("Dedicated identity unavailable")
        proc=subprocess.run(["ssh","-T","-i",str(key),"-o","IdentitiesOnly=yes",
            "-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","UserKnownHostsFile="+str(KNOWN),
            "-o","ConnectTimeout=8","-o","ServerAliveInterval=5","-o","ServerAliveCountMax=2",
            "root@"+host,"hesab-vpn-dash-v1"],input=json.dumps(req)+"\n",
            capture_output=True,text=True,timeout=22)
        if len(proc.stdout)>50000:raise ValueError("Oversized agent response")
        answer=json.loads(proc.stdout)
        if not isinstance(answer,dict) or type(answer.get("ok")) is not bool:
            raise ValueError("Invalid agent reply")
        if proc.returncode and answer["ok"]:raise ValueError("Unverified reply")
        audit(node,req,answer)
        return answer
    except (ValueError,OSError,subprocess.SubprocessError):
        answer={"ok":False,"error":"Agent unreachable or result uncertain; do not retry a mutation blindly"}
        audit(node,req,answer);return answer
    finally:lock.release()

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(27)
        try:
            line=self.rfile.readline(8193)
            if len(line)>8192 or not line.endswith(b"\n"):raise ValueError("Invalid request")
            answer=handle(json.loads(line))
        except Exception:answer={"ok":False,"error":"Request rejected or bridge unavailable"}
        self.wfile.write(json.dumps(answer,ensure_ascii=True).encode()+b"\n")

def main():
    os.umask(0o077)
    if os.geteuid()!=0:raise PermissionError("Root required")
    if not ROOT.is_dir() or ROOT.is_symlink():raise ValueError("Existing live mount required")
    AUDIT.parent.mkdir(mode=0o700,exist_ok=True)
    if os.path.lexists(SOCK):
        if not stat.S_ISSOCK(SOCK.lstat().st_mode):raise ValueError("Refusing existing non-socket")
        SOCK.unlink()
    with socketserver.UnixStreamServer(str(SOCK),Handler) as server:
        os.chmod(SOCK,0o660)
        server.serve_forever(poll_interval=.2)

if __name__=="__main__":main()
