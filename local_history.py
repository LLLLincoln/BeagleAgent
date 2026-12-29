"""Read-only, user-initiated selection of local Codex conversations.

No prompt, tool result, session file, or workspace path is sent to the server
by these endpoints. The UI posts only the reviewed text in a separate action.
"""
import json
import os
from pathlib import Path
import re

import credits
from lab import require


ROOT=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
IDENT=re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
FILE=re.compile(r"rollout-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d-([a-f0-9-]{36})\.jsonl")
SENSITIVE=re.compile(r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY|(?:client_secret|refresh_token|access_token|api[_-]?key|password|密码|密钥)[\"']?\s*[:=：]\s*[\"']?\S{6,}|Bearer\s+\S{12,}|AIza[\w-]{30,}|ya29\.\S{12,}|gh[pousr]_[\w]{20,})")


def records(file):
    with file.open("rb") as stream:
        while True:
            line=stream.readline(2048*1024+1)
            if not line:
                break
            if len(line)>2048*1024:
                while line and not line.endswith(b"\n"):
                    line=stream.readline(65536)
                continue
            try:
                entry=json.loads(line)
                if isinstance(entry,dict):
                    yield entry
            except (ValueError,UnicodeError,RecursionError):
                continue


def matching(root,target=""):
    # Enumerate only native dated session paths, never a client-provided path.
    base=root.resolve()
    for name in ("sessions","archived_sessions"):
        folder=base/name
        if not folder.is_dir() or folder.resolve()!=folder:
            continue
        suffix="*"+target+".jsonl" if target else "*.jsonl"
        pattern="rollout-"+suffix
        if name=="sessions":
            pattern="[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]/"+pattern
        for file in sorted(folder.glob(pattern),reverse=True):
            match=FILE.fullmatch(file.name)
            if match and IDENT.fullmatch(match[1]) and file.resolve()==file and file.is_file():
                yield match[1],file


def metadata(file,ident):
    # Only the native header, never the messages, is needed for selection.
    with file.open("rb") as source:
        data=json.loads(source.readline(1024*1024))
    body=data["payload"]
    require(data["type"]=="session_meta" and body["id"]==ident,"记录头不匹配。")
    directory=str(body.get("cwd") or "未标注项目").removeprefix("\\\\?\\")
    return directory[:512],file.name[8:18]


def titles(root):
    index=root.resolve()/"session_index.jsonl"
    names={}
    if index.is_file() and index.resolve()==index:
        for row in records(index):
            value=row.get("thread_name")
            if isinstance(value,str) and isinstance(row.get("id"),str):
                names[row["id"]]=redact(value[:140])
    return names


def redact(text):
    return "\n".join("[已隐藏可能的凭据]" if SENSITIVE.search(line) or credits.SECRET.search(line)
                     else line for line in text.splitlines())


def public_text(data):
    payload=data.get("payload")
    if not isinstance(payload,dict):
        return
    if data.get("type")=="event_msg":
        role={"user_message":"用户","agent_message":"Codex"}.get(payload.get("type"))
        text=payload.get("message")
        if role and isinstance(text,str) and text.strip():
            # Explicitly exclude uploaded image data and automatic context wrappers.
            if text.lstrip().startswith(("<environment_context>","<permissions instructions>","<app-context>",
                    "# AGENTS.md instructions","<turn_aborted>","<in-app-browser-context")):
                return
            text=re.sub(r"data:[^\s,]+;base64,[A-Za-z0-9+/=]+","[省略附件]",text)
            return role+" · "+redact(text.strip())


def handle(msg,root=ROOT):
    try:
        if msg=={"action":"list"}:
            names=titles(root)
            rows=[]
            for ident,file in matching(root):
                try:
                    project,date=metadata(file,ident)
                except (OSError,KeyError,ValueError,TypeError,AttributeError):
                    continue
                rows.append(dict(id=ident,project=project,date=date,title=names.get(ident) or "Codex · "+date+" · "+ident[:8]))
            return dict(items=rows)
        ident=msg.get("id")
        require(set(msg)=={"action","id"} and msg.get("action")=="preview" and
                isinstance(ident,str) and IDENT.fullmatch(ident),"请从本机列表选择聊天。")
        for key,file in matching(root,ident):
            if key!=ident:
                continue
            metadata(file,ident)
            entries=[]
            n=0
            for row in records(file):
                part=public_text(row)
                if part:
                    n+=len(part)+2
                    entries.append(part)
                    if n>240000:
                        entries=["\n\n".join(entries)[-120000:]]
            require(entries,"未找到可导入的公开对话。工具输出、推理和附件不会导入。")
            return dict(text="\n\n".join(entries)[-120000:],truncated=n>120002)
        raise ValueError("未找到这条本机记录，请刷新后再试。")
    except (OSError,TypeError,KeyError,UnicodeError,json.JSONDecodeError):
        raise ValueError("本机 Codex 历史暂不可读，未发送至服务器。") from None
