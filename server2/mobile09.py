"""Pair one browser to one live conversation. No permissions or transcripts on disk."""
import hashlib
import json
import re
import secrets
import time

from lab import require
import collab
import portable08


INVITE_TTL=600
DEVICE_TTL=7*24*3600
EDGE=re.compile(r"https://[a-z0-9-]{3,100}\.trycloudflare\.com")
TOKEN=re.compile(r"[a-zA-Z0-9_-]{43}")
NONCE=re.compile(r"[a-f0-9]{32}")


def version(p):
    return digest(p["id"]+"."+p["ticket"]+"."+str(p["round"])).hex()[:32]


def digest(value):
    return hashlib.sha256(value.encode("ascii")).digest()


def valid(value,expected):
    return (expected and isinstance(value,str) and TOKEN.fullmatch(value)
            and secrets.compare_digest(digest(value),expected))


def fields(data,keys):
    return {key:data[key] for key in keys.split() if key in data}


class Gateway:
    def __init__(self,room,desktop,clock=time.monotonic):
        self.room=room
        self.desktop=desktop
        self.clock=clock
        self.origin=""
        self.devices={}
        self.edge=None
        self.problem=""

    def online(self,origin):
        require(EDGE.fullmatch(origin),"无法验证临时入口。")
        with self.room.lock:
            if origin!=self.origin:
                self.devices.clear()
            self.origin=origin
            self.problem=""

    def close(self):
        with self.room.lock:
            self.devices.clear()
            self.origin=""
            edge,self.edge=self.edge,None
            self.problem=""
        if edge:
            edge.close()

    def clean(self):
        for k,d in list(self.devices.items()):
            if d["until"]<=self.clock() or d["pid"] not in self.room.projects:
                del self.devices[k]

    def admin(self,m):
        """Only the local desktop bridge can reach the management interface."""
        require(isinstance(m,dict),"请核对连接参数。")
        action=m.get("action")
        if action=="stop":
            self.close()
            action="list"
        with self.room.lock:
            self.clean()
            link=""
            if action=="start":
                require(m.get("confirm") is True,"请确认启用临时 HTTPS 入口。")
                if not self.edge and not self.origin:
                    from server2.edge09 import QuickTunnel
                    self.problem=""
                    self.edge=QuickTunnel(self)
                    self.edge.run()
                action="list"
            if action=="issue":
                p=self.room.projects.get(m.get("id"))
                require(self.origin and p and p.get("kind") in ("group","research")
                        and m.get("confirm") is True,"请先选择群聊或科研课题，并确认配对。")
                for k,d in list(self.devices.items()):
                    if d["pid"]==p["id"] and d["invite"]:
                        del self.devices[k]
                require(len(self.devices)<12,"请先移除不用的设备。")
                slot=secrets.token_hex(12)
                key=secrets.token_urlsafe(32)
                self.devices[slot]=dict(pid=p["id"],invite=digest(key),cookie=None,receipts={},
                                        until=self.clock()+INVITE_TTL)
                link=self.origin+"/d/"+slot+"/#"+key
            elif action=="revoke":
                self.devices.pop(m.get("device"),None)
            else:
                require(action=="list","不支持的配对操作。")
            return dict(link=link,ready=bool(self.origin),starting=bool(self.edge and not self.origin),
                        problem=self.problem,devices=[
                        dict(device=k,title=self.room.projects[d["pid"]]["title"],
                             id=d["pid"],pending=bool(d["invite"]),ttl=max(0,int(d["until"]-self.clock())))
                        for k,d in self.devices.items()])

    def exchange(self,slot,m,cookie):
        """Do not accept a project ID from the mobile client, including on reads."""
        with self.room.lock:
            self.clean()
            d=self.devices.get(slot)
            if not self.origin or not d or self.room.stopping:
                raise PermissionError
            p=self.room.projects[d["pid"]]
            action=m.get("action")
            if action=="pair":
                if set(m)!={"action","code"} or not valid(m["code"],d["invite"]):
                    raise PermissionError
                new=secrets.token_urlsafe(32)
                d.update(invite=None,cookie=digest(new),until=self.clock()+DEVICE_TTL)
                return self.view(p),new
            if not valid(cookie,d["cookie"]):
                raise PermissionError
            if action=="image":
                require(set(m)=={"action","index","number"} and type(m["index"]) is int
                        and m["index"]>=len(p["messages"])-400,"未找到截图。")
                return self.room.image(d["pid"],m["index"],m["number"]),None
            if action=="leave":
                del self.devices[slot]
                return {"left":True},""
            if action=="read":
                require(set(m)<={"action","seen","limit"},"请核对操作。")
                n=m.get("limit",80)
                require(type(n) is int and 1<=n<=400,"请核对消息数量。")
                return self.view(p,n,m.get("seen")),None
            nonce=m.get("nonce")
            require(isinstance(nonce,str) and NONCE.fullmatch(nonce),"缺少请求编号。")
            stamp=digest(json.dumps(m,sort_keys=True,ensure_ascii=True))
            if nonce in d["receipts"]:
                require(stamp==d["receipts"][nonce],"请刷新后再提交。")
                return self.view(p),None
            self.change(p,m)
            d["receipts"][nonce]=stamp
            if len(d["receipts"])>256:
                del d["receipts"][next(iter(d["receipts"]))]
            return self.view(p),None

    def change(self,p,m):
        action=m["action"]
        allowed={"action","version","nonce","seq"}
        decision=action in ("lock","revise","approve","end")
        require(decision or action in ("say","interrupt","stop_turn","pause","resume"),"手机端不支持此操作。")
        require(version(p)==m.get("version") and type(m.get("seq")) is int,"本轮已更新，请重新查看。")
        if decision:
            allowed.add("confirm")
            require(m.get("confirm") is True and m["seq"]==p["seq"] and p.get("kind")=="research"
                    and not p["paused"] and not p["queue"] and not p.get("outbox"),
                    "请重新检查当前待审内容并确认。")
            if action=="approve":
                require(p["stage"]=="review" and p["proposal"] and
                        all(v["stance"]!="阻断" for v in p["votes"].values()),"此方案需先修订。")
        msg=dict(action=action,id=p["id"],ticket=p["ticket"],round=p["round"],seq=m["seq"])
        if action in ("say","interrupt","revise"):
            allowed.add("text")
            text=m.get("text")
            require(isinstance(text,str) and not portable08.SECRET.search(text),"请勿发送凭据或密钥。")
            msg["text"]=text
        if action in ("say","interrupt") and "images" in m:
            allowed.add("images")
            msg["images"]=m["images"]
        require(set(m)==allowed,"请核对操作参数。")
        if action in ("stop_turn","pause","interrupt"):
            require(p["queue"],"本轮发言已结束。")
        if action in ("stop_turn","interrupt"):
            require(p["stage"]=="chat","科研课题请暂停或退回修订。")
        if action in ("resume","lock","revise") or (
                action in ("say","interrupt") and not collab.control_command(p,m.get("text"))):
            self.check_route(p)
        self.room.perform(msg)

    def check_route(self,p):
        require(not self.room.grant.status().get("active") and not getattr(self.room.grant,"use_grant",False)
                and not any(c.get("engine")=="external" for c in [*p["team"].values(),*p.get("pool",{}).values()]),
                "此会话启用了外部计费渠道。请在电脑端确认或切换订阅。")

    def view(self,p,n=80,seen=None):
        result=fields(p,"title stage round seq mode kind paused lead")
        result["version"]=version(p)
        result["desktop"]=self.desktop()
        result["members"]=[]
        for k,c in p["team"].items():
            engine=c.get("engine","local")
            remote=engine not in ("local","external")
            info=self.room.info
            agy=c["model"].startswith(("gemini-","claude-"))
            provider=info.get("server2",{}).get(engine,{}) if remote else (
                {} if engine=="external" else info.get("agy",{}) if agy else info)
            shared=engine=="local" and not agy and info.get("shared_codex") is True
            meter=info.get("server2",{}).get("codex",{}) if shared else provider
            report=meter.get("quota") or {}
            group=("gemini" if c["model"].startswith("gemini-") else "3p") if (
                engine=="agy" or engine=="local" and agy) else ""
            windows=[fields(w,"minutes left reset group") for w in report.get("windows",[])
                     if not w.get("group") or w["group"]==group or
                     engine=="claude" and c["model"].startswith("claude-"+w["group"])]
            result["members"].append(dict(role=k,name=c["name"],server=remote,
                online=bool((remote or result["desktop"]) and provider.get("ready")),
                job=c["job"],model=c["model"],effort=c["effort"],
                quota=dict(windows=windows,checked=report.get("checked"),shared=shared)))
        result["jobs"]=[dict(role=j["role"],task=j["task"],running=j["id"] in self.room.active)
                        for j in p["queue"]]
        result["waiting"]=len(p.get("outbox",[]))
        result["total"]=len(p["messages"])
        result["blocked"]=bool(p["issue"])
        result["rev"]=digest(json.dumps(result)+str(n)).hex()[:32]
        if result["rev"]==seen:
            return {"unchanged":True}
        if p["kind"]=="research":
            result.update(fields(p,"topic scope brief proposal decision"))
            result["votes"]={k:fields(v,"stance text") for k,v in p["votes"].items()} if (
                    p["stage"] in ("review","revise","done")) else {}
        result["messages"]=[]
        for m in p["messages"][-n:]:
            item=fields(m,"role name label text at round model effort actual_model actual_effort engine vision_source")
            if m.get("images"):
                item["image_count"]=len(m["images"])
            result["messages"].append(item)
        return result
