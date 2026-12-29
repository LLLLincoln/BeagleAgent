"""Read-only subscription windows. Return numbers and fixed labels only."""
import datetime as dt
import json
import math
import re
import subprocess
import threading
import time
import codex_link


def number(v):
    return type(v) in (float,int) and math.isfinite(v)


def row(minutes,left,reset=None,group=""):
    if not number(left) or not 0<=left<=100:
        return None
    if isinstance(reset,str):
        try:
            reset=dt.datetime.fromisoformat(reset.replace("Z","+00:00")).timestamp()
        except (ValueError,OverflowError,OSError):
            reset=None
    return dict(minutes=minutes if type(minutes) is int and 0<minutes<=525600 else None,
                left=round(left,2),reset=int(reset) if number(reset) and 0<reset<1e11 else None,group=group)


def result(windows=(),source="cli"):
    return dict(windows=sorted([v for v in windows if v],key=lambda v:v["minutes"] or 0)[:12],
                checked=int(time.time()),source=source)


def codex_limits(payload):
    limits=(payload.get("rateLimitsByLimitId") or {}).get("codex") or payload.get("rateLimits") or {}
    windows=[]
    for key in ("primary","secondary"):
        v=limits.get(key) or {}
        if number(v.get("usedPercent")):
            windows.append(row(v.get("windowDurationMins"),100-v["usedPercent"],v.get("resetsAt")))
    return result(windows)


def codex_query(exe,folder,env):
    for name in ("db","diagnostics"):
        (folder/name).mkdir(exist_ok=True)
    args=[exe,"--no-daemon","-c","log_dir="+json.dumps(str(folder/"diagnostics")),
          "-c",'history.persistence="none"',"-c","analytics.enabled=false",
          "-c",'forced_login_method="chatgpt"',"-c","mcp_servers={}","--disable","plugins",
          "--disable","apps","--disable","memories","-c","sqlite_home="+json.dumps(str(folder/"db")),
          "app-server","--stdio"]
    env=dict(env,CODEX_SQLITE_HOME=str(folder/"db"))
    with subprocess.Popen(args,cwd=codex_link.ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,creationflags=codex_link.HIDDEN) as proc:
        timer=threading.Timer(28,proc.kill)
        timer.start()
        try:
            def send(obj):
                proc.stdin.write((json.dumps(dict(jsonrpc="2.0",**obj))+"\n").encode())
                proc.stdin.flush()
            send(dict(id=1,method="initialize",params={"clientInfo":{"name":"beagleagent","version":"0.9","title":"BeagleAgent"},"capabilities":{"experimentalApi":True}}))
            for _ in range(50):
                data=proc.stdout.readline(512000)
                if not data:
                    break
                msg=json.loads(data)
                if "error" in msg and msg.get("id") in (1,2):
                    return result()
                if msg.get("id")==1 and "result" in msg:
                    send(dict(method="initialized",params={}))
                    send(dict(id=2,method="account/rateLimits/read",params={}))
                if msg.get("id")==2:
                    return codex_limits(msg.get("result") or {})
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.terminate()
    return result()


def agy_limits(payload,gemini_only=False):
    windows=[]
    for g in payload["command"]["data"]["groups"]:
        for b in g.get("buckets",[]):
            group=b["id"].split("-")[0]
            f=b.get("remaining_fraction")
            if group not in (("gemini",) if gemini_only else ("gemini","3p")) or not number(f):
                continue
            minutes={"weekly":10080,"5h":300}.get(b["window"])
            windows.append(row(minutes,100*f,b.get("reset_time"),group))
    return result(windows)


def claude_limits(raw,*,events_only=False):
    windows={}
    for line in raw.splitlines():
        try:
            event=json.loads(line)
        except (ValueError,UnicodeError):
            continue
        if not isinstance(event,dict):
            continue
        if event.get("type")=="rate_limit_event":
            r=event.get("rate_limit_info") or {}
            v=r.get("utilization")
            key=r.get("rateLimitType")
            if number(v) and 0<=v<=1:
                minutes={"five_hour":300,"seven_day":10080,"seven_day_opus":10080}.get(key)
                group="opus" if key=="seven_day_opus" else ""
                windows[(minutes,group)]=row(minutes,100-100*v,r.get("resetsAt"),group)
        if events_only:
            continue
        limits=event.get("rate_limits") or {}
        for key,minutes in (("five_hour",300),("seven_day",10080)):
            r=limits.get(key) or {}
            if number(r.get("used_percentage")):
                windows[(minutes,"")]=row(minutes,100-r["used_percentage"],r.get("resets_at"))
        if event.get("type")=="result" and isinstance(event.get("result"),str):
            text=re.sub(r"\x1b\[[0-9;]*m","",event["result"]).lower()
            bucket=None
            for part in text.splitlines():
                if re.search(r"current session|5[- ]?hour|five.hour",part):
                    bucket=(300,"")
                elif re.search(r"current week|weekly limit|7[- ]?day",part):
                    bucket=(10080,"opus" if "opus" in part else "sonnet" if "sonnet" in part else "")
                elif re.search(r"credits|extra usage|context|cost|spend",part):
                    bucket=None
                match=re.search(r"(\d{1,3}(?:\.\d+)?)\s*%\s*(used|remaining|left|consumed)",part)
                if bucket and match:
                    v=float(match[1])
                    left=100-v if match[2] in ("used","consumed") else v
                    windows.setdefault(bucket,row(bucket[0],left,group=bucket[1]))
                    bucket=None
    return result(windows.values(),"event" if events_only else "cli")


def agy_query(exe,folder,env,remote):
    temp=dict(env,TMP=str(folder),TEMP=str(folder),TMPDIR=str(folder))
    p=subprocess.run([exe,"usage","--json"],env=temp,cwd=codex_link.ROOT,stdin=subprocess.DEVNULL,
                     capture_output=True,timeout=25,creationflags=codex_link.HIDDEN)
    return agy_limits(json.loads(p.stdout),remote) if not p.returncode else result()


def local(engine,exe):
    try:
        with codex_link.ram_workspace() as folder:
            env=codex_link.system_env()
            if engine=="codex":
                return codex_query(exe,folder,env)
            return agy_query(exe,folder,env,False)
    except Exception:
        return result()


def local_reports(info,update):
    """Quota I/O is never on the interactive message path."""
    import agy_link
    def query(name,locate):
        try:
            report=local(name,locate())
        except Exception:
            report=result()
        update(name,report)
    for key,exe in (("codex",codex_link.account),("agy",agy_link.binary)):
        if key=="codex" and info.get("shared_codex"):
            continue
        if (info if key=="codex" else info.get(key,{})).get("ready"):
            threading.Thread(target=query,args=(key,exe),daemon=True).start()


def add(info,name,report):
    if name=="agy":
        return dict(info,agy=dict(info.get("agy",{}),quota=report))
    return dict(info,quota=report)
