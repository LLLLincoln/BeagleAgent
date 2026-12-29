"""Resident scheduler. Accessible only over a private Unix socket on Server2."""
import copy
import json
import os
import socketserver
import stat
import threading
import time

import agy_link
import codex_link
import collab
import credits
import drive
import team
from lab import require,unique
from server2 import keeper,worker
from server2.store07 import Journal,ServerDrive


def server_turn(engine,prompt,model,effort,cancel,planning=False,images=None):
    result=worker.dispatch(dict(op="turn",engine=engine,prompt=prompt,model=model,
                               effort=effort,planning=planning,**({"images":images} if images else {})),cancel)
    return result["text"],result["usage"]


class Windows:
    """A missing desktop never owns a server task or the server's event loop."""
    def __init__(self):
        self.lock=threading.RLock()
        self.peer=None
        self.last=0
        self.jobs={}
        self.direct_vision=False
        self.use_grant=False
        self.info={}
        self.open=""
        self.room=None

    def online(self):
        return self.peer is not None and time.monotonic()-self.last<15

    def detach(self):
        with self.lock:
            self.peer=None
            self.use_grant=False
            for job in self.jobs.values():
                job["done"].set()

    def poll(self,msg):
        with self.lock:
            if self.peer!=msg["peer"] and self.online():
                raise ValueError("另一个 Windows 工作台已连接。")
            if self.peer and not self.online():
                self.detach()
            self.peer=msg["peer"]
            self.last=time.monotonic()
            self.use_grant=msg.get("grant") is True
            self.direct_vision=msg.get("direct_vision") is True
            if "info" in msg:
                self.info=msg["info"]
            outgoing=[]
            for job in self.jobs.values():
                if not job["taken"] and not job["done"].is_set():
                    job["taken"]=True
                    outgoing.append(job["request"])
            open_page,self.open=self.open,""
            return dict(open=open_page,tasks=outgoing,live=list(self.jobs))

    def finish(self,msg):
        with self.lock:
            job=self.jobs.get(msg.get("id"))
            if self.online() and self.peer==msg["peer"] and job and not job["done"].is_set():
                job["result"]=msg["result"]
                job["done"].set()
        return {}

    def submit(self,kind,prompt,model,effort,cancel,planning,**scope):
        with self.lock:
            if not self.online():
                raise codex_link.Unavailable("Windows 已离线，请在上线后继续。")
            if scope.get("images") and model.startswith(("gemini-","claude-")) and not self.direct_vision:
                raise codex_link.Unavailable("Windows 版本过旧，已暂停。请重启 0.9.2 工作台后继续读图。")
            ident=unique()
            job=dict(done=threading.Event(),taken=False,request=dict(id=ident,kind=kind,prompt=prompt,
                     model=model,effort=effort,planning=planning,**scope))
            self.jobs[ident]=job
        try:
            # Liveness comes from desktop polls, independently of model latency.
            while not job["done"].wait(.15):
                if cancel.is_set():
                    raise codex_link.Unavailable("Windows 调用已取消。")
                if not self.online():
                    raise codex_link.Unavailable("Windows 已离线，未确认回复，请重连后再继续。")
            result=job.get("result")
            if not result and not self.online():
                raise codex_link.Unavailable("Windows 已断开，未确认回复，请重连后再继续。")
            if not result or result.get("error"):
                raise codex_link.Unavailable((result or {}).get("error") or
                    "Windows 发言未确认，已暂停以避免重复调用。请在重新连接后确认。")
            return result
        finally:
            with self.lock:
                self.jobs.pop(ident,None)

    def local(self,prompt,model,effort,cancel,planning=False,images=None):
        result=self.submit("local",prompt,model,effort,cancel,planning,**({"images":images} if images else {}))
        return result["raw"],result["usage"]

    def external(self,project,member,prompt,model,effort,cancel,planning=False):
        result=self.submit("external",prompt,model,effort,cancel,planning,project=project,member=member)
        return result["raw"],result["usage"]

    def attempt(self,prompt,model,effort,cancel,planning=False):
        if not self.online() or not self.use_grant or model not in credits.RATES:
            return None,"subscription"
        result=self.submit("grant",prompt,model,effort,cancel,planning)
        return result.get("reply"),result["channel"]

    def status(self):
        return {"configured":False,"active":False}

    def set(self,params):
        if params=={"clear":True}:
            self.detach()


class Hub:
    def __init__(self,folder,probe=None,turn=server_turn,release="0.7"):
        self.release=release
        self.desktop=Windows()
        self.probe_cli=probe or (lambda:worker.dispatch({"op":"probe"},threading.Event()))
        self.probing=False
        self.next_probe=time.monotonic()+codex_link.DISCOVERY_TTL
        self.born=time.monotonic()
        self.session=unique()
        self.room=r=team.Room(self.desktop.local,self.probe)
        r.defer_local=lambda:not self.desktop.online() or not self.desktop.info
        r.remote_runner=turn
        r.external_runner=self.desktop.external
        r.grant=self.desktop
        if release=="0.8":
            from server2.backup08 import Journal as BackupJournal
            from server2.rclone08 import RcloneDrive
            r.drive=RcloneDrive(r,folder)
        else:
            r.drive=ServerDrive(r,folder)
        path=folder/"workspace.sqlite3"
        require(not path.is_symlink(),"无效的归档路径。")
        db=keeper.connect(path,check_same_thread=False)
        r.archive=(BackupJournal if release=="0.8" else Journal)(r,db)
        r.archive.restore()
        self.notifications=None
        self.phone=None
        self.sample_quota=probe is None and release=="0.8"
        self.quota_in_flight=set()
        if release=="0.8":
            import mobile_review
            from server2.mobile09 import Gateway
            self.notifications=mobile_review.Notices(r)
            self.phone=Gateway(r,self.desktop.online)
        collab.add_server2(r.contacts,r.info)
        for key,label in (("pi","S2-PI"),("check","S2-Iris")):
            models=r.info["server2"].get("codex",{}).get("models",{})
            if "gpt-6.3-astra" in models and "s2_"+key not in r.contacts:
                r.contacts["s2_"+key]=dict(name=label,engine="codex",icon=key,job=collab.PRESETS[key][1],
                    prompt=collab.PRESETS[key][2],model="gpt-6.3-astra",effort=models["gpt-6.3-astra"][-1],
                    skill="none",context="thread",limit=0)
        r.archive.thread.start()
        self.local_online=False
        self.stop=threading.Event()
        threading.Thread(target=self.monitor,daemon=True).start()
        self.quotas()

    def quotas(self):
        if not self.sample_quota:
            return
        r=self.room
        def read(name,entry):
            try:
                report=worker.subscription(name)
                with r.lock:
                    if not self.stop.is_set() and r.info["server2"].get(name) is entry:
                        entry["quota"]=report
                        r.version=unique()
            finally:
                with r.lock:
                    self.quota_in_flight.discard(name)
        with r.lock:
            for name,entry in r.info["server2"].items():
                if entry.get("ready") and name not in self.quota_in_flight:
                    self.quota_in_flight.add(name)
                    threading.Thread(target=read,args=(name,entry),daemon=True).start()

    def probe(self):
        models={**worker.MODELS["codex"],**agy_link.MODELS}
        return dict(ready=False,version="",error="Windows 离线",models=models,agy=dict(ready=False),
                    server2=self.probe_cli())

    def presence(self,force=False):
        r=self.room
        with r.lock:
            online=self.desktop.online()
            if online==self.local_online and not force:
                return
            if not online:
                self.desktop.detach()
            self.local_online=online
            observed=self.desktop.info if online else {}
            if online:
                r.info["shared_codex"]=observed.get("shared_codex") is True
            r.info.update(ready=observed.get("ready") is True,version=observed.get("version",""),
                          quota=observed.get("quota",{}),
                          error=observed.get("error","" if online else "Windows 离线"),
                          source=observed.get("source","offline"),checked_at=observed.get("checked_at"),
                          external=observed.get("external",dict(ready=False,models={})),
                          agy=observed.get("agy",dict(ready=False,error="Windows 离线")))
            if "models" in observed:
                r.info["models"]=observed["models"]
            r.version=unique()
            r._schedule()

    def monitor(self):
        while not self.stop.wait(1):
            self.room.drive.expire()
            self.presence()
            if time.monotonic()>=self.next_probe:
                self.recheck()

    def recheck(self):
        with self.room.lock:
            if not self.probing:
                self.probing=True
                threading.Thread(target=self.refresh,daemon=True).start()

    def refresh(self):
        try:
            info=self.probe_cli()
            with self.room.lock:
                self.room.info["server2"]=info
                collab.add_server2(self.room.contacts,self.room.info)
                self.room.version=unique()
            self.quotas()
        finally:
            self.next_probe=time.monotonic()+codex_link.DISCOVERY_TTL
            self.probing=False

    def status(self):
        r=self.room
        with r.lock:
            return dict(release=self.release,service=self.session,uptime=int(time.monotonic()-self.born),
                        max_turn_seconds=None,
                        desktop=self.desktop.online(),archive=r.archive.info(),
                        drive=r.drive.view(),sessions=len(r.projects),
                        legacy=sum(p.get("storage")!="drive" for p in r.projects.values()),
                        active=len(r.active),agents={k:v["ready"] for k,v in r.info["server2"].items()})

    def handle(self,msg):
        op=msg.get("op")
        r=self.room
        if op=="phone":
            require(self.phone is not None,"请先更新 Server2。")
            return self.phone.admin(msg.get("params"))
        if op=="notify":
            require(self.release=="0.8","请更新服务。")
            return self.notifications.configure(msg.get("params"))
        if op=="status":
            return self.status()
        if self.release=="0.8":
            if op in ("begin","finish"):
                raise ValueError("请在 Server2 终端运行 Beagle --drive。")
            if op=="reload_drive":
                with r.lock:
                    require(not r.active and r.drive.state!="authorizing","请等当前任务结束后重试。")
                    r.drive.resume()
                    r.version=unique()
                    return r.drive.view()
            if op=="verify_cloud":
                return r.archive.readback(ident=msg.get("id"))
            if op=="export_drill":
                require(isinstance(msg.get("ids"),list) and len(msg["ids"])==2,"请选择本次测试会话。")
                return r.archive.readback(drill=msg["ids"])
        if op=="open":
            with self.desktop.lock:
                if self.desktop.online():
                    self.desktop.open="drive" if msg.get("drive") else "workspace"
                    return {"sent":True}
            return {"sent":False}
        if op=="poll":
            out=self.desktop.poll(msg)
            self.presence("info" in msg)
            return dict(out,service=self.session)
        if op=="result":
            return self.desktop.finish(msg)
        if op=="detach":
            if msg.get("peer")==self.desktop.peer:
                self.desktop.detach()
                self.presence()
            return {}
        if op=="begin":
            return r.drive.begin(msg["params"])
        if op=="finish":
            return r.drive.finish(msg)
        if op=="image":
            return r.image(msg["id"],msg["index"],msg["number"])
        if op=="room":
            result=r.snapshot(msg.get("id",""),msg.get("rev",""))
        elif op=="talk":
            m=msg["message"]
            if m.get("action")=="check":
                r.archive.changed.set()
                self.recheck()
                result=r.snapshot(m.get("id",""))
            else:
                result=r.perform(m)
        else:
            raise ValueError("操作不受支持。")
        if not result.get("unchanged"):
            result.update(release=self.release,resident=True,desktop=self.desktop.online(),service=self.session,
                            max_turn_seconds=None,
                            model_discovery=1,mobile_access=bool(self.phone),
                            notifications=self.notifications.view() if self.notifications else None)
        return result

    def close(self):
        self.stop.set()
        if self.phone:
            self.phone.close()
        if self.notifications:
            self.notifications.close()
        self.desktop.detach()
        self.room.close()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(80)
        while True:
            line=self.rfile.readline(1200001)
            if not line or not line.endswith(b"\n") or len(line)>1200000:
                return
            try:
                obj=json.loads(line)
                result={"result":self.server.hub.handle(obj)}
                out=keeper.dump(result)
            except ValueError as exc:
                # Never echo malformed input, credentials, or a provider response.
                reason=str(exc)
                if not reason or not any("\u4e00"<=x<="\u9fff" for x in reason) or len(reason)>220:
                    reason="请核对操作参数。"
                out=keeper.dump(dict(error=reason))
            except Exception:
                out=keeper.dump(dict(error="Server2 操作未完成，请核对服务状态。"))
            self.wfile.write(out.encode()+b"\n")


def serve(path,release="0.7"):
    import fcntl
    import signal
    class Service(socketserver.ThreadingUnixStreamServer):
        daemon_threads=True
        def handle_error(self,*args):
            pass
    with (path.parent/"writer.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if os.path.lexists(path):
            require(stat.S_ISSOCK(path.lstat().st_mode),"无效的套接字。")
            path.unlink()
        hub=Hub(path.parent,release=release)
        try:
            with Service(str(path),Handler) as service:
                path.chmod(0o600)
                service.hub=hub
                signal.signal(signal.SIGTERM,lambda *_:threading.Thread(target=service.shutdown,daemon=True).start())
                service.serve_forever(.3)
        finally:
            hub.close()
            path.unlink(missing_ok=True)
