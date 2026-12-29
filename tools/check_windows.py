"""Smoke-test the packaged launcher with no model CLIs, accounts or SSH host."""
import argparse
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time


def request(port, path, data=None, expected=200):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        headers = {"X-Beagle": "workspace", "Origin": f"http://127.0.0.1:{port}",
                   "Content-Type": "application/json"}
        conn.request("GET" if data is None else "POST", path,
                     None if data is None else json.dumps(data), headers)
        res = conn.getresponse()
        body = res.read()
        assert res.status == expected, (path, res.status)
        if "json" in res.getheader("Content-Type", ""):
            return json.loads(body)
        return body
    finally:
        conn.close()


@contextmanager
def launch(executable, mode, home):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "COMSPEC", "SYSTEMDRIVE", "PATHEXT")}
    env.update(PATH=str(Path(env["SystemRoot"]) / "System32"), HOME=home, USERPROFILE=home,
               TEMP=home, TMP=home, CODEX_HOME=home, BEAGLE_SERVER2="0", BEAGLE_SHARED_CODEX="0")
    proc = subprocess.Popen([str(executable), "--" + mode, "--no-open", "--port", str(port)],
                            env=env, cwd=home, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    ready = False
    try:
        for _ in range(160):
            if proc.poll() is not None:
                raise RuntimeError(f"{mode} exited during startup ({proc.returncode})")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.15):
                    pass
                break
            except OSError:
                time.sleep(.08)
        page = request(port, "/")
        assert b"BeagleAgent" in page
        ready = True
        for path in ("/studio.js", "/studio.css", "/desk.css", "/beagle.svg", "/shots.js", "/shots.css"):
            assert len(request(port, path)) > 100
        yield port
    finally:
        if ready and proc.poll() is None:
            rev = request(port, "/room")["rev"]
            assert request(port, "/talk", {"action": "shutdown", "rev": rev})["exiting"]
        if proc.wait(timeout=20) != 0:
            raise RuntimeError("Unexpected launcher exit")
    assert not list(Path(home).iterdir()), "Check for leftover files in the isolated home"


def check(executable):
    with tempfile.TemporaryDirectory(prefix="Beagle Test ") as home:
        with launch(executable, "local", home) as port:
            room = request(port, "/room")
            assert room["standalone"] and not room["projects"] and not room["info"]["server2"]
            assert not room["info"]["ready"] and not room["info"]["agy"].get("ready")
        print("OK empty standalone workspace, bundled assets, clean exit")
        with launch(executable, "demo", home) as port:
            room = request(port, "/room")
            assert room["demo"] and len(room["projects"]) == 1
            detail = "/room?id=" + room["projects"][0]["id"]
            p = request(port, detail)["project"]
            for route in ("/grant", "/provider", "/history", "/drive", "/phone"):
                request(port, route, {}, 403)
            request(port, "/talk", dict(action="say", id=p["id"], seq=p["seq"],
                                        ticket=p["ticket"], text="Synthetic example"))
            for _ in range(180):
                time.sleep(.05)
                after = request(port, detail)["project"]
                if not after["queue"]:
                    break
            assert not after["paused"] and not after["queue"] and after["calls"] - p["calls"] == 6
            assert after["messages"][-1]["label"] == "主持汇总"
            assert len({m["text"] for m in after["messages"][-6:]}) == 6
        print("OK offline demo, blocked external routes, 3 ideas + 2 responses + 1 summary, clean exit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("exe", type=Path)
    check(parser.parse_args().exe.resolve(strict=True))
