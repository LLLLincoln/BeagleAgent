"""Subscription-only Antigravity CLI bridge for independent, short-lived reviewers."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import time

from codex_link import HIDDEN,ROOT,LEVELS,Unavailable,ram_workspace,system_env,reported,timed_out
from agy_vision import native_vision


MODELS={
    "claude-opus-5-5":["low","medium","high"],
    "claude-sonnet-5-5":["low","medium","high"],
    "gemini-4-neon":["low","medium","high","xhigh"],
    "gemini-4-carbon":["low","medium","high"],
    "gemini-helium":["low","medium","high","xhigh"],
    "gemini-4-hydrogen":["low","medium","high","xhigh"],
}
_live=None


def models(raw):
    found={}
    for line in raw.decode("utf-8",errors="replace").splitlines():
        fields=line.split()
        if not fields or not re.fullmatch(r"(?:gemini|claude)-[a-z0-9][a-z0-9.\-]{1,64}",fields[0]):
            continue
        name,_,level=fields[0].rpartition("-")
        if level not in LEVELS:
            name,level=fields[0],"default"
        found.setdefault(name,set()).add(level)
    return {k:[level for level in (*LEVELS,"default") if level in v] for k,v in found.items()}


def binary():
    exe=shutil.which("agy.exe" if os.name=="nt" else "agy")
    if not exe:
        raise Unavailable("找不到 Antigravity CLI。请检查 agy 的安装。")
    return str(Path(exe).resolve())


def environment(folder,base=None):
    # A fresh profile covers conversations, summary DB, prompt history, and
    # child processes. Windows Credential Manager handles its own Google login.
    env=system_env() if base is None else dict(base)
    env.pop("CODEX_HOME",None)
    for key,part in {"USERPROFILE":"home","HOME":"home","APPDATA":"config","LOCALAPPDATA":"data",
                     "XDG_CONFIG_HOME":"config","XDG_CACHE_HOME":"cache","XDG_DATA_HOME":"data",
                     "TMP":"temporary","TEMP":"temporary","TMPDIR":"temporary"}.items():
        path=folder/part
        path.mkdir(exist_ok=True)
        env[key]=str(path)
    env.pop("HOMEPATH",None)
    env.pop("HOMEDRIVE",None)
    return env


def require_login(exe,env):
    result=subprocess.run([exe,"login","--status"],cwd=ROOT,env=env,creationflags=HIDDEN,
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,timeout=20)
    if result.returncode:
        raise Unavailable("Antigravity 未检测到 Google 登录。请检查 agy login --status。")


def probe():
    global _live
    try:
        exe=binary()
        env=system_env()
        require_login(exe,env)
        def cli_info(flag):
            return subprocess.run([exe,flag],cwd=ROOT,env=env,creationflags=HIDDEN,timeout=15,
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout.decode(errors="replace")
        version=cli_info("--version").strip()
        help_text=cli_info("--help")
        if not all(x in help_text for x in ("--settings","--json-schema","--input-format","--log-file")):
            raise Unavailable("当前 Antigravity 版本不支持隔离会话。")
        listing=subprocess.run([exe,"models"],cwd=ROOT,env=env,creationflags=HIDDEN,timeout=30,
                               stdin=subprocess.DEVNULL,capture_output=True)
        found=models(listing.stdout) if listing.returncode==0 else {}
        if not found:
            raise Unavailable("无法获取 Antigravity 订阅模型列表，请重新检测。")
        _live=found
        return dict(ready=True,version=version,error="",models=found,source="cli",checked_at=time.time())
    except (Unavailable,subprocess.TimeoutExpired,OSError) as exc:
        return dict(ready=False,version="",models=_live or {},source="cache" if _live else "offline",checked_at=time.time(),
                    error=str(exc) if isinstance(exc,Unavailable) else "无法确认 Antigravity 登录。")


def command(exe,folder,model,effort,planning=False,available=None):
    if available is None:
        available=_live if _live is not None else MODELS
    if effort not in available.get(model,[]):
        raise Unavailable("该评审模型或推理等级不在 Antigravity 允许列表中。")
    settings={"useG1Credits":False,"toolPermission":"strict","historySize":0}
    return [exe,"--input-format","stream-json","--output-format","stream-json",
            "--disable-slash-commands","--mode","plan","--model",model if effort=="default" else model+"-"+effort,
            "--settings",json.dumps(settings,separators=(",",":")),
            "--log-file",str(folder/"cli.log"),"--json-schema",str(ROOT/("plan.schema.json" if planning else "reply.schema.json"))]


def parse_response(code,out,err):
    result=None
    meta={}
    for line in out.splitlines():
        try:
            e=json.loads(line)
        except ValueError:
            continue
        if not isinstance(e,dict):
            continue
        if e.get("event") in ("init","system","session","start","assistant","result"):
            for source in (e,e.get("session"),e.get("message"),e.get("result")):
                reported(meta,source,combined=True)
        if e.get("event")=="result":
            result=e.get("result")
        if e.get("event")=="tool_call":
            raise Unavailable("检测到工具请求，已停止本轮。评审只允许文字讨论。")
    if not isinstance(result,dict) or result.get("status")!="SUCCESS" or code:
        details=(err+out[-4096:]).decode(errors="replace").lower()
        if any(t in details for t in ("quota","resource_exhausted","credits","exhausted","429","rate_limit")):
            raise Unavailable("Antigravity 订阅额度不足。请等待恢复，未使用额外点数或 API。")
        if any(t in details for t in ("model not","unknown model","not available","invalid model","not supported")):
            raise Unavailable("该模型在当前订阅中不可用，未自动替换。")
        raise Unavailable("Antigravity 没有返回完整评审。请确认登录、网络和模型权限。")
    payload=result.get("structured_output")
    text=json.dumps(payload,ensure_ascii=False) if isinstance(payload,dict) else result.get("response")
    if not isinstance(text,str) or not text.strip():
        raise Unavailable("Antigravity 返回了空意见。")
    usage=result.get("usage") or {}
    reported(meta,usage,combined=True)
    return text,dict(meta,input_tokens=int(usage.get("input_tokens") or 0),
                     output_tokens=int(usage.get("output_tokens") or 0),
                     cached_input_tokens=int(usage.get("cache_read_tokens") or 0))


def request(prompt,model,effort,cancel,timeout=None,planning=False,images=None):
    exe=binary()
    with ram_workspace() as folder:
        env=environment(folder)
        require_login(exe,env)
        if cancel.is_set():
            raise Unavailable("已取消评审。")
        args=command(exe,folder,model,effort,planning)
        if images:
            return native_vision(exe,folder,env,prompt,images,model,effort,cancel,planning,timeout)
        body=(json.dumps({"event":"user","message":{"content":prompt}},ensure_ascii=False)+"\n").encode()
        proc=subprocess.Popen(args,cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,creationflags=HIDDEN)
        end=None if timeout is None else time.monotonic()+timeout
        try:
            while True:
                if cancel.is_set():
                    raise Unavailable("本次评审已取消。")
                if end is not None and time.monotonic()>=end:
                    raise timed_out(timeout)
                try:
                    out,err=proc.communicate(body,timeout=.5)
                    break
                except subprocess.TimeoutExpired:
                    body=None
            return parse_response(proc.returncode,out,err)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
