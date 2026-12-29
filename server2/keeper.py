#!/usr/bin/python3 -I
"""Private Server2 archive and a fixed 'open the Windows workspace' signal."""
import json
import os
from pathlib import Path
import re
import select
import socket
import sqlite3
import stat
import sys
import time

HOME = Path.home()
DATA = HOME / ".local/share/beagleagent"
EXE = HOME / ".local/bin/Beagle"
SOCK = DATA / "open.sock"
LIMIT = 32 * 1024 * 1024


def check(ok):
    if not ok:
        raise ValueError("Rejected")


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def connect(path, *, check_same_thread=True):
    db = sqlite3.connect(path, timeout=6, check_same_thread=check_same_thread)
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA temp_store=MEMORY")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS state(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(
          rev TEXT PRIMARY KEY, stamp INTEGER NOT NULL, id TEXT, event TEXT, messages INTEGER);
        CREATE INDEX IF NOT EXISTS by_project ON events(id);
    """)
    return db


def revision(db):
    row = db.execute("SELECT rev FROM events ORDER BY rowid DESC LIMIT 1").fetchone()
    return row[0] if row else ""


def save(db, data):
    check(set(data) == {"op","base","rev","event","profile","project"})
    check(re.fullmatch("[0-9a-f]{32}",data["rev"]))
    check(re.fullmatch("[a-z_]{1,32}",data["event"]))
    check(set(data["profile"]) == {"contacts","meter"})
    project = data["project"]
    pid, count = "", 0
    if project is not None:
        pid = project["id"]
        check(re.fullmatch("[0-9a-f]{16}",pid) and isinstance(project["messages"],list))
        count = len(project["messages"])
    with db:
        db.execute("BEGIN IMMEDIATE")
        if revision(db) == data["rev"]:
            return
        check(revision(db) == data["base"])
        for key, value in (("profile",data["profile"]),(pid,project)):
            if key:
                db.execute("INSERT INTO state VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body",
                           (key,dump(value)))
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                   (data["rev"],int(time.time()),pid,data["event"],count))


def emit(**data):
    print(dump(data),flush=True)


def serve(db):
    import fcntl
    lock = (DATA/"writer.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if os.path.lexists(SOCK):
        check(stat.S_ISSOCK(SOCK.lstat().st_mode))
        SOCK.unlink()
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(SOCK))
    listener.listen(4)
    emit(op="ready",rev=revision(db))
    last_open = -10
    pending = None
    incoming = bytearray()
    try:
        while True:
            readable = [0] if b"\n" in incoming else select.select([0,listener],[],[],75)[0]
            if not readable:
                return
            if 0 in readable:
                if b"\n" not in incoming:
                    block=os.read(0,65536)
                    if not block:
                        return
                    incoming.extend(block)
                    check(len(incoming)<=LIMIT+65536)
                    if b"\n" not in block:
                        continue
                line,_,incoming=incoming.partition(b"\n")
                check(len(line)<LIMIT)
                msg=json.loads(line)
                if msg=={"op":"load"}:
                    for key,body in db.execute("SELECT id,body FROM state ORDER BY rowid"):
                        emit(op="item",key=key,value=json.loads(body))
                    emit(op="loaded",rev=revision(db))
                elif msg=={"op":"ping"}:
                    emit(op="pong")
                elif msg.get("op")=="save":
                    save(db,msg)
                    emit(op="saved",rev=msg["rev"])
                elif msg in ({"op":"opened"},{"op":"manual"}):
                    if pending:
                        try:
                            pending.sendall(msg["op"].encode())
                        except OSError:
                            pass
                        pending.close()
                        pending=None
                else:
                    return
            if listener in readable:
                peer,_=listener.accept()
                if time.monotonic()-last_open<2:
                    peer.close()
                    continue
                if pending:
                    pending.close()
                pending=peer
                last_open=time.monotonic()
                emit(op="open")
    finally:
        listener.close()
        if pending:
            pending.close()
        SOCK.unlink(missing_ok=True)
        lock.close()


def main(args):
    os.umask(0o077)
    check(os.getuid()!=0)
    if args==["--stdio"]:
        action=os.environ.get("SSH_ORIGINAL_COMMAND")
        check(action in ("beagle-store-v1","beagle-open-v1","beagle-status-v1"))
        if action=="beagle-open-v1":
            args=[]
        if action=="beagle-status-v1":
            args=["--status"]
    check(DATA.resolve().is_relative_to(HOME) and DATA.stat().st_uid==os.getuid()
          and not DATA.stat().st_mode & 0o077)
    if not args:
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
                client.settimeout(10)
                client.connect(str(SOCK))
                if client.recv(16)==b"opened":
                    print("BeagleAgent 0.6 · Windows 浏览器已收到打开请求。")
                    return
        except OSError:
            pass
        print("请先在 Windows 启动 BeagleAgent，然后重试 Beagle。可在 Windows 打开 http://127.0.0.1:8794/")
        return 1
    path=DATA/"workspace.sqlite3"
    check(not path.is_symlink())
    db=connect(path)
    try:
        if args==["--stdio"] and os.environ.get("SSH_ORIGINAL_COMMAND")=="beagle-store-v1":
            serve(db)
        elif args==["--status"]:
            print("BeagleAgent 0.6",path,"events",db.execute("SELECT count(*) FROM events").fetchone()[0],
                  "sessions",db.execute("SELECT count(*) FROM state WHERE id!='profile'").fetchone()[0])
        elif args==["--list"]:
            for key,body in db.execute("SELECT id,body FROM state WHERE id!='profile' ORDER BY rowid DESC"):
                p=json.loads(body)
                print(key,len(p["messages"]),json.dumps(p["title"],ensure_ascii=False))
        elif len(args)==2 and args[0]=="--log" and re.fullmatch("[0-9a-f]{16}",args[1]):
            row=db.execute("SELECT body FROM state WHERE id=?",(args[1],)).fetchone()
            check(row)
            for m in json.loads(row[0])["messages"]:
                print(dump(m))
        else:
            return 2
    finally:
        db.close()


if __name__=="__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:
        print("Beagle 0.6:",type(e).__name__,file=sys.stderr)
        sys.exit(1)
