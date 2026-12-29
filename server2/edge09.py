"""A separate, loopback-only, single-conversation service behind a temporary HTTPS URL."""
import hashlib
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time

from server2.mobile09 import DEVICE_TTL

ROOT=Path(__file__).resolve().parent
BIN=ROOT/"cloudflared-2026.12.2"
SHA="758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2"
ROUTE=re.compile(r"/d/([0-9a-f]{24})/")
PUBLIC={"/phone.css":("css","text/css"),"/phone.js":("js","text/javascript"),
        "/shots.js":("shots.js","text/javascript"),"/shots.css":("shots.css","text/css")}


class PhoneHandler(BaseHTTPRequestHandler):
    server_version="Beagle"
    sys_version=""

    def log_message(self,*args):
        pass

    def reply(self,status,data,mime="application/json",cookie=""):
        if not isinstance(data,bytes):
            data=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
        self.send_response(status)
        for name,value in (
            ("Cache-Control","private, no-store, max-age=0"),("Cloudflare-CDN-Cache-Control","no-store"),
            ("Content-Type",mime+"; charset=utf-8"),("Content-Length",str(len(data))),
            ("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
             "img-src 'self' data: blob:; frame-ancestors 'none'; form-action 'none'; base-uri 'none'"),
            ("Permissions-Policy","camera=(), microphone=(), geolocation=()"),
            ("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),
            ("X-Robots-Tag","noindex, nofollow, noarchive"),("Referrer-Policy","no-referrer"),
            ("Cross-Origin-Resource-Policy","same-origin")):
            self.send_header(name,value)
        if cookie:
            self.send_header("Set-Cookie",cookie)
        self.end_headers()
        self.wfile.write(data)

    def origin(self):
        api=self.server.api
        return api.origin and self.headers.get_all("Host")==[api.origin.removeprefix("https://")]

    def do_GET(self):
        if not self.origin():
            return self.reply(403,{})
        asset=("html","text/html") if ROUTE.fullmatch(self.path) else PUBLIC.get(self.path)
        if not asset:
            return self.reply(404,{})
        return self.reply(200,(ROOT/("phone09."+asset[0])).read_bytes(),asset[1])

    def do_POST(self):
        api=self.server.api
        route=ROUTE.fullmatch(self.path)
        if not route:
            return self.reply(404,{})
        if (not self.origin() or self.headers.get_all("Origin")!=[api.origin] or
            self.headers.get_all("X-Beagle-Mobile")!=["09"] or self.headers.get_content_type()!="application/json"
            or "Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length",[]))!=1):
            return self.reply(403,{})
        slot=route.group(1)
        name="__Host-ba09-"+slot
        try:
            size=int(self.headers["Content-Length"])
            if not 0<size<=950000:
                return self.reply(413,{})
            m=json.loads(self.rfile.read(size).decode())
            if not isinstance(m,dict) or not isinstance(m.get("action"),str):
                return self.reply(400,{})
            token=SimpleCookie(self.headers.get("Cookie","")).get(name)
            data,new=api.exchange(slot,m,token.value if token else "")
            cookie=""
            if new is not None:
                cookie=name+"="+new+"; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age="+str(DEVICE_TTL if new else 0)
            return self.reply(200,data,cookie=cookie)
        except PermissionError:
            return self.reply(403,{})
        except ValueError as error:
            explanation=str(error)
            if len(explanation)>110 or not re.search("[\u4e00-\u9fff]",explanation):
                explanation="请求无效，请刷新重试。"
            return self.reply(409,{"error":explanation})
        except (TypeError,KeyError,AttributeError,RecursionError):
            return self.reply(400,{})


class MobileHTTP(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,api):
        self.api=api
        self.slots=threading.BoundedSemaphore(16)
        super().__init__(("127.0.0.1",0),PhoneHandler)

    def process_request(self,sock,addr):
        sock.settimeout(8)
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(sock)
            return
        try:
            super().process_request(sock,addr)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self,sock,addr):
        try:
            super().process_request_thread(sock,addr)
        finally:
            self.slots.release()

    def handle_error(self,*args):
        pass


class QuickTunnel:
    """Only the installed, verified binary and the dedicated phone listener may be used."""
    def __init__(self,api):
        self.api=api
        if not BIN.is_file() or BIN.is_symlink() or hashlib.sha256(BIN.read_bytes()).hexdigest()!=SHA:
            raise ValueError("Server2 缺少已验证的临时入口客户端。")
        self.server=MobileHTTP(api)
        env={"PATH":"/usr/bin:/bin","HOME":str(ROOT),"LC_ALL":"C.UTF-8"}
        target="http://127.0.0.1:"+str(self.server.server_port)
        try:
            self.proc=subprocess.Popen([str(BIN),"tunnel","--no-autoupdate","--url",target],
                cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        except OSError:
            self.server.server_close()
            raise ValueError("无法启动临时入口，请核对 Server2 环境。") from None
        self.last=time.monotonic()
        self.done=threading.Event()

    def run(self):
        threading.Thread(target=self.server.serve_forever,args=(.25,),daemon=True).start()
        threading.Thread(target=self.observe,daemon=True).start()
        threading.Thread(target=self.watch,daemon=True).start()

    def observe(self):
        with self.proc.stdout as output:
            for line in output:
                m=re.search(rb"https://[a-z0-9-]{3,100}\.trycloudflare\.com\b",line)
                if m and m[0]!=b"https://api.trycloudflare.com":
                    with self.api.room.lock:
                        if self.api.edge is self and not self.api.origin and not self.done.is_set():
                            self.api.online(m[0].decode("ascii"))

    def watch(self):
        while not self.done.wait(1):
            with self.api.room.lock:
                if self.api.edge is not self:
                    return
                self.api.clean()
                now=time.monotonic()
                if self.api.devices:
                    self.last=now
                failed=self.proc.poll() is not None or (not self.api.origin and now-self.last>50)
                if not failed and now-self.last<120:
                    continue
                self.api.edge=None
                self.api.origin=""
                self.api.devices.clear()
                if failed:
                    self.api.problem="临时入口未连接或已断开，请检查 Server2 外网并重新开启。"
            self.close()
            return

    def close(self):
        self.done.set()
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.server.shutdown()
        self.server.server_close()
