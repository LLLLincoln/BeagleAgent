"""One JSON message per SSH channel. Never interpret chat as commands or paths."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time

ROOT=Path(__file__).resolve().parent
if __name__=="__main__":
    sys.path.insert(0,str(ROOT.parent))
import codex_link as codex
import agy_link as agy

BIN=Path.home()/".local/bin"
SCHEMA=1
MODELS={
    "codex":{"gpt-6.3-astra":["medium","high","xhigh","max"],
             "gpt-6.2-sol":["medium","high","xhigh"],"gpt-6-luna":["medium","high"]},
    "agy":{m:v for m,v in agy.MODELS.items() if m.startswith("gemini-")},
    "claude":{"claude-opus":["medium","high","xhigh","max"],"claude-sonnet":["medium","high"]},
}
LOGIN={"codex":["login","status"],"agy":["login","--status"],"claude":["auth","status"]}
SIGNIN={"codex":["login","--device-auth"],"agy":["login","--no-browser"],"claude":["auth","login"]}
CLAUDE_FLAGS=["-p","--output-format","stream-json","--verbose","--safe-mode","--no-session-persistence",
              "--tools","","--strict-mcp-config","--mcp-config",'{"mcpServers":{}}',
              "--disable-slash-commands","--permission-mode","dontAsk","--settings",'{"fastMode":false}']
_catalogs={}
_claude_report={}


def environment():
    env={k:os.environ[k] for k in ("HOME","USER","LOGNAME","LANG","TERM","XDG_RUNTIME_DIR",
                                   "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
    env.update(PATH=str(BIN)+":/usr/local/bin:/usr/bin:/bin",LC_ALL="C.UTF-8",SHELL="/bin/bash")
    return env


def subscribed(engine,code,raw):
    if code:
        return False
    if engine=="codex":
        return b"Logged in using ChatGPT" in raw.splitlines()
    if engine=="agy":
        return True
    try:
        obj=json.loads(raw)
        return (obj.get("loggedIn") is True and obj.get("authMethod")=="claude.ai"
                and obj.get("subscriptionType") in ("pro","max","team","enterprise"))
    except (ValueError,AttributeError):
        return False


def claude_models(raw):
    """SDK initialize has no user turn. Never infer subscription access from a release number."""
    found={}
    for line in raw.splitlines():
        try:
            packet=json.loads(line)
        except ValueError:
            continue
        if not isinstance(packet,dict) or packet.get("type")!="control_response":
            continue
        response=packet.get("response",{})
        if response.get("subtype")!="success":
            continue
        for row in response.get("response",{}).get("models",[]):
            if not isinstance(row,dict):
                continue
            alias=row.get("value","")
            model=str(row.get("resolvedModel") or alias).removesuffix("[1m]")
            if not re.fullmatch(r"claude-(?:opus|sonnet|haiku|fable)-[0-9][a-z0-9.\-]{0,44}",model):
                continue
            levels=[v for v in codex.LEVELS if v in (row.get("supportedEffortLevels") or [])] or ["default"]
            if model not in found or levels!=["default"]:
                found[model]=levels
            if alias in ("opus","sonnet","haiku","fable"):
                found["claude-"+alias]=levels
    return found


def inventory(engine,exe,diagnostic=False):
    with tempfile.TemporaryDirectory(prefix="beagle-inventory-",dir="/dev/shm" if os.name=="posix" else None) as work:
        env=environment()
        if engine=="codex":
            return codex.discover(exe,Path(work),env)
        if engine=="agy":
            p=subprocess.run([exe,"models"],cwd=work,env=env,capture_output=True,stdin=subprocess.DEVNULL,timeout=25)
            return {m:v for m,v in agy.models(p.stdout).items() if m.startswith("gemini-")} if not p.returncode else {}
        req=dict(type="control_request",request_id="inventory",request={"subtype":"initialize","hooks":{}})
        p=subprocess.run([exe,*CLAUDE_FLAGS,"--input-format","stream-json"],
                         cwd=work,env=env,capture_output=True,input=(json.dumps(req)+"\n").encode(),timeout=30)
        found=claude_models(p.stdout) if not p.returncode else {}
        if diagnostic:
            print("Claude control exit",p.returncode,"response bytes",len(p.stdout),flush=True)
            for line in p.stdout.splitlines():
                try:
                    event=json.loads(line)
                except ValueError:
                    continue
                if event.get("type")!="control_response":
                    continue
                sub=event.get("response",{})
                models=(sub.get("response") or {}).get("models",[])
                print("Model entries",len(models),"control ok",sub.get("subtype")=="success",flush=True)
                for row in models:
                    ids=[str(row.get(f,"")) for f in ("value","resolvedModel")]
                    if any("opus" in k for k in ids):
                        print("Opus entry",[k for k in ids if re.fullmatch(r"[a-z0-9.\[\]-]{1,60}",k)],
                              [v for v in codex.LEVELS if v in (row.get("supportedEffortLevels") or [])],flush=True)
            if p.returncode:
                print("CLI error category",[s for s in ("unknown option","invalid","safe mode","requires","login","auth","stream-json","not allowed")
                                           if s.encode() in p.stderr.lower()],flush=True)
        return found


def check(engine,refresh=True):
    exe=str(BIN/engine)
    previous=_catalogs.get(engine)
    result=dict(ready=False,version="",models=previous["models"] if previous else {},
                source="cache" if previous else "offline",error="Server2 上无法识别此 CLI。",checked_at=time.time())
    try:
        def read(*args):
            return subprocess.run([exe,*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,cwd=ROOT,env=environment(),timeout=22)
        v=read("--version")
        if v.returncode:
            return result
        result["version"]=(v.stdout or v.stderr).decode(errors="replace").strip().splitlines()[-1][:60]
        auth=read(*LOGIN[engine])
        body=auth.stdout+auth.stderr if engine=="codex" else auth.stdout
        ok=subscribed(engine,auth.returncode,body)
        if not ok:
            result.update(error="Server2 未确认订阅登录，请在服务器执行 "+engine+" "+" ".join(SIGNIN[engine]))
            return result
        if (not refresh and previous and previous["version"]==result["version"]
                and time.time()-previous["checked_at"] < codex.DISCOVERY_TTL):
            return previous
        result.update(error="Server2 无法核实该 CLI 可用模型，请重新检测。")
        found=inventory(engine,exe)
        if found:
            result.update(ready=True,models=found,source="cli",error="")
            _catalogs[engine]=result
        elif engine=="codex" and codex.catalog():
            result.update(ready=True,models=codex.catalog(),source="cache",error="")
    except (OSError,ValueError,TypeError,AttributeError,IndexError,subprocess.TimeoutExpired):
        pass
    return result


def claude_result(code,out,err):
    meta={}
    answer={}
    try:
        for line in out.splitlines():
            try:
                row=json.loads(line)
            except ValueError:
                continue
            if not isinstance(row,dict):
                continue
            if row.get("type")=="system" and row.get("subtype")=="init":
                codex.reported(meta,{"effort":row.get("effort")})
            if row.get("type")=="assistant":
                codex.reported(meta,row.get("message"))
            if row.get("type")=="result":
                answer=row
        if code or answer.get("is_error") or answer["type"]!="result" or answer["subtype"]!="success":
            raise ValueError
        models=answer.get("modelUsage") or {}
        if "actual_model" not in meta and len(models)==1:
            codex.reported(meta,{"model":next(iter(models))})
        codex.reported(meta,answer)
        payload=answer.get("structured_output") or json.loads(answer["result"])
        if not isinstance(payload,dict):
            raise ValueError
        counts=answer.get("usage",{})
        return json.dumps(payload,ensure_ascii=False),dict(meta,
            input_tokens=int(counts.get("input_tokens",0)),output_tokens=int(counts.get("output_tokens",0)),
            cached_input_tokens=int(counts.get("cache_read_input_tokens",0)))
    except (KeyError,ValueError,AttributeError,TypeError):
        lower=(out[-2048:]+err[-2048:]).lower()
        if any(word in lower for word in (b"quota",b"limit",b"429",b"credits")):
            raise codex.Unavailable("Claude Code 订阅用量受限，已暂停。") from None
        raise codex.Unavailable("Claude Code 未返回结构化结果，请核对服务器登录、网络和模型档位。") from None


def subscription(engine):
    """Metadata commands only, never retry a model to learn an allowance."""
    import quota09
    exe=str(BIN/engine)
    try:
        with tempfile.TemporaryDirectory(prefix="beagle-quota-",dir="/dev/shm") as work:
            if engine=="codex":
                return quota09.codex_query(exe,Path(work),environment())
            if engine=="agy":
                return quota09.agy_query(exe,Path(work),environment(),True)
            if engine=="claude":
                flags=[v for v in CLAUDE_FLAGS if v!="--disable-slash-commands"]
                # A local built-in slash command. No tools, MCP, paid fallback or user text.
                proc=subprocess.run([exe,*flags,"/usage"],cwd=work,env=environment(),stdin=subprocess.DEVNULL,
                                    capture_output=True,timeout=22)
                report=quota09.claude_limits(proc.stdout)
                if not proc.returncode and report["windows"]:
                    return report
                if _claude_report.get("windows"):
                    return _claude_report
    except Exception:
        pass
    return quota09.result()


def parameters(engine,model,effort,planning,prompt,folder,images=None):
    exe=str(BIN/engine)
    env=environment()
    if images:
        import images09
        images09.validate(images)
    if engine=="codex":
        args,_=codex.command(exe,folder,model,effort,planning)
        if images:
            args[3:3]=images09.for_codex(folder,images)
        env["CODEX_SQLITE_HOME"]=str(folder/"db")
        return args,env,prompt.encode(),codex.parse_response
    if engine=="agy":
        if images:
            raise codex.Unavailable("图片须通过 Antigravity 原生输入通道。")
        args=agy.command(exe,folder,model,effort,planning,_catalogs.get("agy",{}).get("models",{}))
        data=json.dumps({"event":"user","message":{"content":prompt}},ensure_ascii=False)+"\n"
        return args,env,data.encode(),agy.parse_response
    schema_path=ROOT/("plan.schema.json" if planning else "reply.schema.json")
    if not schema_path.is_file() and ROOT.name=="server2":
        schema_path=ROOT.parent/schema_path.name
    schema=schema_path.read_text(encoding="utf-8")
    arg=model.split("-",1)[1] if model in ("claude-opus","claude-sonnet","claude-haiku","claude-fable") else model
    args=[exe,*CLAUDE_FLAGS,"--json-schema",schema,"--model",arg]
    if effort!="default":
        args+=["--effort",effort]
    if images:
        args+=["--input-format","stream-json"]
        blocks=[]
        for url in images:
            header,data=url.split(",",1)
            blocks.append(dict(type="image",source=dict(type="base64",media_type=header[5:-7],data=data)))
        blocks.append(dict(type="text",text=prompt))
        prompt=json.dumps(dict(type="user",message=dict(role="user",content=blocks)),ensure_ascii=False)+"\n"
    return args,env,prompt.encode(),claude_result


def run_turn(engine,model,effort,planning,prompt,stop,images=None):
    status=check(engine,refresh=False)
    if not status["ready"]:
        raise codex.Unavailable(status["error"])
    if effort not in status["models"].get(model,[]):
        raise codex.Unavailable("Server2 当前订阅未列出所选模型或档位，未改用其他渠道。")
    with tempfile.TemporaryDirectory(prefix="beagleagent-",dir="/dev/shm") as work:
        if engine=="agy" and images:
            folder=Path(work)
            env=agy.environment(folder,environment())
            agy.require_login(str(BIN/"agy"),env)
            raw,usage=agy.native_vision(str(BIN/"agy"),folder,env,prompt,images,model,effort,stop,planning)
            return {"text":raw,"usage":usage}
        args,env,data,parse=parameters(engine,model,effort,planning,prompt,Path(work),images)
        if stop.is_set():
            raise codex.Unavailable("已取消。")
        proc=subprocess.Popen(args,cwd=work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,start_new_session=True)
        try:
            # Short communicate intervals only check for an explicit interruption.
            while not stop.is_set():
                try:
                    out,err=proc.communicate(data,timeout=.4)
                    if engine=="claude":
                        import quota09
                        event=quota09.claude_limits(out,events_only=True)
                        if event["windows"]:
                            _claude_report.update(event)
                    raw,usage=parse(proc.returncode,out,err)
                    if images:
                        usage["vision_source"]="native"
                    return {"text":raw,"usage":usage}
                except subprocess.TimeoutExpired:
                    data=None
            raise codex.Unavailable("服务器讨论已取消。")
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid,signal.SIGTERM)
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
                except ProcessLookupError:
                    pass


def dispatch(msg,stop):
    if msg=={"op":"probe"}:
        with ThreadPoolExecutor(max_workers=3) as pool:
            return dict(zip(MODELS,pool.map(check,MODELS)))
    if (not isinstance(msg,dict) or msg.get("op")!="turn" or
            set(msg)-{"images"}!={"op","engine","model","effort","planning","prompt"}):
        raise ValueError
    engine,model,effort=msg["engine"],msg["model"],msg["effort"]
    if (not all(type(x) is str for x in (engine,model,effort,msg["prompt"]))
            or not 0<len(msg["prompt"])<=180000 or type(msg["planning"]) is not bool
            or engine not in LOGIN or effort not in (*codex.LEVELS,"default")
            or not re.fullmatch({"codex":r"gpt-[a-z0-9.-]{1,64}","agy":r"gemini-[a-z0-9.-]{1,64}",
                                 "claude":r"claude-[a-z0-9.-]{1,64}"}[engine],model)):
        raise ValueError
    opts={}
    if "images" in msg:
        import images09
        opts["images"]=images09.validate(msg["images"])
    return run_turn(engine,model,effort,msg["planning"],msg["prompt"],stop,**opts)


def main():
    if sys.argv[1:]!=["--stdio"] or os.environ.get("SSH_ORIGINAL_COMMAND")!="beagleagent-v1":
        return 2
    os.umask(0o077)
    stop=threading.Event()
    signal.signal(signal.SIGHUP,lambda *_:stop.set())
    try:
        line=sys.stdin.buffer.readline(900001)
        if not line.endswith(b"\n") or len(line)>900000:
            return 2
        def disconnected():
            os.read(0,1)
            stop.set()
        threading.Thread(target=disconnected,daemon=True).start()
        response={"result":dispatch(json.loads(line),stop)}
    except codex.Unavailable as exc:
        response={"error":str(exc)}
    except Exception:
        response={"error":"Server2 无法完成请求，请重新检查连接、运行环境和登录。"}
    print(json.dumps(dict(response,protocol=SCHEMA),ensure_ascii=False),flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
