"""Single-use Antigravity ACP session. Native inline images, subscription only."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time

import codex_link
import images09

Unavailable=codex_link.Unavailable
SETTINGS={"useG1Credits":False,"toolPermission":"strict","historySize":0,"agentMode":"plan",
    "permissions":{"deny":["command(*)","write_file(*)","read_file(*)","read_url(*)","execute_url(*)","mcp(*)"]}}
FAILED="Antigravity 未完成原图输入，已暂停。未转述或切换到 API。"
DENIED="图片讨论只允许模型直接读图，已拒绝工具调用并暂停。"
LOGIN="Antigravity 的原图会话没有可用的订阅登录。请在对应设备检查 agy login --status。"
MISMATCH="Antigravity 未确认所选模型、思考等级与只读模式，未发送截图。"


def blocks(prompt,images,planning):
    parts=[]
    for url in images09.validate(images):
        header,data=url.split(",",1)
        parts.append(dict(type="image",mimeType=header[5:-7],data=data))
    schema=(codex_link.ROOT/("plan.schema.json" if planning else "reply.schema.json")).read_text(encoding="utf-8")
    return [*parts,dict(type="text",text=prompt+"\n请直接读取本条消息的图片，禁止使用工具。"
                       "只输出一份符合以下 schema 的 JSON，不要用 Markdown 包裹。\n"+schema)]


def choose(call,session,model,effort):
    options=session.get("configOptions") or []
    requested={"model":model,"mode":"plan"}
    if effort!="default":
        requested["thought_level"]=effort
    for key in ("model","thought_level","mode"):
        if key not in requested:
            continue
        value=requested[key]
        row=next((x for x in options if x.get("id")==key),{})
        if row.get("currentValue")==value:
            continue
        if not any(x.get("value")==value for x in row.get("options",[])):
            raise Unavailable(MISMATCH)
        answer=call("session/set_config_option",sessionId=session["sessionId"],configId=key,value=value)
        options=answer.get("configOptions") or []
    actual={x["id"]:x.get("currentValue") for x in options}
    if any(actual.get(k)!=v for k,v in requested.items()):
        raise Unavailable(MISMATCH)
    return actual


def protocol(send,read,folder,prompt,images,model,effort,planning,cancel):
    sid=None
    request_id=0
    texts=[]
    total=0

    def call(method,**params):
        nonlocal request_id,total
        if cancel.is_set():
            raise Unavailable("已取消读图。")
        request_id+=1
        send(dict(jsonrpc="2.0",id=request_id,method=method,params=params))
        while not cancel.is_set():
            line=read()
            total+=len(line)
            if not line.endswith(b"\n") or total>16*1024*1024:
                raise Unavailable(FAILED)
            msg=json.loads(line)
            if "method" in msg:
                if "id" in msg:
                    send(dict(jsonrpc="2.0",id=msg["id"],error=dict(code=-32601,message="Not supported")))
                    raise Unavailable(DENIED)
                data=msg.get("params") or {}
                if msg["method"]!="session/update" or not sid or data.get("sessionId")!=sid:
                    continue
                update=data.get("update") or {}
                kind=update.get("sessionUpdate")
                if kind in ("tool_call","tool_call_update"):
                    raise Unavailable(DENIED)
                if kind=="agent_message_chunk" and method=="session/prompt":
                    part=update.get("content") or {}
                    if part.get("type")=="text":
                        texts.append(part["text"])
                continue
            if msg.get("id")!=request_id:
                continue
            if "error" in msg:
                err=msg["error"]
                if err.get("code")==-32000:
                    raise Unavailable(LOGIN)
                if any(k in str(err).lower() for k in ("quota","429","credits","resource_exhausted")):
                    raise Unavailable("Antigravity 订阅用量受限，已暂停，未启用额外点数。")
                raise Unavailable(FAILED)
            return msg["result"]
        raise Unavailable("已取消读图。")

    init=call("initialize",protocolVersion=1,clientCapabilities={})
    if init.get("agentCapabilities",{}).get("promptCapabilities",{}).get("image") is not True:
        raise Unavailable("当前 agy 未声明支持图片，请更新后继续。")
    session=call("session/new",cwd=str(folder),mcpServers=[])
    sid=session["sessionId"]
    config=choose(call,session,model,effort)
    result=call("session/prompt",sessionId=sid,prompt=blocks(prompt,images,planning))
    if result.get("stopReason")!="end_turn" or not texts:
        raise Unavailable(FAILED)
    answer="".join(texts).strip()
    if answer.startswith(("```json\n","```\n")) and answer.endswith("```"):
        answer=answer.split("\n",1)[1][:-3].strip()
    u=result.get("usage") or {}
    usage=dict(input_tokens=int(u.get("inputTokens") or 0),output_tokens=int(u.get("outputTokens") or 0),
               cached_input_tokens=int(u.get("cachedReadTokens") or 0),vision_source="native")
    codex_link.reported(usage,dict(model=config["model"],effort=config.get("thought_level")))
    return answer,usage


def native_vision(exe,folder,env,prompt,images,model,effort,cancel,planning=False,timeout=None):
    """folder is a private RAM workspace. Never start OAuth or accept API credentials."""
    if cancel.is_set():
        raise Unavailable("已取消读图。")
    if Path(env["HOME"])!=folder/"home" or any(k.upper().startswith(("GOOGLE_","GEMINI_","ANTHROPIC_","OPENAI_")) for k in env):
        raise Unavailable("无法验证独立订阅环境，未发送图片。")
    loc=folder/"home"/".gemini"/"antigravity-cli"
    loc.mkdir(parents=True,exist_ok=True)
    (loc/"settings.json").write_text(json.dumps(SETTINGS),encoding="utf-8")
    args=[exe,"acp","--stdio","--disable-telemetry","--include-default-customizations=false",
          "--log-file",str(folder/"runtime.log"),"--process-per-session"]
    stopped=threading.Event()
    expired=threading.Event()
    with subprocess.Popen(args,cwd=codex_link.ROOT if os.name=="nt" else folder,env=env,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=codex_link.HIDDEN) as proc:
        deadline=None if timeout is None else time.monotonic()+timeout
        def watch():
            while not stopped.wait(.2):
                if cancel.is_set() or (deadline is not None and time.monotonic()>deadline):
                    if not cancel.is_set():
                        expired.set()
                    if proc.poll() is None:
                        proc.terminate()
                    return
        def send(msg):
            proc.stdin.write((json.dumps(msg,ensure_ascii=False,separators=(",",":"))+"\n").encode())
            proc.stdin.flush()
        watchdog=threading.Thread(target=watch,daemon=True)
        watchdog.start()
        try:
            return protocol(send,lambda:proc.stdout.readline(2*1024*1024),folder,prompt,images,model,effort,planning,cancel)
        except (Unavailable,OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            if cancel.is_set():
                raise Unavailable("已取消读图。") from None
            if expired.is_set():
                raise codex_link.timed_out(timeout) from None
            if isinstance(exc,Unavailable):
                raise
            raise Unavailable(FAILED) from None
        finally:
            stopped.set()
            watchdog.join(timeout=1)
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
