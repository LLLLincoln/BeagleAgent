"""Recover a synthetic snapshot and its text counterpart in isolated offline processes."""
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import portable08 as fmt


class Memory:
    def __init__(self,files):
        self.files=files

    def names(self,path):
        return [name.split("/")[-1] for name in self.files if name.rsplit("/",1)[0]==path]

    def read(self,path,limit):
        raw=bytes(self.files[fmt.safe(path)])
        fmt.check(len(raw)<=limit)
        return raw


def offline(text_only):
    fmt.check(not list(Path.cwd().iterdir()),"演练目录非空")
    def deny(event,args):
        if event.startswith(("socket.","subprocess.")) or event in ("os.system","os.startfile"):
            raise PermissionError("offline")
        if event=="sqlite3.connect" and args[0]!=":memory:":
            raise PermissionError("memory only")
        if event=="open" and isinstance(args[0],str) and args[0].endswith((".db",".sqlite",".sqlite3",".json",".jsonl")):
            raise PermissionError("no external state")
    sys.addaudithook(deny)
    data=Memory(json.load(sys.stdin.buffer))
    index=fmt.open_archive(data)
    docs,mode=fmt.recover(index,data.read,text_only)
    fmt.check(mode==("jsonl" if text_only else "sqlite"))
    db=fmt.database(docs)
    fmt.check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
    sessions=[json.loads(b) for b, in db.execute("SELECT body FROM state")]
    db.close()
    fmt.check(len(sessions)==2)
    # Use the actual workbench state machine without probing any local CLI.
    from team import Room
    room=Room(probe=lambda:dict(models={},ready=False))
    try:
        for item in sessions:
            p=room.restore_project(item["id"],item)
            room.projects[p["id"]]=p
            room.contacts.update(p["team"])
        sessions=[room.snapshot(ident)["project"] for ident in room.projects]
        fmt.check(len(room.snapshot()["projects"])==2 and not room.active)
    finally:
        room.close()
    dm=next(p for p in sessions if p["kind"]=="direct")
    group=next(p for p in sessions if p["kind"]=="group")
    fmt.check(dm["calls"]==1 and len(dm["messages"])==2 and not dm["queue"])
    fmt.check("2+3" in dm["messages"][0]["text"] and dm["messages"][1]["role"]=="s2_codex")
    fmt.check(dm["messages"][1]["channel"]=="subscription")
    fmt.check(not group["calls"] and not group["messages"] and "2+3" not in fmt.encode(group).decode())
    fmt.check(set(dm["team"])=={"s2_codex"} and set(group["team"])=={"s2_codex","s2_agy"})
    fmt.check(not list(Path.cwd().iterdir()))
    print(json.dumps(dict(mode=mode,revision=index["revision"],epoch=index["epoch"],sessions=len(docs),
                     private_messages=2,group_messages=0,subscription_calls=1,agents=2,integrity="ok",workbench=True,
                     correct_answer="5" in dm["messages"][1]["text"],empty_directory=True,
                     state_sha256=fmt.digest(fmt.encode(docs)))))


def simulate(files):
    payload=json.dumps(files,separators=(",",":")).encode()
    reports=[]
    started=time.monotonic()
    for mode in ("--snapshot","--text"):
        tick=time.monotonic()
        with tempfile.TemporaryDirectory(prefix="beagle-empty-") as empty:
            env={k:os.environ[k] for k in ("SystemRoot","SYSTEMROOT","WINDIR","PATH","TEMP","TMP") if k in os.environ}
            env.update(HOME=empty,USERPROFILE=empty,APPDATA=empty,LOCALAPPDATA=empty)
            child=subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),mode],
                input=payload,cwd=empty,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300)
            if child.returncode:
                trace=re.findall(rb'([\w]+\.py)", line (\d+)',child.stderr)
                hint=" ".join(f.decode()+":"+n.decode() for f,n in trace[-6:])
                raise RuntimeError("Clean-room "+mode+" failed. No fallback counted as success. "+hint)
            report=json.loads(child.stdout)
            report["elapsed_seconds"]=round(time.monotonic()-tick,3)
            reports.append(report)
    fmt.check(reports[0]["state_sha256"]==reports[1]["state_sha256"])
    seconds=round(time.monotonic()-started,3)
    fmt.check(seconds<600,"十分钟恢复目标未满足")
    return dict(reports=reports,seconds=seconds,bytes=sum(map(len,files.values())))


if __name__=="__main__":
    if sys.argv[1:] not in (["--snapshot"],["--text"]):
        sys.exit("Run test_v08 for a synthetic restore drill.")
    offline(sys.argv[1]=="--text")
