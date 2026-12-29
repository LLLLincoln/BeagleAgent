"""Fixed Server2 SSH transport. User text is sent over stdin, never in argv."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time

import codex_link as codex
from server2.worker import MODELS

import host_config
KEY=host_config.KEY
LABELS={"codex":"Codex","agy":"Antigravity","claude":"Claude Code"}
ERROR="Server2 连接不可用，请检查 SSH 专用密钥或网络，然后在设置中重新检测。"


def command():
    ssh=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32/OpenSSH/ssh.exe"
    return [str(ssh),"-T","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=yes",
            "-o","ConnectTimeout=12","-o","ServerAliveInterval=30","-o","ServerAliveCountMax=3",
            "-i",str(KEY),host_config.alias(),"beagleagent-v1"]


def exchange(message,cancel,timeout):
    data=(json.dumps(message,ensure_ascii=False,separators=(",",":"))+"\n").encode()
    if len(data)>900000:
        raise codex.Unavailable("本轮材料超出 Server2 的请求大小限制。")
    if not host_config.remote_enabled() or not KEY.is_file() or cancel.is_set():
        raise codex.Unavailable(ERROR)
    try:
        proc=subprocess.Popen(command(),creationflags=codex.HIDDEN,env=codex.system_env(),
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    except OSError:
        raise codex.Unavailable(ERROR) from None
    reply=[]
    def transfer():
        try:
            proc.stdin.write(data)
            proc.stdin.flush()
            line=proc.stdout.readline(500001)
            if line.endswith(b"\n") and len(line)<=500000:
                reply.append(json.loads(line))
        except (ValueError,OSError):
            pass
    io=threading.Thread(target=transfer,daemon=True)
    deadline=None if timeout is None else time.monotonic()+timeout
    try:
        io.start()
        while io.is_alive():
            if cancel.is_set():
                raise codex.Unavailable("Server2 请求已取消。")
            if deadline is not None and time.monotonic()>=deadline:
                raise codex.Unavailable(f"Server2 连接等待 {timeout} 秒超时，回复未确认，未自动重试。")
            io.join(.15)
        if (proc.wait(timeout=6) or not reply or not isinstance(reply[0],dict)
                or reply[0].get("protocol")!=1):
            raise codex.Unavailable(ERROR)
        if "error" in reply[0]:
            raise codex.Unavailable("Server2 · "+str(reply[0]["error"])[:210])
        return reply[0]["result"]
    except (OSError,subprocess.TimeoutExpired,KeyError):
        raise codex.Unavailable(ERROR) from None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        io.join(1)
        for stream in (proc.stdin,proc.stdout):
            try:
                stream.close()
            except OSError:
                pass


def probe():
    if not host_config.remote_enabled() or not KEY.is_file() or os.environ.get("BEAGLE_SERVER2")=="0":
        return {}
    try:
        status=exchange({"op":"probe"},threading.Event(),55)
        if type(status)!=dict or any(type(status.get(k))!=dict for k in MODELS):
            raise codex.Unavailable(ERROR)
        return {k:dict(ready=info.get("ready") is True,version=str(info.get("version",""))[:60],
                       error=str(info.get("error",""))[:200],models=info.get("models",{}),
                       source=info.get("source","legacy"),checked_at=info.get("checked_at"))
                for k,info in status.items() if k in MODELS}
    except codex.Unavailable as exc:
        return {k:dict(ready=False,version="",error=str(exc),models=models) for k,models in MODELS.items()}


def request(engine,prompt,model,effort,cancel,planning=False,images=None):
    if images:
        raise codex.Unavailable("截图需要连接新版 Server2 工作台。")
    if engine not in MODELS or not model.startswith({"codex":"gpt-","agy":"gemini-","claude":"claude-"}[engine]) or effort not in (*codex.LEVELS,"default"):
        raise codex.Unavailable("Server2 不支持当前名片的模型与档位。")
    result=exchange(dict(op="turn",engine=engine,prompt=prompt,model=model,
                         effort=effort,planning=planning),cancel,None)
    if not isinstance(result,dict) or not isinstance(result.get("text"),str) or not isinstance(result.get("usage"),dict):
        raise codex.Unavailable("Server2 回复格式异常，已暂停。")
    usage={k:int(result["usage"].get(k,0)) for k in ("input_tokens","output_tokens","cached_input_tokens")}
    codex.reported(usage,{"model":result["usage"].get("actual_model"),"effort":result["usage"].get("actual_effort")})
    return result["text"],usage


if __name__=="__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for k,v in probe().items():
        print(k,v["version"],v["ready"],v["error"])
