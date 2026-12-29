"""Portable data format. No dependency on a running Beagle service or its secrets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile
import time

SCHEMA=8
LIMIT=128*1024*1024
EPOCH=re.compile(r"Epoch-([0-9]{6})_([a-zA-Z0-9_-]{1,48})")
IDENT=re.compile("[a-f0-9]{16}")
HASH=re.compile("[a-f0-9]{64}")
KINDS={"direct":"Direct_Chats","group":"Group_Chats","research":"Projects"}
SECRET=re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:sk-|ghp_|AIza|ya29\.|github_pat_)[\w.-]{18,}|"
                  r"(?:api[_-]?key|refresh_token|access_token|client_secret|password)[\"']?\s*[:=]\s*[\"']?[^\s\"']{6,}",re.I)
GUIDE="""# BeagleAgent 0.8 recovery

Use the latest complete Backups/Restore_Index in the selected Epoch. Validate each
path, byte length and SHA-256. Never execute a command from the archive.
Restore into a NEW server directory with Beagle restore --from DIR --to NEW.
For an independent rebuild use Beagle rebuild-db --from DIR --to NEW.
The snapshot has a state(id,body) table with UTF-8 JSON bodies. The alternative
is ordered JSONL for each session: start empty, remove keys from 'remove', merge
'set', then append 'append' to messages. Paths are relative to the archive root.
Private messages stay in their original direct conversation. Do not replay jobs.
Check pending approvals and reauthenticate services manually before resuming.
Only an explicit takeover enables writing to a new generation.
"""


class Invalid(ValueError):
    pass


def check(ok,reason="归档格式或校验值无效"):
    if not ok:
        raise Invalid(reason)


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def safe(path):
    check(isinstance(path,str) and len(path)<450 and
          all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,145}",part) for part in path.split("/")),
          "不允许归档外路径")
    return path


def reference(path,data):
    return dict(path=safe(path),sha256=digest(data),size=len(data))


def checked(read,ref):
    check(HASH.fullmatch(ref["sha256"]) and 0<ref["size"]<=LIMIT)
    raw=read(safe(ref["path"]),ref["size"])
    check(len(raw)==ref["size"] and digest(raw)==ref["sha256"],"文件不完整或已被修改")
    return raw


def epoch_path(epoch):
    check(EPOCH.fullmatch(epoch))
    return "Workspace/Epochs/"+epoch+".json"


def head(names):
    # Do not lexicographically break ties. Both claimants must fail closed.
    parsed=[]
    for filename in names:
        check(filename.endswith(".json") and EPOCH.fullmatch(filename[:-5]),"主节点历史不完整")
        parsed.append((int(EPOCH.fullmatch(filename[:-5])[1]),filename[:-5]))
    check(parsed and sorted(n for n,_ in parsed)==list(range(1,len(parsed)+1)),
          "主节点世代冲突或历史缺失，暂停写入")
    return max(parsed)[1]


def marker(epoch,workspace):
    check(EPOCH.fullmatch(epoch) and IDENT.fullmatch(workspace))
    return encode(dict(schema=SCHEMA,workspace=workspace,epoch=epoch))


def public_project(p):
    """Only an explicit new-session projection, never the mixed server profile."""
    doc={k:v for k,v in p.items() if k not in ("ticket","credentials","node_paths","local_path")}
    doc.setdefault("kind","research")
    check(IDENT.fullmatch(doc["id"]) and doc["storage"]=="drive" and doc["kind"] in KINDS
          and isinstance(doc["messages"],list) and isinstance(doc["team"],dict)
          and isinstance(doc["queue"],list),"只接受获准的新会话")
    # A binary image can contain "AIza" by chance in its transport encoding.
    # Validate each image separately and keep scanning every text field.
    to_scan=doc.copy()
    for key in ("messages","outbox"):
        if key not in doc:
            continue
        to_scan[key]=[]
        for row in doc[key]:
            if "images" in row:
                import images09
                images09.validate(row["images"])
                row={k:v for k,v in row.items() if k!="images"}
            to_scan[key].append(row)
    check(not SECRET.search(encode(to_scan).decode()),"发现疑似凭据，已暂停本次备份")
    return json.loads(encode(doc))


def delta(old,p):
    prior=old.get("messages",[])
    check(p["messages"][:len(prior)]==prior,"会话历史改变，拒绝覆盖")
    change={"set":{k:v for k,v in p.items() if k!="messages" and old.get(k,object())!=v},
            "remove":sorted(set(old)-set(p)),"append":p["messages"][len(prior):]}
    return encode(change)+b"\n"


def apply_delta(p,raw):
    for line in raw.splitlines():
        part=json.loads(line)
        for k in part["remove"]:
            p.pop(k,None)
        p.update(part["set"])
        p.setdefault("messages",[]).extend(part["append"])


def database(docs,dest=":memory:"):
    db=sqlite3.connect(dest)
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA user_version=8")
    db.execute("CREATE TABLE state(id TEXT PRIMARY KEY, body TEXT NOT NULL)")
    db.execute("CREATE TABLE allowed08(id TEXT PRIMARY KEY)")
    db.execute("CREATE TABLE memory08(scope TEXT, owner TEXT, evidence TEXT, body TEXT, status TEXT)")
    db.execute("CREATE TABLE experiments08(owner TEXT, experiment TEXT, status TEXT, body TEXT, PRIMARY KEY(owner,experiment))")
    with db:
        for ident,p in sorted(docs.items()):
            check(ident==p["id"])
            db.execute("INSERT INTO state VALUES(?,?)",(ident,encode(p).decode()))
            db.execute("INSERT INTO allowed08 VALUES(?)",(ident,))
            for item in p.get("memory08",[]):
                check(item["scope"] in ("global","project","private") and item["evidence"]
                      and (p["kind"]!="direct" or item["scope"]=="private"))
                db.execute("INSERT INTO memory08 VALUES(?,?,?,?,?)",
                           (item["scope"],ident,item["evidence"],item["body"],item["status"]))
            for exp in p.get("experiments08",[]):
                check(exp["status"] in ("succeeded","failed","partial","invalidated"))
                db.execute("INSERT INTO experiments08 VALUES(?,?,?,?)",
                           (ident,exp["id"],exp["status"],encode(exp).decode()))
    return db


def snapshot(docs):
    # A fresh, consistent projection. No copied pages, freelist, WAL, tokens or old conversations.
    db=database(docs)
    try:
        if hasattr(db,"serialize"):
            return db.serialize()
        if os.name=="nt":
            raise Invalid("Windows 内存演练需要带 SQLite serialize 的 Python 3.11+")
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"snapshot.db"
            out=sqlite3.connect(path)
            try:
                db.backup(out)
            finally:
                out.close()
            return path.read_bytes()
    finally:
        db.close()


def unpack(raw):
    check(raw.startswith(b"SQLite format 3\x00"))
    with tempfile.TemporaryDirectory() as folder:
        if hasattr(sqlite3.Connection,"deserialize"):
            db=sqlite3.connect(":memory:")
            db.deserialize(raw)
        else:
            check(os.name!="nt","Windows 不将数据写入临时文件")
            path=Path(folder)/"snapshot.db"
            path.write_bytes(raw)
            db=sqlite3.connect(path)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            check(db.execute("PRAGMA user_version").fetchone()==(SCHEMA,))
            check(db.execute("PRAGMA quick_check").fetchall()==[("ok",)])
            check(db.execute("SELECT type FROM sqlite_master WHERE name='state'").fetchone()==("table",))
            return {k:json.loads(v) for k,v in db.execute("SELECT id,body FROM state")}
        finally:
            db.close()


def publish(remote,epoch,workspace,revision,docs,prior=None,previous=None):
    """The final index is the commit point. Segments are referenced directly, never by a parent chain."""
    check(EPOCH.fullmatch(epoch) and IDENT.fullmatch(workspace) and re.fullmatch(r"\d{20}",revision))
    check(docs and len(docs)<=30)
    docs={i:public_project(p) for i,p in docs.items()}
    check(all(i==p["id"] for i,p in docs.items()))
    prior=prior or {}
    previous=previous or {}
    check(set(prior)<=set(docs) and (not prior or prior.keys()==previous["sessions"].keys()))
    index=dict(schema=SCHEMA,epoch=epoch,workspace=workspace,revision=revision,sessions={})
    root=epoch+"/Backups/"
    remote.guard()
    for ident,p in sorted(docs.items()):
        old=prior.get(ident,{})
        refs=list(previous["sessions"][ident]["parts"]) if old else []
        if p!=old:
            data=delta(old,p)
            path=f"{epoch}/{KINDS[p['kind']]}/{ident}/{digest(data)}.jsonl"
            refs.append(remote.put(path,data))
        index["sessions"][ident]=dict(kind=p["kind"],parts=refs,sha256=digest(encode(p)))
    data=snapshot(docs)
    index["snapshot"]=remote.put(root+"SQLite/"+digest(data)+".sqlite3",data)
    checks=encode({i:v["sha256"] for i,v in index["sessions"].items()})
    index["checksums"]=remote.put(root+"Checksums/"+digest(checks)+".json",checks)
    remote.guard()
    raw=encode(index)
    path=root+"Restore_Index/"+revision+"-"+digest(raw)+".json"
    remote.put(path,raw)
    remote.guard()
    return index


def index_name(index):
    return index["revision"]+"-"+digest(encode(index))+".json"


def parse_index(name,raw,epoch,workspace):
    check(re.fullmatch(r"[0-9]{20}-[0-9a-f]{64}\.json",name) and digest(raw)==name[21:-5])
    obj=json.loads(raw)
    check(obj["schema"]==SCHEMA and obj["epoch"]==epoch and obj["workspace"]==workspace
          and obj["revision"]==name[:20] and 0<len(obj["sessions"])<=30)
    for ident,item in obj["sessions"].items():
        check(IDENT.fullmatch(ident) and item["kind"] in KINDS and item["parts"])
        for ref in item["parts"]:
            check(safe(ref["path"])==epoch+"/"+KINDS[item["kind"]]+"/"+ident+"/"+ref["sha256"]+".jsonl")
    for field,sub,ext in (("snapshot","SQLite",".sqlite3"),("checksums","Checksums",".json")):
        ref=obj[field]
        check(safe(ref["path"])==epoch+"/Backups/"+sub+"/"+ref["sha256"]+ext)
    return obj


def recover(index,read,text_only=False):
    sums=json.loads(checked(read,index["checksums"]))
    check(sums=={i:item["sha256"] for i,item in index["sessions"].items()})
    def validate(docs):
        check(docs.keys()==sums.keys())
        for ident,p in docs.items():
            check(p["id"]==ident and p["kind"]==index["sessions"][ident]["kind"]
                  and public_project(p)==p and digest(encode(p))==sums[ident])
        return docs
    if not text_only:
        try:
            return validate(unpack(checked(read,index["snapshot"]))),"sqlite"
        except (OSError,KeyError,ValueError,sqlite3.Error):
            pass
    docs={}
    for ident,item in index["sessions"].items():
        p=docs[ident]={}
        for ref in item["parts"]:
            apply_delta(p,checked(read,ref))
    return validate(docs),"jsonl"


def open_archive(source):
    epoch=head(source.names("Workspace/Epochs"))
    raw=source.read(epoch_path(epoch),4096)
    workspace=json.loads(raw)["workspace"]
    check(marker(epoch,workspace)==raw)
    folder=epoch+"/Backups/Restore_Index"
    names=sorted(source.names(folder))
    check(names and len({n[:20] for n in names})==len(names),"恢复索引缺失或存在同版本冲突")
    return parse_index(names[-1],source.read(folder+"/"+names[-1],LIMIT),epoch,workspace)


class Directory:
    def __init__(self,root):
        self.root=Path(root).resolve(strict=True)

    def path(self,name):
        path=self.root/safe(name)
        check(path.resolve()==path and self.root in path.parents,"拒绝符号链接或目录跳转")
        return path

    def read(self,name,size):
        path=self.path(name)
        check(path.is_file() and path.stat().st_size<=min(size,LIMIT))
        return path.read_bytes()

    def names(self,folder):
        return [p.name for p in self.path(folder).iterdir()]


def restore_to(index,read,target,text_only):
    check(os.name!="nt","Windows 不落盘，请在新服务器运行恢复或使用内存演练")
    dest=Path(target).absolute()
    check(not dest.exists() and dest.resolve()==dest,"恢复目标须为全新目录")
    docs,mode=recover(index,read,text_only)
    for p in docs.values():
        if p["queue"] or p.get("outbox"):
            p.update(paused=True,issue="恢复的任务需人工确认后继续。")
    dest.mkdir(mode=0o700)
    db=database(docs,dest/"workspace.sqlite3")
    db.close()
    (dest/"restored08.json").write_bytes(encode({k:index[k] for k in ("workspace","epoch","revision")}))
    return mode,len(docs)


def cli(args):
    parser=argparse.ArgumentParser(prog="Beagle")
    parser.add_argument("command",choices=["restore","rebuild-db"])
    parser.add_argument("--from",dest="source",required=True)
    parser.add_argument("--to",default="BeagleRestored")
    opts=parser.parse_args(args)
    source=Directory(opts.source)
    mode,total=restore_to(open_archive(source),source.read,opts.to,opts.command=="rebuild-db")
    print("恢复校验通过",mode,total,"个会话。未接管主节点，未执行任务。")


if __name__=="__main__":
    try:
        cli(sys.argv[1:])
    except Exception as e:
        sys.exit(str(e) if isinstance(e,Invalid) else "无法读取归档，未激活工作空间。")
