"""Opt-in OpenAI-compatible connections. Credentials stay in this process."""
import http.client
import json
import re
import secrets
import threading
from contextlib import nullcontext
from urllib.parse import urlsplit

import credits
from codex_link import ROOT,Unavailable,reported
from lab import require


def safe_id(value,secret):
    return (isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,119}",value)
            and not credits.SECRET.search(value) and not (secret and secret in value))


class Providers:
    def __init__(self):
        self.lock=threading.RLock()
        self.providers={}
        self.grants={}

    def public(self):
        with self.lock:
            return dict(ready=bool(self.providers),labels={k:p["label"] for k,p in self.providers.items()},
                        models={"ext:"+k+":"+model:["default"] for k,p in self.providers.items() for model in p["models"]})

    def configure(self,params):
        if params.get("action")=="disconnect":
            with self.lock:
                key=params.get("key")
                require(key in self.providers,"该服务已断开。")
                del self.providers[key]
                self.grants={slot:m for slot,m in self.grants.items() if m.split(":")[1]!=key}
            return
        require(params.get("action")=="connect" and params.get("confirmed") is True,"请确认服务地址和费用。")
        require(all(isinstance(params.get(k,""),str) for k in ("label","secret","url")),"配置无效。")
        label=params.get("label","").strip()
        secret=params.get("secret","").strip()
        url=params.get("url","").strip().rstrip("/")
        require(re.fullmatch(r"[\w.\-· ]{1,32}",label) and not credits.SECRET.search(label)
                and not (secret and secret in label),"请使用简短的服务名称。")
        require(not secret or re.fullmatch(r"[!-~]{1,600}",secret),"请检查密钥格式。")
        try:
            dest=urlsplit(url)
            host,port=dest.hostname,dest.port
        except ValueError:
            raise ValueError("无效的服务地址。") from None
        local=host in ("127.0.0.1","localhost","::1")
        require(host and (dest.scheme=="https" or (local and dest.scheme=="http" and port))
                and not dest.query and not dest.fragment and dest.username is None
                and (not local or port not in (8794,8795)) and re.fullmatch(r"[/A-Za-z0-9._~-]{0,180}",dest.path)
                and re.fullmatch(r"[\w.:-]{1,253}",host) and ".." not in dest.path,
                "请填 HTTPS 接口根地址，不含密钥或查询参数。本机回环地址可使用 HTTP。")
        row=dict(url=dest,secret=secret,label=label)
        try:
            data=self._request(row,"/models")
            models=list(dict.fromkeys(v["id"] for v in data["data"] if isinstance(v,dict) and safe_id(v.get("id"),secret)))
        except Exception:
            raise ValueError("无法读取 /models。请核对地址、权限和密钥。没有发送对话。") from None
        require(models,"该服务没有返回可识别的模型。")
        row["models"]=models[:160]
        with self.lock:
            require(len(self.providers)<8 and not any(x["label"]==label for x in self.providers.values()),"服务名称重复或数量已达上限。")
            self.providers[secrets.token_hex(6)]=row

    @staticmethod
    def _request(row,suffix,payload=None,cancel=None):
        dest=row["url"]
        kind=http.client.HTTPSConnection if dest.scheme=="https" else http.client.HTTPConnection
        conn=kind(dest.hostname,dest.port,timeout=18)
        try:
            headers={"Content-Type":"application/json","Accept":"application/json"}
            if row["secret"]:
                headers["Authorization"]="Bearer "+row["secret"]
            if cancel is not None and cancel.is_set():
                raise Unavailable("已停止该次发言。")
            conn.request("POST" if payload is not None else "GET",dest.path+suffix,
                         json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None,headers)
            with credits.response_wait(conn,cancel) if payload is not None else nullcontext():
                reply=conn.getresponse()
                if reply.status!=200:
                    raise ValueError
                return json.loads(reply.read(2*1024*1024))
        finally:
            conn.close()

    def before(self,msg):
        if msg.get("action")=="set_model" and msg.get("engine")=="external":
            require(msg.get("external_confirmed") is True and msg.get("model") in self.public()["models"],
                    "请确认将本会话所需背景交给所选服务。")

    def after(self,msg,response):
        if msg.get("action")!="set_model":
            return
        with self.lock:
            slot=(msg["id"],msg["member"])
            self.grants.pop(slot,None)
            if msg.get("engine")=="external" and response["project"]["team"][msg["member"]]["model"]==msg["model"]:
                self.grants[slot]=msg["model"]

    def turn(self,project,member,prompt,model,effort,cancel,planning=False):
        with self.lock:
            if effort!="default" or self.grants.get((project,member))!=model:
                raise Unavailable("请在该会话的成员卡中重新确认自定义服务。")
            _,key,ident=model.split(":",2)
            row=self.providers.get(key)
            if not row or ident not in row["models"]:
                raise Unavailable("自定义服务已断开。未切换模型。")
        schema=(ROOT/("plan.schema.json" if planning else "reply.schema.json")).read_text("utf-8")
        body=dict(model=ident,messages=[dict(role="system",content="只做文字讨论，不执行任何命令。按此 JSON Schema 直接输出对象。\n"+schema),
                                      dict(role="user",content=prompt)],stream=False)
        try:
            if cancel.is_set() or credits.SECRET.search(prompt):
                raise ValueError
            data=self._request(row,"/chat/completions",body,cancel=cancel)
            message=data["choices"][0]["message"]
            text=message["content"].strip()
            if (cancel.is_set() or not text or len(text)>24000 or message.get("tool_calls") or message.get("function_call")
                    or credits.SECRET.search(text) or (row["secret"] and row["secret"] in text)):
                raise ValueError
            if not planning and not text.startswith("{"):
                text=json.dumps(dict(text=text,stance="讨论"),ensure_ascii=False)
            raw=data.get("usage") or {}
            usage=dict(input_tokens=int(raw.get("prompt_tokens",0)),output_tokens=int(raw.get("completion_tokens",0)),
                       cached_input_tokens=int((raw.get("prompt_tokens_details") or {}).get("cached_tokens",0)))
            reported(usage,{"effort":data.get("reasoning_effort") or data.get("effort")})
            if safe_id(data.get("model"),row["secret"]):
                usage["actual_model"]=data["model"]
            return text,usage
        except Exception:
            raise Unavailable("自定义模型未返回有效答复。已暂停，未重试或改用其他服务。") from None

    def close(self):
        with self.lock:
            self.providers.clear()
            self.grants.clear()
