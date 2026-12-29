"""Single-user coordinator, started on demand by the SSH bridge."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

HOME=Path.home()
DATA=HOME/".local/share/beagleagent"
APP=Path(__file__).resolve().parents[1]
EXE=APP/"server2/launcher.py"
SOCK=DATA/"hub07.sock"


def connect():
    s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    try:
        s.connect(str(SOCK))
        return s
    except OSError:
        s.close()
        raise


def start():
    import fcntl
    try:
        return connect()
    except (FileNotFoundError,ConnectionRefusedError):
        pass
    with (DATA/"start07.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            return connect()
        except (FileNotFoundError,ConnectionRefusedError):
            pass
        env={k:os.environ[k] for k in ("HOME","USER","LOGNAME","LANG","XDG_RUNTIME_DIR",
                      "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
        env.update(PATH=str(HOME/".local/bin")+":/usr/local/bin:/usr/bin:/bin",LC_ALL="C.UTF-8")
        cmd=[sys.executable,"-I","-B",str(EXE),"--run07"]
        proc=subprocess.Popen(cmd,cwd=APP,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,start_new_session=True,close_fds=True)
        for _ in range(600):
            time.sleep(.1)
            if proc.poll() is not None:
                raise RuntimeError("Service stopped during startup. Check the writer lock and active version.")
            try:
                return connect()
            except (FileNotFoundError,ConnectionRefusedError):
                pass
        raise RuntimeError("Server2 startup timed out")


def call(message):
    with start() as s:
        s.settimeout(25)
        s.sendall(json.dumps(message).encode()+b"\n")
        with s.makefile("rb") as pipe:
            return json.loads(pipe.readline(2*1024*1024))["result"]


def relay():
    with start() as s,s.makefile("rb") as responses:
        while True:
            line=sys.stdin.buffer.readline(1200001)
            if not line or not line.endswith(b"\n") or len(line)>1200000:
                return
            s.sendall(line)
            result=responses.readline(40*1024*1024)
            if not result.endswith(b"\n"):
                return
            sys.stdout.buffer.write(result)
            sys.stdout.buffer.flush()
