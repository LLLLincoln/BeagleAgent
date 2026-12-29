"""Server2 only. Durable write-ahead queue and a private Drive credential."""
import json
import os
import re
import secrets
import stat
import threading
import time

import drive
from lab import require,unique
from server2 import keeper


class ServerDrive(drive.Drive):
    def __init__(self,room,directory):
        super().__init__(room)
        self.path=directory/"google-drive-07.json"
        self.challenge=None
        self.verifier=None

    def view(self):
        return dict(super().view(),node="Server2",saved_client=self.path.is_file())

    def assign(self,p):
        require(self.state=="ready" and self.client and not self.problem,
                "请先在「连接 Drive」完成 Server2 授权。不会把新会话改存其他位置。")
        super().assign(p)

    def _read(self):
        meta=self.path.lstat()
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.getuid()
                and not meta.st_mode & 0o077 and meta.st_size<=16384,"Drive 凭据权限无效。")
        data=json.loads(self.path.read_bytes())
        require(drive.ID.fullmatch(data["folder"]) and (not self.folder or self.folder==data["folder"]),
                "Drive 目录与索引不一致。")
        return data

    def resume(self):
        if not self.path.exists():
            return
        data=self._read()
        self.folder=data["folder"]
        self.state="authorizing"
        threading.Thread(target=self._login,args=(data,),daemon=True).start()

    def begin(self,params):
        with self.room.lock:
            require(self.state!="ready" or self.problem,"Drive 已经连接。")
            require(self.state!="authorizing" or (self.challenge and time.monotonic()>self.challenge[1]),
                    "已有 Google 授权正在处理。")
            if params=={"action":"connect","scope":"new"}:
                credentials=self._read()["credentials"]
            else:
                credentials=drive.desktop_client(params)
            verifier,challenge=drive.pkce()
            sid=secrets.token_hex(24)
            self.challenge=(sid,time.monotonic()+330,credentials,verifier)
            self.state="authorizing"
            self.problem=""
            self.room.version=unique()
            return dict(sid=sid,client_id=credentials["client_id"],challenge=challenge)

    def fail(self,reason):
        self.challenge=None
        self.state="error"
        self.problem=reason
        self.room.version=unique()

    def expire(self):
        with self.room.lock:
            if self.challenge and time.monotonic()>self.challenge[1]:
                self.fail("Google 授权超时，请重新连接。")

    def finish(self,msg):
        with self.room.lock:
            self.expire()
            require(self.challenge and self.challenge[0]==msg.get("sid"),"授权已失效。")
            _,_,credentials,verifier=self.challenge
            self.challenge=None
            redirect=msg.get("redirect","")
            code=msg.get("code","")
            if not (isinstance(redirect,str) and re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}/",redirect)
                    and isinstance(code,str) and 0<len(code)<4096):
                self.fail("Google 登录未完成，请重新连接。")
            else:
                grant=dict(credentials=credentials,code=code,redirect=redirect,verifier=verifier)
                threading.Thread(target=self._login,args=(grant,),daemon=True).start()
            return self.view()

    def make_client(self,expected,grant):
        creds=grant["credentials"]
        if "code" in grant:
            token=drive.token_exchange(dict(creds,code=grant["code"],redirect_uri=grant["redirect"],
                                      code_verifier=grant["verifier"],grant_type="authorization_code"))
        else:
            value=grant["refresh_token"]
            token=drive.token_exchange(dict(creds,refresh_token=value,grant_type="refresh_token"))
            token.setdefault("refresh_token",value)
        if not token.get("refresh_token"):
            raise drive.DriveError("Google 未授予离线访问，请重新授权。")
        return drive.Client(expected,creds,token)

    def confirmed(self,client):
        # Persist only the grant required for server-side renewals, never login codes.
        data=dict(credentials=client.credentials,refresh_token=client.token["refresh_token"],folder=client.folder)
        temp=self.path.with_name("google-"+unique()+".tmp")
        with os.fdopen(os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"wb") as f:
            f.write(keeper.dump(data).encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,self.path)


class Journal:
    """All SQLite operations hold Room.lock. No lock covers a network operation."""
    def __init__(self,room,db):
        self.room=room
        self.db=db
        self.state="connecting"
        self.changed=threading.Event()
        self.stop=threading.Event()
        self.committed=0
        self.thread=threading.Thread(target=self._run,name="Drive uploader",daemon=True)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("CREATE TABLE IF NOT EXISTS outbox07(rev TEXT PRIMARY KEY, packet BLOB, body BLOB)")
        self.count=0
        self.last=""

    def info(self):
        return dict(state=self.state,pending=self.count,committed=self.committed,node="Server2")

    def restore(self):
        with self.room.lock:
            items={k:json.loads(value) for k,value in self.db.execute("SELECT id,body FROM state")}
            self.last=keeper.revision(self.db)
            inflight={}
            # An interrupted ack can leave an already committed head entry.
            with self.db:
                self.db.execute("DELETE FROM outbox07 WHERE rev=?",(self.last,))
            for rev,packet,body in self.db.execute("SELECT rev,packet,body FROM outbox07 ORDER BY rowid"):
                data=json.loads(packet)
                require(data["rev"]==rev and data["base"]==self.last,"归档顺序校验失败。")
                self.last=rev
                self.count+=1
                items["profile"]=data["profile"]
                ref=data["project"]
                if ref:
                    items[ref["id"]]=ref
                if body is not None:
                    require(len(body)==ref["size"] and drive.digest(body)==ref["sha256"],"暂存校验失败。")
                    self.room.drive.pending[rev]=(ref,body)
                    inflight[ref["id"]]=json.loads(body)["project"]
            self.room.restore(items)
            for ident,p in inflight.items():
                require(p["storage"]=="drive","无效的暂存会话。")
                self.room.projects[ident]=self.room.restore_project(ident,p)
            self.state="ready"
            self.room.drive.resume()

    def enqueue(self,event,project):
        rev=secrets.token_hex(16)
        body=None
        try:
            if project and project.get("storage")=="drive":
                project=self.room.drive.prepare(project,rev,event)
                body=self.room.drive.pending[rev][1]
            packet=keeper.dump(dict(op="save",event=event,base=self.last,rev=rev,project=project,
                           profile=dict(contacts=self.room.contacts,meter=self.room.meter))).encode()
            if len(packet)>drive.LIMIT:
                raise OverflowError
            with self.db:
                self.db.execute("INSERT INTO outbox07 VALUES (?,?,?)",(rev,packet,body))
            self.count+=1
            self.last=rev
            self.changed.set()
        except Exception as exc:
            self.state="large" if isinstance(exc,OverflowError) else "disk_error"
            self.room.version=unique()
            raise ValueError("Server2 暂存未确认，已暂停调度。") from None

    def commit(self,rev,packet):
        self.room.drive.push(rev)
        with self.room.lock:
            keeper.save(self.db,json.loads(packet))
            # Remove the temporary copy only after both Drive and index confirmed.
            with self.db:
                self.db.execute("DELETE FROM outbox07 WHERE rev=?",(rev,))
            self.count-=1
            self.committed=time.time()
            if self.state=="drive_error":
                self.state="ready"
            self.room.version=unique()
            self.room._schedule()

    def _run(self):
        delay=1
        while not self.stop.is_set():
            self.changed.clear()
            try:
                with self.room.lock:
                    row=self.db.execute("SELECT rev,packet FROM outbox07 ORDER BY rowid LIMIT 1").fetchone()
                if row:
                    self.commit(*row)
                    delay=1
                else:
                    self.changed.wait(2)
            except drive.DriveError:
                with self.room.lock:
                    self.state="drive_error"
                    self.room.version=unique()
                self.changed.wait(delay)
                delay=min(90,delay*2)
            except Exception:
                with self.room.lock:
                    self.state="disk_error"
                    self.room.version=unique()
                return

    def close(self):
        self.stop.set()
        self.changed.set()
        if self.thread.is_alive():
            self.thread.join(3)
        if not self.thread.is_alive():
            self.db.close()
