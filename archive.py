"""Single-writer Server2 journal. No disk spool on Windows."""
import json
import os
from pathlib import Path
import queue
import secrets
import subprocess
import threading
import time
import webbrowser
import codex_link
import drive
import host_config

KEY=host_config.KEY
LIMIT=32*1024*1024


def enabled():
    return host_config.remote_enabled() and KEY.is_file()


def command(action="store"):
    if action not in ("store","status","open","hub"):
        raise ValueError("Invalid archive action")
    return [str(Path(os.environ.get("SystemRoot","C:/Windows"))/"System32/OpenSSH/ssh.exe"),
            "-T","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=yes",
            "-o","ConnectTimeout=12","-o","ServerAliveInterval=30","-o","ServerAliveCountMax=3",
            "-i",str(KEY),host_config.alias(),"beagle-hub-v2" if action=="hub" else "beagle-"+action+"-v1"]


def encode(obj):
    return (json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


class Connection:
    """One framed request in flight, with open-window notifications in between."""
    def __init__(self,open_window):
        self.open_window=open_window
        self.lines=queue.Queue(maxsize=4)
        self.closed=threading.Event()
        self.proc=subprocess.Popen(command(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,creationflags=codex_link.HIDDEN,env=codex_link.system_env())
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()

    def _read(self):
        try:
            while not self.closed.is_set():
                row=self.proc.stdout.readline(LIMIT+1024)
                if not row.endswith(b"\n"):
                    break
                msg=json.loads(row)
                if not isinstance(msg,dict):
                    break
                self.lines.put(msg,timeout=20)
        except (ValueError,OSError,queue.Full):
            pass
        finally:
            self.closed.set()

    def write(self,data):
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def read(self,timeout=15):
        end=time.monotonic()+timeout
        while True:
            try:
                msg=self.lines.get(timeout=max(0,min(.3,end-time.monotonic())))
            except queue.Empty:
                if self.closed.is_set():
                    raise ConnectionError
                if time.monotonic()>=end:
                    raise TimeoutError
                continue
            if msg.get("op")!="open":
                return msg
            try:
                opened=self.open_window()
            except Exception:
                opened=False
            self.write(encode({"op":"opened" if opened else "manual"}))

    def close(self):
        self.closed.set()
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=5)
        self.reader.join(1)
        self.proc.stdin.close()
        self.proc.stdout.close()


def load_data(conn):
    conn.write(encode({"op":"load"}))
    items={}
    while True:
        item=conn.read()
        if item["op"]=="loaded":
            return item["rev"],items
        if item["op"]!="item" or item["key"] in items or len(items)>=31:
            raise ValueError("Archive format")
        items[item["key"]]=item["value"]


class Archive:
    def __init__(self,room,address,connect=Connection):
        self.room=room
        self.connect=connect
        self.address=address
        self.stop=threading.Event()
        self.changed=threading.Event()
        self.pending=queue.Queue()
        self.rev=None
        self.last=""
        self.state="connecting"
        self.committed=0
        self.thread=threading.Thread(target=self._run,name="Server2",daemon=True)

    def start(self):
        self.thread.start()

    def info(self):
        return dict(state=self.state,pending=self.pending.unfinished_tasks,committed=self.committed)

    def enqueue(self,event,project):
        # Serialize under the Room lock. Only these explicit fields leave the machine.
        rev=secrets.token_hex(16)
        if project and project.get("storage")=="drive":
            try:
                project=self.room.drive.prepare(project,rev,event)
            except OverflowError:
                self._state("large")
                return
        packet=encode(dict(op="save",event=event,base=self.last,rev=rev,project=project,
                           profile=dict(contacts=self.room.contacts,meter=self.room.meter)))
        if len(packet)>LIMIT:
            self._state("large")
            return
        self.pending.put((rev,packet))
        self.last=rev
        self.changed.set()

    def _state(self,state):
        with self.room.lock:
            if state!=self.state:
                self.state=state
                self.room.version=secrets.token_hex(8)

    def _ack(self,rev):
        with self.room.lock:
            self.rev=rev
            self.pending.task_done()
            self.committed=time.time()
            self.room.version=secrets.token_hex(8)
            self.room._schedule()

    def _run(self):
        current=None
        delay=1
        while not self.stop.is_set():
            conn=None
            try:
                conn=self.connect(lambda:webbrowser.open(self.address,new=2))
                hello=conn.read(25)
                if hello["op"]!="ready":
                    raise ValueError
                if self.rev is None:
                    rev,items=load_data(conn)
                    with self.room.lock:
                        self.room.restore(items)
                        self.rev=self.last=rev
                elif current and hello["rev"]==current[0]:
                    self._ack(current[0])
                    current=None
                elif self.rev!=hello["rev"]:
                    self._state("conflict")
                    return
                if not current or self.state!="drive_error":
                    self._state("ready")
                with self.room.lock:
                    self.room._schedule()
                if not current:
                    delay=1
                ping=time.monotonic()
                while not self.stop.is_set():
                    if current is None:
                        try:
                            current=self.pending.get_nowait()
                        except queue.Empty:
                            pass
                    if current:
                        self.room.drive.push(current[0])
                        conn.write(current[1])
                        if conn.read(30)!={"op":"saved","rev":current[0]}:
                            raise ConnectionError
                        self._state("ready")
                        self._ack(current[0])
                        current=None
                        delay=1
                    elif time.monotonic()-ping>15:
                        conn.write(encode({"op":"ping"}))
                        if conn.read()!={"op":"pong"}:
                            raise ConnectionError
                    else:
                        try:
                            conn.read(.24)
                            raise ConnectionError
                        except TimeoutError:
                            continue
                    ping=time.monotonic()
            except drive.DriveError:
                self._state("drive_error")
            except Exception:
                self._state("offline")
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass
            self.changed.wait(delay)
            self.changed.clear()
            delay=min(45,delay*2)

    def close(self):
        end=time.monotonic()+8
        while self.pending.unfinished_tasks and time.monotonic()<end:
            time.sleep(.05)
        self.stop.set()
        self.changed.set()
        self.thread.join(2)


if __name__=="__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] not in (["--open"],["--status"]):
        sys.exit(2)
    sys.exit(subprocess.run(command(sys.argv[1][2:]),env=codex_link.system_env(),stdin=subprocess.DEVNULL,
                            timeout=25).returncode)
