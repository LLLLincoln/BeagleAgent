"""One SQLite writer, one coalescing uploader. Never pass the mixed database to Drive."""
import json
import secrets
import threading
import time

import drive
import portable08 as fmt
from lab import require,unique
from server2 import keeper


class Journal:
    def __init__(self,room,db):
        self.room,self.db=room,db
        self.cloud=room.drive
        self.state="connecting"
        self.changed=threading.Event()
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self._run,name="Server2 Drive backup",daemon=True)
        self.committed=0
        db.executescript("""
            CREATE TABLE IF NOT EXISTS allowed08(id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS uploads08(id TEXT PRIMARY KEY, seq INTEGER);
            CREATE TABLE IF NOT EXISTS ack08(k INTEGER PRIMARY KEY, seq INTEGER, stamp REAL, idx TEXT, prior TEXT);
        """)

    def info(self):
        # Pending here is the local commit barrier only. Remote lag is in drive.view().
        return dict(state=self.state,pending=0,committed=self.committed,node="Server2")

    def restore(self):
        with self.room.lock:
            db=self.db
            require(not db.execute("SELECT 1 FROM outbox07 LIMIT 1").fetchone()
                    if db.execute("SELECT 1 FROM sqlite_master WHERE name='outbox07'").fetchone()
                    else True,"旧版归档仍有待提交项，停止升级。")
            allowed={row[0] for row in db.execute("SELECT id FROM allowed08")}
            legacy={}
            cloud={}
            for ident,body in db.execute("SELECT id,body FROM state"):
                p=json.loads(body)
                if ident in allowed:
                    require(p["storage"]=="drive","备份资格不匹配")
                    cloud[ident]=self.room.restore_project(ident,p)
                else:
                    legacy[ident]=p
            require(set(cloud)==allowed,"云端会话清单与服务器状态不符")
            self.room.restore(legacy)
            self.room.projects.update(cloud)
            if "profile" not in legacy:
                for p in cloud.values():
                    self.room.contacts.update(p["team"])
            self.cloud.assigned=allowed
            self.cloud.pending=dict(db.execute("SELECT id,seq FROM uploads08"))
            ack=db.execute("SELECT seq,stamp,idx,prior FROM ack08 WHERE k=1").fetchone()
            self.prior,self.index={},None
            self.seq=max([0,*self.cloud.pending.values()])
            if ack:
                self.seq=max(self.seq,ack[0])
                self.cloud.committed=ack[1]
                self.index,self.prior=json.loads(ack[2]),json.loads(ack[3])
                self.cloud.last_revision=self.index["revision"]
            self.state="ready"
            self.cloud.resume()

    def enqueue(self,event,project):
        db=self.db
        eligible=project and project.get("storage")=="drive"
        ident=project["id"] if project else ""
        try:
            with db:
                if project:
                    if eligible:
                        if event in ("open_chat","create"):
                            require(not db.execute("SELECT 1 FROM state WHERE id=?",(ident,)).fetchone(),
                                    "新会话标识重复")
                            db.execute("INSERT INTO allowed08 VALUES(?)",(ident,))
                        require(db.execute("SELECT 1 FROM allowed08 WHERE id=?",(ident,)).fetchone(),
                                "禁止自动迁移旧会话。")
                        self.seq+=1
                        db.execute("INSERT OR REPLACE INTO uploads08 VALUES(?,?)",(ident,self.seq))
                    data={k:v for k,v in project.items() if k!="ticket"}
                    db.execute("INSERT OR REPLACE INTO state VALUES(?,?)",(ident,keeper.dump(data)))
                profile=dict(contacts=self.room.contacts,meter=self.room.meter)
                db.execute("INSERT OR REPLACE INTO state VALUES('profile',?)",(keeper.dump(profile),))
                db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(secrets.token_hex(16),int(time.time()),
                           ident,event,len(project["messages"]) if project else 0))
            self.committed=time.time()
            if eligible:
                self.cloud.assigned.add(ident)
                self.cloud.pending[ident]=self.seq
                self.changed.set()
        except Exception:
            self.state="disk_error"
            self.room.version=unique()
            raise ValueError("Server2 未确认写入，已暂停调度。") from None
        if event!="blocked":
            self.room._schedule()

    def flush(self):
        with self.room.lock:
            cloud=self.cloud
            if not cloud.pending or cloud.state!="ready":
                return False
            client=cloud.client
            seq=self.seq
            docs={k:fmt.public_project(json.loads(body)) for k,body in self.db.execute(
                "SELECT state.id,state.body FROM state INNER JOIN allowed08 ON allowed08.id=state.id")}
            fmt.check(set(docs)==cloud.assigned,"新会话清单不一致")
            prior,index=self.prior,self.index
            if index:
                fmt.check((index["workspace"],index["epoch"])==(client.workspace,client.epoch),
                          "已切换工作空间，拒绝上传到错误位置")
        published=fmt.publish(client,client.epoch,client.workspace,f"{seq:020d}",docs,prior,index)
        with self.room.lock:
            fmt.check(client is cloud.client,"授权已变化，等待重新核验")
            stamp=time.time()
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO ack08 VALUES(1,?,?,?,?)",
                                (seq,stamp,keeper.dump(published),keeper.dump(docs)))
                self.db.execute("DELETE FROM uploads08 WHERE seq<=?",(seq,))
            self.prior,self.index=docs,published
            cloud.pending={i:s for i,s in cloud.pending.items() if s>seq}
            cloud.committed=stamp
            cloud.last_revision=published["revision"]
            cloud.problem=""
            self.room.version=unique()
            return True

    def _run(self):
        delay=2
        while not self.stop.is_set():
            self.changed.wait(3)
            self.changed.clear()
            if not self.cloud.pending or self.stop.wait(.4):
                continue
            try:
                if self.flush():
                    delay=2
            except Exception as exc:
                with self.room.lock:
                    self.cloud.problem=(str(exc) if isinstance(exc,(fmt.Invalid,drive.DriveError))
                                        else "云端传输未完成，服务器已保留数据，正在重试。")
                    self.room.version=unique()
                self.stop.wait(delay)
                delay=min(120,delay*2)

    def readback(self,ident=None,drill=None):
        with self.room.lock:
            client=self.cloud.client
            require(client and self.index and not self.cloud.pending,"请等待云端版本提交完成。")
            expected=self.index
            if drill:
                require(set(drill)==set(self.prior) and len(self.prior)==2 and all(
                    "【0.8 测试】" in p["title"] and p["kind"] in ("direct","group")
                    for p in self.prior.values()),"只允许导出本次两场虚构测试。")
        with client.lock:
            client.guard()
            index=fmt.open_archive(client)
            fmt.check(index==expected,"云端恢复版本不匹配")
            if drill:
                # Bounded synthetic data only, transmitted as JSON byte arrays, never executable.
                files={}
                for name in client.names("Workspace/Epochs"):
                    path="Workspace/Epochs/"+name
                    files[path]=client.read(path,4096)
                path=client.epoch+"/Backups/Restore_Index/"+fmt.index_name(index)
                files[path]=client.read(path,fmt.LIMIT)
                refs=[index["checksums"],index["snapshot"]]
                for row in index["sessions"].values():
                    refs.extend(row["parts"])
                fmt.check(sum(r["size"] for r in refs)<2*1024*1024)
                for ref in refs:
                    files[ref["path"]]=fmt.checked(client.read,ref)
                return {k:list(v) for k,v in files.items()}
            docs,_=fmt.recover(index,client.read,True)
            p=docs[ident]
            return dict(verified=True,kind=p["kind"],size=len(fmt.encode(p)),messages=len(p["messages"]),
                        calls=p["calls"],revision=index["revision"])

    def close(self):
        self.stop.set()
        self.changed.set()
        if self.thread.is_alive():
            self.thread.join(3)
        if not self.thread.is_alive():
            self.db.close()
