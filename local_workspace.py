"""Server-independent workbench. All mutable state and credentials stay in RAM."""
import copy
import json
from pathlib import Path
import re
import threading

import agy_link
import codex_link
import collab
import custom08
from desktop_quota import share_codex,paired_meter
import drive
import mobile_review
import quota09
import portable08 as fmt
import team
from lab import require, unique
from server2 import drive_login07 as device, rclone08

DEVICES="Device_Sessions"
NAME=re.compile(r"([0-9a-f]{16})_([0-9]{20})_([0-9a-f]{64})\.json")


def read_devices(names,read):
    """Each new local session has exactly one writer. A new PC gets a new ID."""
    latest={}
    seen=set()
    for name in names:
        match=NAME.fullmatch(name)
        fmt.check(match,"设备会话目录中有未知文件")
        ident,seq,checksum=match.groups()
        fmt.check((ident,seq) not in seen,"同一会话存在两个版本，已停止恢复")
        seen.add((ident,seq))
        if ident not in latest or seq>latest[ident][0]:
            latest[ident]=(seq,checksum,name)
    result={}
    for ident,(seq,checksum,name) in latest.items():
        data=read(name,drive.LIMIT)
        fmt.check(fmt.digest(data)==checksum,"设备会话校验失败")
        p=json.loads(data)
        fmt.check(p["id"]==ident and p["seq"]==int(seq) and fmt.public_project(p)==p)
        result[ident]=p
    return result


def archive_docs(source):
    index=fmt.open_archive(source)
    return fmt.recover(index,source.read,text_only=True)[0]


def read_folder(path):
    require(isinstance(path,str) and path and not path.startswith(("\\\\","//")) and
            Path(path).is_absolute(),"请选择已下载的本机 BeagleAgent 备份根目录。")
    source=fmt.Directory(path)
    docs={}
    if source.path("Workspace").is_dir():
        docs=archive_docs(source)
    if source.path(DEVICES).is_dir():
        more=read_devices(source.names(DEVICES),lambda n,s:source.read(DEVICES+"/"+n,s))
        fmt.check(not docs.keys() & more.keys())
        docs.update(more)
    fmt.check(docs,"未找到可读取的 0.8 备份。请检查根目录。")
    return docs


class DeviceStore:
    """Read the server's published view only. The PC never claims a server epoch."""
    def __init__(self,credentials,token,create):
        self.root=rclone08.Client("",credentials,token,create=create)
        self.folder=self.root.folder
        self.writer=None
        self.create=create

    def restore(self):
        items=self.root._list(self.folder)
        docs=archive_docs(self.root) if "Workspace" in items else {}
        if DEVICES in items:
            folder=self.root._folder(self.folder,DEVICES,False)
            rows=self.root._list(folder)
            more=read_devices(rows,lambda n,s:self.root._read(rows[n],s))
            fmt.check(not docs.keys() & more.keys())
            docs.update(more)
        fmt.check(docs or self.create,"未找到已发布的备份，请核对账号或首次创建独立空间。")
        return docs

    def write(self,name,data):
        fmt.check(NAME.fullmatch(name) and len(data)<=drive.LIMIT)
        # Recheck ownership, privacy and folder identity before every upload.
        folder=self.root._dir(DEVICES,True)
        if self.writer is None:
            self.writer=DeviceWriter(self.root,folder)
        fmt.check(self.writer.folder==folder)
        rows=self.root._list(folder,name)
        if name not in rows:
            self.writer.put(name,data)
            rows=self.root._list(folder,name)
        return self.root._read(rows[name],len(data))


class DeviceWriter(drive.Client):
    def __init__(self,root,folder):
        self.root=root
        self.folder=folder

    def _access(self):
        return self.root._access()

    def _find(self,parent,name,mime):
        # A retry can only read an existing object, never PATCH it.
        fmt.check(super()._find(parent,name,mime) is None,"文件已存在，等待重新校验")


def connect_store(credentials,method,create,show):
    token=device.authorize(credentials,show=show) if method=="device" else drive.authorize(credentials)
    return DeviceStore(credentials,token,create)


class PersonalDrive(drive.Drive):
    def __init__(self,room):
        super().__init__(room)
        self.challenge=""
        self.saved={}
        self.wake=threading.Event()
        self.running=False

    def view(self):
        return dict(super().view(),available=True,node="Windows",transport="memory",challenge=self.challenge,
                    count=len(self.saved)+len(self.room.recovered),verified=dict(self.saved),
                    recovered=len(self.room.recovered))

    def connect(self,params):
        with self.room.lock:
            require(not self.room.stopping and self.state!="authorizing","正在连接，请稍候。")
            if params.get("action")=="retry":
                require(self.client and self.pending,"没有待重试的备份。")
                self.wake.set()
                return self.view()
            if params.get("action")=="restore":
                try:
                    self.room.add_readonly(read_folder(params.get("path")))
                except (OSError,KeyError,ValueError,TypeError,AttributeError,RecursionError):
                    raise ValueError("请检查备份根目录、索引和文件校验值。没有导入或上传记录。") from None
                return self.view()
            require(not self.client,"已连接 Drive。更换账号前请先退出本机工作台。")
            form=dict(params)
            method=form.pop("method","device")
            create=form.pop("create",False)
            require(method in ("device","desktop") and type(create) is bool,"请选择授权方式。")
            credentials=drive.desktop_client(form)
            self.state="authorizing"
            self.problem=self.challenge=""
            self.room.version=unique()
            threading.Thread(target=self._authorize,args=(credentials,method,create),daemon=True).start()
            return self.view()

    def _authorize(self,credentials,method,create):
        def show(line):
            if line.startswith("手机打开 "):
                with self.room.lock:
                    self.challenge=line
                    self.room.version=unique()
        try:
            client=connect_store(credentials,method,create,show)
            with self.room.lock:
                self.challenge=""
                self.room.version=unique()
            docs=client.restore()
            with self.room.lock:
                if self.room.stopping:
                    return
                self.room.add_readonly(docs)
                self.client=client
                self.folder=client.folder
                self.state="ready"
                self.room.version=unique()
        except Exception as error:
            with self.room.lock:
                self.challenge=""
                self.state="error"
                self.problem=str(error) if type(error) in (drive.DriveError,fmt.Invalid) else "授权或备份读取失败，请核对账号、客户端类型和网络。"
                self.room.version=unique()

    def assign(self,p):
        require(self.state!="authorizing","请先完成 Drive 授权，避免误建仅内存会话。")
        p["storage"]="drive" if self.client else "memory"

    def track(self,p):
        if not p or p.get("storage")!="drive" or p["id"] in self.room.recovered:
            return
        self.pending[p["id"]]=copy.deepcopy(p)
        if not self.running:
            self.running=True
            threading.Thread(target=self._flush,daemon=True).start()

    def _flush(self):
        while True:
            with self.room.lock:
                if self.room.stopping or not self.pending:
                    self.running=False
                    return
                ident=next(iter(self.pending))
                p=self.pending[ident]
                client=self.client
            try:
                data=fmt.encode(fmt.public_project(p))
                name=f"{ident}_{p['seq']:020d}_{fmt.digest(data)}.json"
                fmt.check(client.write(name,data)==data)
            except Exception:
                with self.room.lock:
                    self.problem="备份未校验，仍在内存中。请检查网络、敏感字段和空间，保留工作台。"
                    self.room.version=unique()
                    if self.pending.get(ident) is p:
                        self.pending[ident]=self.pending.pop(ident)
                self.wake.wait(15)
                self.wake.clear()
                continue
            with self.room.lock:
                self.saved[ident]=p["seq"]
                if self.pending.get(ident) is p:
                    del self.pending[ident]
                self.committed+=1
                self.problem=""
                self.room.version=unique()


def probe_local():
    info=codex_link.probe()
    info["shared_codex"]=share_codex()
    info["agy"]=agy_link.probe()
    info["models"].update(info["agy"].get("models",{}))
    return info


class Standalone(team.Room):
    def __init__(self,probe=probe_local,refresh=True):
        self.custom=custom08.Providers()
        self.recovered={}
        self.closed=threading.Event()
        def inventory():
            return dict(probe(),server2={},external=self.custom.public())
        super().__init__(probe=inventory)
        self.drive=PersonalDrive(self)
        self.notifications=mobile_review.Notices(self)
        self.external_runner=self.custom.turn
        self._seed()
        if refresh:
            self._quota()
            threading.Thread(target=self._refresh,daemon=True).start()

    def _quota(self):
        source=self.info
        self.quota_source=source
        def update(name,report):
            with self.lock:
                if not self.closed.is_set() and self.quota_source is source:
                    self.info=quota09.add(self.info,name,report)
                    self.version=unique()
        quota09.local_reports(source,update)
        if source.get("shared_codex"):
            threading.Thread(target=lambda:update("codex",paired_meter()),daemon=True).start()

    def _refresh(self):
        while not self.closed.wait(codex_link.DISCOVERY_TTL):
            try:
                self.perform(dict(action="check"))
            except Exception:
                continue

    def _seed(self):
        if self.contacts:
            return
        models=self.info["models"]
        cards=team.default_team(models)
        if not cards:
            engine="local"
            if not models:
                models=self.info["external"]["models"]
                engine="external"
            if not models:
                return
            first=next(iter(models))
            cards={k:dict(model=first,engine=engine,effort=models[first][-1])
                   for k in ("pi","dev","critic","check")}
        self.contacts=collab.defaults(cards)
        self.directory_version=unique()

    def notify(self,params):
        return self.notifications.configure(params)

    def provider(self,params):
        with self.lock:
            require(not self.active,"请等待当前发言结束。")
        self.custom.configure(params)
        with self.lock:
            self.info=dict(self.info,external=self.custom.public())
            self._seed()
            self.version=unique()
            return self.info["external"]

    def restore_archive(self,source):
        self.add_readonly(archive_docs(source))

    def add_readonly(self,docs):
        checked={}
        with self.lock:
            for ident,item in docs.items():
                p=fmt.public_project(item)
                fmt.check(p["id"]==ident and ident not in self.projects and p["team"] and
                          isinstance(p["title"],str) and p["stage"] in team.STAGES and
                          p.get("lead","pi") in p["team"] and type(p["seq"]) is int
                          and p.get("mode") in collab.MODES and type(p["round"]) is int
                          and (p["kind"]!="direct" or (len(p["team"])==1 and p["mode"]=="direct")))
                for k,c in p["team"].items():
                    fmt.check(re.fullmatch(r"[A-Za-z0-9_-]{1,64}",k) and k not in
                              ("__proto__","constructor","prototype","home","brief","chat","review","me","system")
                              and c.get("icon") in collab.PRESETS and c.get("skill") in collab.SKILLS
                              and c.get("context") in ("thread","turn")
                              and all(isinstance(c.get(f),str) for f in ("name","job","model","effort","prompt")))
                p.update(recovered=True,storage="recovered",ticket=unique(),queue=[],outbox=[],
                         paused=False,issue="")
                checked[ident]=p
            self.recovered.update(checked)
            self.version=unique()

    def snapshot(self,pid="",seen=""):
        with self.lock:
            if seen==self.version and pid in self.recovered:
                return {"unchanged":True}
            view=super().snapshot(pid,seen)
            if "rev" not in view:
                return view
            view.update(standalone=True,model_discovery=1,release="0.9",local_history=True,
                        notifications=self.notifications.view())
            if pid in self.recovered:
                view["project"]=team.images09.project_view(copy.deepcopy(self.recovered[pid]))
            for p in self.recovered.values():
                view["projects"].append(dict(id=p["id"],title=p["title"],stage=p["stage"],paused=False,
                    kind=p["kind"],mode=p.get("mode","research"),lead=p.get("lead","pi"),members=list(p["team"]),
                    storage="recovered",jobs=0,working=[],recovered=True))
            return view

    def _continue(self,m):
        old=self.recovered.get(m.get("id"))
        require(old and old["ticket"]==m.get("ticket") and m.get("confirmed") is True,
                "请先确认从这份只读记录新建续聊。")
        require(m.get("cloud") is bool(self.drive.client),"存储状态已改变，请重新确认。")
        require(len(self.projects)<30,"本次工作台最多创建 30 个新会话。")
        p=copy.deepcopy(old)
        p.pop("recovered")
        p.update(id=unique(),seq=1,ticket=unique(),stage="chat",title=old["title"][:60]+" · 续聊",
                 overrides={},votes={},calls=0,history=[],queue=[],outbox=[],step=0,
                 usage=dict(input_tokens=0,output_tokens=0,cached_input_tokens=0))
        if old["kind"]=="research":
            p.update(kind="group",mode="discussion",pool={})
            notes="\n".join(old.get(k,"") for k in ("topic","scope","brief","proposal","decision") if old.get(k))
            if notes:
                team.post(p,"me","上次课题进度（仅作参考）",notes)
        for c in p["team"].values():
            c["group_pin"]=True
        self.drive.assign(p)
        self.projects[p["id"]]=p
        self._changed("local_continue",p)
        return self.snapshot(p["id"])

    def perform(self,m):
        action=m.get("action")
        if action=="check":
            super().perform(m)
            with self.lock:
                self.info=dict(self.info,external=self.custom.public())
                self._seed()
                self._quota()
                self.version=unique()
                return self.snapshot(m.get("id",""))
        with self.lock:
            require(not self.stopping,"工作台已退出。")
            if action=="local_continue":
                return self._continue(m)
            if action not in ("open_chat","create","save_contact","delete_contact"):
                require(m.get("id") not in self.recovered,"恢复记录只读，请先新建续聊。")
            p=self.projects.get(m.get("id"))
            if p and action in ("say","interrupt") and not collab.control_command(p,m.get("text")):
                for key,card in p["team"].items():
                    engine=card.get("engine","local")
                    available=engine in ("local","external") and card["effort"] in collab.choices(
                        self.info,engine).get(card["model"],[])
                    if engine=="external":
                        available=available and self.custom.grants.get((p["id"],key))==card["model"]
                    require(available,card["name"]+" 当前不可用，请先在成员卡或本轮模型中选择「更换模型」。")
            self.custom.before(m)
            result=super().perform(m)
            self.custom.after(m,result)
            return result

    def _changed(self,event,project):
        super()._changed(event,project)
        self.drive.track(project)

    def close(self):
        self.closed.set()
        self.notifications.close()
        super().close()
        self.drive.wake.set()
        self.custom.close()
        self.recovered.clear()
