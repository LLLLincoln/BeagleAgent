"""Responses API for explicitly confirmed grant-only organizations. No key persistence."""
import datetime
import http.client
import json
import re
import socket
import threading
from contextlib import contextmanager
from pathlib import Path
from decimal import Decimal
from codex_link import Unavailable

ROOT=Path(__file__).resolve().parent
# Standard short-context USD per million tokens, before cache adjustments.
# https://developers.openai.com/api/docs/models/  (2026-12-28)
RATES={"gpt-6.3-astra":(800,4000),"gpt-6.2-sol":(200,1000),"gpt-6-luna":(10,50)}
OUT=8192
SCALE=100_000_000  # integer hundredths of a microdollar
EXHAUSTED={"credit_balance_exhausted","insufficient_quota","billing_hard_limit_reached",
           "api_key_spend_limit_exceeded","project_spend_limit_exceeded","organization_spend_limit_exceeded",
           "usage_limit_reached"}
# Also used by the chat guard. A plausible token isn't proof of authentication.
SECRET=re.compile(r"sk-[a-zA-Z0-9_~+./-]{16,}={0,2}")
_PREFIX=re.compile(
    r"^(?:(?:Authorization:[ \t]*)?Bearer[ \t]+|(?:export[ \t]+|\$env:)?OPENAI_API_KEY[ \t]*=[ \t]*)",
    re.IGNORECASE)
_QUOTES={'"':'"',"'":"'","“":"”","‘":"’","`":"`"}


class KeyInputError(ValueError):
    """Only static messages are delivered to the browser."""
    field="grantKey"


def project_key(value):
    """Read one pasted credential, never execute text or extract from arbitrary snippets."""
    if not isinstance(value,str):
        raise KeyInputError("请粘贴完整的 OpenAI 项目密钥。")
    key=value.strip().strip("\ufeff\u200b").strip()
    if "\r" in key or "\n" in key or key.count("sk-proj-")>1:
        raise KeyInputError("请只粘贴单个完整密钥，不要粘贴多行配置或命令。")
    if len(key)>1024:
        raise KeyInputError("输入过长。请只复制项目密钥本身。")
    def unquote(text):
        if len(text)>1 and _QUOTES.get(text[0])==text[-1]:
            return text[1:-1].strip()
        return text
    key=unquote(_PREFIX.sub("",unquote(key),count=1).strip())
    if not key:
        raise KeyInputError("请粘贴完整的 OpenAI 项目密钥。")
    if key.startswith(("proj_","proj-")):
        raise KeyInputError("这是项目 ID。请在该项目的 API Keys 页面创建密钥，并复制完整值。")
    if key.startswith(("org-","org_")):
        raise KeyInputError("这是组织 ID。请在该组织的项目中创建 API Key。")
    if key.startswith("sk-admin-"):
        raise KeyInputError("请使用项目密钥，勿使用管理员密钥。")
    if key.startswith(("sk-ant-","sk-or-")) or not key.startswith("sk-"):
        raise KeyInputError("请复制 OpenAI 项目密钥原文（以 sk- 开头），不要填写名称、编号或网址。")
    if any(mark in key for mark in ("…","..","*","•","●","·")):
        raise KeyInputError("本机检测到遮挡符号。请复制创建弹窗里的完整密钥，列表的缩略值不能使用。")
    if len(key)<19:
        raise KeyInputError("本机检测到粘贴内容不完整。请从保存密钥的位置复制完整值，或重新创建。")
    if not SECRET.fullmatch(key):
        raise KeyInputError("密钥包含空格或其他无效字符。请用创建窗口的复制按钮重新复制完整密钥。")
    return key


def inspect_models(key):
    """User-initiated key check. Never send a prompt or expose response bodies."""
    conn=http.client.HTTPSConnection("api.openai.com",timeout=12)
    try:
        conn.request("GET","/v1/models",headers={"Authorization":"Bearer "+key,"Cache-Control":"no-store"})
        result=conn.getresponse()
        if result.status==401:
            raise KeyInputError("OpenAI 返回 401，未接受这把密钥。请核对是否复制完整、过期或已撤销。")
        if result.status==403:
            raise KeyInputError("OpenAI 返回 403，请检查密钥的 Models 读取权限和项目权限。此次无法判断生成权限。")
        if result.status==429:
            raise KeyInputError("OpenAI 返回 429，请稍后再查，并核对组织用量。")
        if result.status!=200:
            raise KeyInputError("OpenAI 暂未返回模型列表，稍后再试。")
        models={row["id"] for row in json.loads(result.read(4*1024*1024))["data"]}
        return dict(accepted=True,models=[model for model in RATES if model in models])
    except KeyInputError:
        raise
    except Exception:
        raise KeyInputError("未能读取 OpenAI 模型列表，请检查网络。此次没有发起生成。") from None
    finally:
        conn.close()


@contextmanager
def response_wait(conn,cancel):
    """After the request has been sent, only cancellation ends a healthy wait."""
    stream=conn.sock
    stream.settimeout(None)
    if cancel is None:
        yield
        return
    if cancel.is_set():
        raise Unavailable("已停止该次发言。")
    finished=threading.Event()
    def interrupt_read():
        while not finished.wait(.1):
            if cancel.is_set():
                try:
                    stream.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                return
    threading.Thread(target=interrupt_read,daemon=True).start()
    try:
        yield
    finally:
        finished.set()


def post(key,body,cancel):
    # No redirects, environment endpoints, telemetry, implicit retries or tool access.
    conn=http.client.HTTPSConnection("api.openai.com",timeout=12)
    try:
        conn.connect()
        if cancel.is_set():
            raise Unavailable("已停止该次发言。")
        conn.request("POST","/v1/responses",json.dumps(body,ensure_ascii=False).encode(),
            {"Authorization":"Bearer "+key,"Content-Type":"application/json","Cache-Control":"no-store"})
        with response_wait(conn,cancel):
            res=conn.getresponse()
            return res.status,json.loads(res.read(4*1024*1024))
    finally:
        conn.close()


def request_body(model,effort,prompt,planning):
    schema=json.loads((ROOT/("plan.schema.json" if planning else "reply.schema.json")).read_text("utf-8"))
    return dict(model=model,input=prompt,store=False,tools=[],max_output_tokens=OUT,
                reasoning={"effort":effort},service_tier="default",
                text={"format":{"type":"json_schema","name":"beagle_plan" if planning else "beagle_reply",
                                "strict":True,"schema":schema}})


def bound(model,inputs,outputs):
    # Reserve uncached tokens at the higher cache-write price. No long-context requests.
    i,o=RATES[model]
    return (inputs*i*5+3)//4 + outputs*o


def usage_of(data):
    usage=data["usage"]
    i,o=usage["input_tokens"],usage["output_tokens"]
    c=(usage.get("input_tokens_details") or {}).get("cached_tokens",0)
    if any(type(x) is not int or x<0 for x in (i,o,c)) or c>i or not i+o:
        raise ValueError
    return dict(input_tokens=i,output_tokens=o,cached_input_tokens=c)


def answer(data):
    if data.get("status")!="completed":
        raise ValueError
    parts=[part for item in data["output"] if item["type"]=="message" for part in item["content"]]
    if len(parts)!=1 or parts[0]["type"]!="output_text" or not isinstance(parts[0].get("text"),str):
        raise ValueError
    return parts[0]["text"]


class Grant:
    def __init__(self,transport=None,today=datetime.date.today):
        self.lock=threading.RLock()
        self.transport=transport
        self.today=today
        self.key=""
        self.reason=""
        self.until=None
        self.total=self.used=self.reserved=self.calls=0

    def check_key(self,params):
        if set(params)!={"secret"}:
            raise KeyInputError("请只提供一把待校验的项目密钥。")
        with self.lock:
            value=self.key if params["secret"]=="" else params["secret"]
        return inspect_models(project_key(value))

    def set(self,params):
        with self.lock:
            if self.reserved:
                raise ValueError("有 API 请求正在进行，请结束后再修改。")
            if params=={"clear":True}:
                self.key=""
                self.reason=""
                self.until=None
                self.total=self.used=self.calls=0
                return
            if params.get("grant_only") is not True:
                raise ValueError("未确认组织仅有赠送额度，保持订阅模式。")
            key=project_key(params.get("secret"))
            amount=params.get("amount")
            if not isinstance(amount,str) or not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?",amount) or not 0<Decimal(amount)<=200:
                raise ValueError("请输入本期实际可用赠额，最多 200 美元。")
            try:
                until=datetime.date.fromisoformat(params["until"])
                if not 1<=(until-self.today()).days<=32:
                    raise ValueError
            except (KeyError,ValueError,TypeError):
                raise ValueError("请选择未来 32 天内的本期到期日。") from None
            self.key=key
            self.total=int(Decimal(amount)*SCALE)
            self.used=self.calls=0
            self.until=until
            self.reason=""

    def _reason(self):
        if not self.key:
            return self.reason or "未设置密钥"
        if self.until<=self.today():
            return "本期已到期，请核对新赠额"
        if self.used>=self.total:
            return "已达到本期上限"
        return self.reason

    def status(self):
        with self.lock:
            reason=self._reason()
            return dict(configured=bool(self.key),active=not reason,reason=reason,calls=self.calls,
                        amount=self.total/SCALE,estimated=self.used/SCALE,reserved=self.reserved/SCALE,
                        until=self.until.isoformat() if self.until else "",models=list(RATES))

    def attempt(self,prompt,model,effort,cancel,planning=False):
        """Return (reply or None, public route label). Only definitive rejections may fall back."""
        if model not in RATES:
            return None,"subscription"
        body=request_body(model,effort,prompt,planning)
        size=len(json.dumps(body,ensure_ascii=False).encode())+2048
        reservation=bound(model,size,OUT)
        with self.lock:
            if self._reason():
                return None,"fallback" if self.key else "subscription"
            if size>200000 or self.total-self.used-self.reserved<reservation:
                return None,"budget"
            key=self.key
            self.reserved+=reservation
        spent=0
        try:
            if cancel.is_set():
                raise Unavailable("已取消。")
            spent=reservation
            status,result=post(key,body,cancel) if self.transport is None else self.transport(key,body)
            if status!=200:
                err=result.get("error") or {}
                code=err.get("code") or err.get("type")
                # No second submission on an ambiguous network failure or a refusal.
                if status in (400,401,402,403,404,429):
                    spent=0
                    if code in EXHAUSTED or status==402:
                        with self.lock:
                            self.reason="赠额或平台预算已用尽"
                        return None,"fallback"
                    if status==401:
                        with self.lock:
                            self.key=""
                            self.reason="密钥无效，已移除"
                        return None,"fallback"
                    if status==429:
                        return None,"rate"
                    if code in ("model_not_found","unsupported_model","unsupported_parameter","unsupported_value","permission_denied"):
                        return None,"unsupported"
                    raise Unavailable("OpenAI API 拒绝了本次请求。请核对模型和密钥权限。")
                raise ValueError
            usage=usage_of(result)
            from codex_link import reported
            reported(usage,result)
            spent=bound(model,usage["input_tokens"],usage["output_tokens"])
            with self.lock:
                self.calls+=1
                if spent>reservation:
                    self.reason="计量超出预留，请复核余额"
            if cancel.is_set():
                raise Unavailable("已停止该次发言。")
            try:
                text=answer(result)
            except (ValueError,KeyError,TypeError,AttributeError):
                raise Unavailable("API 未完成有效答复，未自动重复提交。") from None
            return (text,usage),"api"
        except Unavailable:
            raise
        except Exception:
            with self.lock:
                self.reason="上次请求状态不明，请核对赠额"
            raise Unavailable("API 请求状态不明，已暂停本轮，未重复调用。") from None
        finally:
            with self.lock:
                self.reserved-=reservation
                self.used+=spent
