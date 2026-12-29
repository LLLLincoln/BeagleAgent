"""BeagleAgent 0.9.3. Desktop entry point using the Python standard library."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import os
import webbrowser
import secrets
import shutil
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, parse_qs

import lab
import team
import archive

ROOT=Path(__file__).resolve().parent
DEFAULT_PORT=8794
FILES={"/":("studio.html","text/html"),"/lab":("index.html","text/html"),
       "/studio.js":("studio.js","text/javascript"),"/studio.css":("studio.css","text/css"),
       "/desk.css":("desk.css","text/css"),
       "/shots.js":("phone09.shots.js","text/javascript"),"/shots.css":("phone09.shots.css","text/css"),
       "/app.js":("app.js","text/javascript"),
       "/workspace.js":("workspace.js","text/javascript"),
       "/style.css":("style.css","text/css"),"/beagle.svg":("beagle.svg","image/svg+xml")}


def serialize(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"))


def phone_qr(info):
    """Return QR geometry only. No URL in browser history or a network QR API."""
    from qrcodegen import QrCode
    import re
    link=info.pop("link","")
    if link:
        lab.require(re.fullmatch(r"https://[a-z0-9-]{3,100}\.trycloudflare\.com/d/[a-f0-9]{24}/#[a-zA-Z0-9_-]{43}",link),
                    "请重新生成本次配对码。")
        qr=QrCode.encode_text(link,QrCode.Ecc.MEDIUM)
        size=qr.get_size()
        path="".join(f"M{x+4} {y+4}h1v1h-1z" for y in range(size) for x in range(size)
                     if qr.get_module(x,y))
        info["qr"]={"size":size+8,"path":path}
    return info


class Hub:
    def __init__(self):
        self.lock=threading.RLock()
        self.stopped=threading.Event()
        self.db=sqlite3.connect(":memory:",check_same_thread=False,timeout=5)
        self.db.execute("PRAGMA temp_store=MEMORY")
        self.db.execute("CREATE TABLE work(id TEXT PRIMARY KEY, state TEXT NOT NULL, summary TEXT NOT NULL, active INTEGER NOT NULL)")
        self.tools={name:bool(shutil.which(name)) for name in ("codex","claude","agy","gemini")}
        with self.db:
            self.save(lab.project())

    def save(self,p):
        summary=dict(id=p["id"],title=p["brief"]["title"],stage=p["stage"],seq=p["seq"],paused=p["paused"])
        active=not p["paused"] and p["stage"] in ("discuss","run")
        self.db.execute("INSERT INTO work VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                        "state=excluded.state,summary=excluded.summary,active=excluded.active",
                        (p["id"],serialize(p),serialize(summary),active))

    def get(self,ident=None,seen=None):
        with self.lock:
            projects=[json.loads(row[0]) for row in self.db.execute("SELECT summary FROM work ORDER BY rowid DESC")]
            selected=next((q["id"] for q in projects if q["id"]==ident),projects[0]["id"])
            rev=".".join(f"{q['id']}-{q['seq']}" for q in projects)
            if seen==rev and selected==ident:
                return {"unchanged":True}
            p=json.loads(self.db.execute("SELECT state FROM work WHERE id=?",(selected,)).fetchone()[0])
            p.pop("data",None)
            if p["stage"]=="external":
                p["votes"]={role:dict(stance="已提交",text="等待全部意见后公布。") for role in p["votes"]}
                p["packets"]={role:lab.packet(p,role) for role in lab.REVIEWERS}
            return dict(project=p,projects=projects,rev=rev,server=False,tools=self.tools)

    def change(self,msg):
        with self.lock,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            action=msg.get("action")
            if action in ("create","sample"):
                lab.require(self.db.execute("SELECT COUNT(*) FROM work").fetchone()[0]<60,"项目数已达本版本上限。")
                p=lab.project(None if action=="sample" else msg)
            else:
                row=self.db.execute("SELECT state FROM work WHERE id=?",(msg.get("id"),)).fetchone()
                lab.require(row,"工作区不存在。")
                p=json.loads(row[0])
                # Explicit node / pause settings remain valid as the discussion progresses.
                if action not in ("peer","pause"):
                    lab.require(msg.get("ticket")==p["ticket"],"项目阶段或提案已更新，请重新查看后操作。")
                    if action not in ("say","vote"):
                        lab.require(msg.get("seq")==p["seq"],"已有新的进度，请刷新并复核。")
                lab.act(p,action,msg)
                p["seq"]+=1
            self.save(p)
            return self.get(p["id"])

    def tick(self,force=False):
        with self.lock,self.db:
            for row in self.db.execute("SELECT state FROM work WHERE active=1").fetchall():
                p=json.loads(row[0])
                if lab.advance(p,force):
                    p["seq"]+=1
                    self.save(p)

    def run(self):
        while not self.stopped.wait(.5):
            self.tick()

    def close(self):
        self.stopped.set()
        with self.lock:
            self.db.close()


def check_backups(room):
    if getattr(room,"recovered",None) is not None:
        lab.require(not room.drive.pending,"仍有未校验的云端备份，请等待上传成功后再退出。")
    store=room.archive
    lab.require(not store or (not store.info()["pending"] and store.state!="large"),
                "仍有未确认的归档，请等待保存或恢复连接。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self,code,data,mime="application/json"):
        if not isinstance(data, bytes):
            data=serialize(data).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store, max-age=0")
        self.send_header("Pragma","no-cache")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def permitted(self,api):
        host=self.headers.get("Host","")
        if host.split(":")[0] not in ("127.0.0.1","localhost"):
            return False
        if self.headers.get("Origin","http://"+host)!="http://"+host:
            return False
        if not api:
            return True
        return (self.headers.get("X-Beagle")=="workspace"
                and secrets.compare_digest(self.server.key.encode(),self.headers.get("X-Access","").encode()))

    def do_GET(self):
        u=urlparse(self.path)
        if not self.permitted(u.path not in FILES):
            return self.send(403,{"error":"需要当前 Hub 的访问口令。"})
        if u.path in FILES:
            file,mime=FILES[u.path]
            base="server2" if u.path in ("/shots.js","/shots.css") else "web"
            return self.send(200,(ROOT/base/file).read_bytes(),mime)
        if u.path=="/codex-quota" and hasattr(self.server.room,"shared_meter"):
            return self.send(200,self.server.room.shared_meter())
        if u.path=="/state":
            query=parse_qs(u.query)
            return self.send(200,self.server.hub.get(query.get("id",[""])[0],query.get("rev",[""])[0]))
        if u.path=="/room":
            query=parse_qs(u.query)
            try:
                result=self.server.room.snapshot(query.get("id",[""])[0],query.get("rev",[""])[0])
            except ValueError as exc:
                return self.send(503,{"error":str(exc)})
            return self.send(200,result)
        self.send(404,{"error":"未找到"})

    def do_POST(self):
        if self.path not in ("/action","/talk","/grant","/grant/check","/drive","/history","/provider","/notify","/phone","/image") or not self.permitted(True) or self.headers.get_content_type()!="application/json":
            # Drain small requests before closing so Winsock does not reset a 403.
            size=self.headers.get("Content-Length","")
            if size.isascii() and size.isdigit() and len(size)<=5 and int(size)<=4096:
                self.connection.settimeout(2)
                try:
                    self.rfile.read(int(size))
                except OSError:
                    return
            return self.send(403,{"error":"未授权的操作。"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            lab.require(0<n<(1100000 if self.path=="/talk" else 550000),"请求为空或超出大小限制。")
            if self.path in ("/grant","/grant/check","/drive","/history","/provider","/notify","/phone","/image"):
                lab.require(n<=1500,"配置过长。")
                lab.require(self.headers.get("Origin")=="http://"+self.headers.get("Host",""),"仅允许本机工作台进行授权。")
            try:
                msg=json.loads(self.rfile.read(n))
            except (ValueError,UnicodeError):
                raise ValueError("无效的请求。") from None
            lab.require(isinstance(msg,dict),"请提供操作参数。")
            if self.path=="/image":
                lab.require(set(msg)=={"id","index","number"} and isinstance(msg["id"],str),"无效的截图参数。")
                return self.send(200,self.server.room.image(msg["id"],msg["index"],msg["number"]))
            if self.path=="/phone":
                lab.require(hasattr(self.server.room,"phone"),"请连接更新后的 Server2。")
                return self.send(200,phone_qr(self.server.room.phone(msg)))
            if self.path=="/notify":
                lab.require(hasattr(self.server.room,"notify"),"请先升级工作台。")
                return self.send(200,self.server.room.notify(msg))
            if self.path=="/provider":
                lab.require(hasattr(self.server.room,"provider"),"当前工作台暂不支持自定义服务。")
                return self.send(200,self.server.room.provider(msg))
            if self.path=="/history":
                import local_history
                return self.send(200,local_history.handle(msg))
            if self.path=="/grant":
                return self.send(200,self.server.room.set_credits(msg))
            if self.path=="/grant/check":
                return self.send(200,self.server.room.check_key(msg))
            if self.path=="/drive":
                return self.send(202,self.server.room.drive.connect(msg))
            if msg.get("action")=="shutdown":
                check_backups(self.server.room)
            if self.path=="/talk":
                if msg.get("action")=="shutdown":
                    lab.require(msg.get("rev")==self.server.room.version,"进度已变化，请重新确认退出。")
                    self.send(200,{"exiting":True})
                    return self.server.shutdown()
                return self.send(200,self.server.room.perform(msg))
            if msg.get("action")=="shutdown":
                p=self.server.hub.get(msg.get("id"))["project"]
                lab.require(msg.get("ticket")==p["ticket"] and msg.get("id")==p["id"],"状态已更新，请重新确认退出。")
                self.send(200,{"exiting":True})
                self.server.shutdown()
                return
            result=self.server.hub.change(msg)
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError,sqlite3.InterfaceError,sqlite3.ProgrammingError) as e:
            if self.path in ("/grant","/grant/check") and getattr(e,"field",None)=="grantKey":
                return self.send(400,{"field":"grantKey","error":str(e)})
            return self.send(400,{"error":str(e) if isinstance(e,ValueError) else "无效的操作参数。"})
        self.send(200,result)


class WebServer(ThreadingHTTPServer):
    def handle_error(self,request,client_address):
        # A browser can disconnect at any time. Never print private requests.
        if not isinstance(sys.exc_info()[1],(BrokenPipeError,ConnectionResetError,ConnectionAbortedError)):
            if sys.stderr:
                print("请求未完成，请核对项目状态。",file=sys.stderr)


def serve(port,key="",open_ui=False,standalone=False,*,demo=False,on_ready=None):
    import host_config
    resident=not demo and not standalone and host_config.remote_enabled()
    if resident:
        host_config.alias()
        if os.name!="nt" or not host_config.KEY.is_file():
            raise ValueError("远程模式需要 Windows OpenSSH 和专用私钥，请参阅 docs/SERVER.md。")
    handler=Handler
    if demo:
        from tools.preview09 import DesktopPreview,Sample
        handler=DesktopPreview
    with WebServer(("127.0.0.1",port),handler) as server:
        server.key=key
        address=f"http://127.0.0.1:{server.server_port}/"
        if demo:
            server.room=Sample()
            address+="#chat/"+server.room.current
        elif resident:
            from windows07 import Bridge
            server.room=Bridge(address)
        else:
            from local_workspace import Standalone
            server.room=Standalone()
        try:
            run_server(server,address,open_ui,on_ready)
        finally:
            server.room.close()


def run_server(server,address,open_ui,on_ready):
    server.hub=Hub()
    worker=threading.Thread(target=server.hub.run,daemon=True)
    worker.start()
    try:
        if sys.stdout:
            print(f"BeagleAgent 0.9.3  ->  {address}   (Ctrl+C to stop)",flush=True)
        if on_ready:
            on_ready(server,address)
        if open_ui:
            threading.Thread(target=webbrowser.open,args=(address,),daemon=True).start()
        server.serve_forever(poll_interval=.1)
    except KeyboardInterrupt:
        pass
    finally:
        server.hub.stopped.set()
        worker.join()
        server.hub.close()


def call(port,key,path,msg=None):
    req=Request(f"http://127.0.0.1:{port}/"+path,serialize(msg).encode() if msg else None,
                {"X-Beagle":"workspace","X-Access":key,"Content-Type":"application/json"})
    try:
        with build_opener(ProxyHandler({})).open(req,timeout=5) as res:
            return json.load(res)
    except HTTPError as err:
        raise ValueError(json.load(err)["error"]) from None


def tui(port,key):
    pid=""
    info=""
    while True:
        s=call(port,key,"state?id="+pid)
        p=s["project"]
        pid=p["id"]
        b=p["brief"]
        if sys.stdout.isatty():
            print("\033[2J\033[H",end="")
        print("  ◉  BeagleAgent   /   "+b["title"]+"  ·  "+lab.STATES[p["stage"]]+(" · 已暂停" if p["paused"] else ""))
        print("  "+b["topic"]+"   |   "+("服务器" if s["server"] else "内存体验")+"   |   "+b["scope"])
        print("  ──────────────────────────────────────────────────────────────")
        for m in p["messages"][-7:]:
            print("  "+lab.ROLES.get(m["who"],("我",))[0]+"  "+m["text"])
        print("\n  /list /switch N /brief /review /logs /pause /resume /peer /quit · 回车刷新")
        if p["stage"]=="draft":
            print("  /lock  锁定当前任务书")
        if p["stage"]=="review":
            print(f"  /approve R{p['draft']:02d}   批准一次   "+p["idea"]+"  "+str(p.get("alpha","")))
        if p["stage"]=="final":
            print("  /accept  采纳本轮结果")
        if info:
            print(info)
        line=input("  › ").strip()
        info=""
        base=dict(id=pid,ticket=p["ticket"],seq=p["seq"])
        if line=="/quit":
            break
        try:
            if line=="/list":
                info="\n".join(f"  {n+1}. {q['title']} · {lab.STATES[q['stage']]}" for n,q in enumerate(s["projects"]))
            elif line.startswith("/switch "):
                pid=s["projects"][int(line.split()[1])-1]["id"]
            elif line in ("/logs","/brief","/review"):
                info=json.dumps({"/logs":p["events"],"/brief":b,"/review":{"提案":p["idea"],"系数":p.get("alpha"),"意见":p["votes"],"说明":p["reason"]}}[line],ensure_ascii=False,indent=2)
            elif line:
                if line in ("/pause","/resume"):
                    if p["paused"]==(line=="/pause"):
                        continue
                    base.update(action="pause",paused=line=="/pause")
                elif line=="/peer":
                    base.update(action="peer",online=not p["online"])
                elif line=="/lock":
                    base.update(action="lock")
                elif line==f"/approve R{p['draft']:02d}":
                    base.update(action="approve")
                elif line=="/accept" and p["stage"]=="final":
                    base.update(action="finish",accept=True)
                elif line.startswith("/"):
                    info="当前没有这个命令。"
                    continue
                else:
                    base.update(action="say",text=line)
                call(port,key,"action",base)
        except (ValueError,IndexError) as e:
            info=str(e)


def team_tui(port,key):
    pid=""
    info=""
    while True:
        state=call(port,key,"room?id="+pid)
        p=state["project"]
        if sys.stdout.isatty():
            print("\033[2J\033[H",end="")
        print("  BeagleAgent "+state["release"]+"  ·  归档 "+state["archive"]["state"]+"  ·  "+("API 优先" if state["credits"]["active"] else "订阅"))
        print("  /agents   /dm 成员   /group 模式 群名 成员1 成员2   /new 课题")
        print("  /list   /switch 编号   /quit   回车刷新")
        if p:
            print("  "+p["title"]+"  ·  "+team.STAGES[p["stage"]]+f"  R{p['round']:02d}")
            for m in p["messages"][-9:]:
                name=m.get("name","你")
                print("  "+name+" · "+m["label"]+"  "+m.get("stance","")+"\n  "+m["text"])
            if p["stage"]=="chat":
                print("  "+state["modes"][p["mode"]]+" · "+"、".join(c["name"] for c in p["team"].values()))
                print("  /stop  /interrupt 新指令  /queue 待发消息  /pause  /resume   "+("/handoff 成员" if p["kind"]=="direct" else "/mode 模式   @成员 提问"))
            else:
                print("  /brief  /review  /pause  /resume  /revise 意见   @Claude @Gemini 提问")
            if p["paused"]:
                print("  已暂停。"+p["issue"])
            elif p["queue"]:
                print("  进行中  "+" · ".join(team.member_name(p,j["role"])+j["task"] for j in p["queue"]))
            elif p["stage"]=="draft":
                print("  /lock  确认锁定并开始讨论，修改草案请用网页。")
            elif p["stage"]=="review":
                print(f"  /approve R{p['round']:02d}  仅采纳方案，不运行实验。")
        if info:
            print(info)
        line=input("  › ").strip()
        info=""
        if line=="/quit":
            return
        try:
            if not line:
                continue
            cards=state["contacts"]
            def lookup(name):
                agent=next((k for k,c in cards.items() if c["name"].casefold()==name.casefold()),None)
                if not agent:
                    raise ValueError("成员不在通讯录中，请输入 /agents 检查名称。")
                return agent
            if line=="/agents":
                info="\n".join(f'{c["name"]} · {c["job"]} · {c["model"]} · {c["effort"]} · '+
                    ("Server2 / "+c["engine"] if c.get("engine","local")!="local" else "Windows") for c in cards.values())
                info+="\n"+"   ".join(k+" "+v for k,v in state["modes"].items() if k not in ("research","direct"))
                continue
            if line=="/list":
                info="\n".join(str(i+1)+"  "+q["title"] for i,q in enumerate(state["projects"]))
                continue
            if line.startswith("/switch "):
                pid=state["projects"][int(line.split()[1])-1]["id"]
                continue
            if line.startswith("/dm "):
                msg=dict(action="open_chat",mode="direct",members=[lookup(line[4:].strip())])
            elif line.startswith("/group "):
                args=line.split()
                lab.require(len(args)>=5 and args[1] not in ("direct","research"),"请输入 /group 模式 群名 成员1 成员2，首位为负责人。")
                msg=dict(action="open_chat",mode=args[1],title=args[2],members=[lookup(n) for n in args[3:]])
            elif line.startswith("/new "):
                members=["pi","dev","critic","gemini","check"]
                lab.require(all(k in cards for k in members),"预设团队已变更，请在网页选择科研成员。")
                msg=dict(action="open_chat",mode="research",members=members,lead="pi",
                         builder="dev",verifier="check",topic=line[5:])
            elif not p:
                info="请输入 /new 和课题，开始拟稿。"
                continue
            else:
                msg=dict(id=pid,ticket=p["ticket"],seq=p["seq"],round=p["round"])
                if line in ("/brief","/review"):
                    info=p["brief"] if line=="/brief" else p["proposal"]+"\n"+"\n".join(
                        team.member_name(p,r)+" · "+v["stance"]+"  "+v["text"] for r,v in p["votes"].items())
                    continue
                if line.startswith("/handoff ") and p.get("kind")=="direct":
                    msg.update(action="configure",mode="direct",members=[lookup(line[9:].strip())])
                elif line.startswith("/mode ") and p.get("kind")=="group":
                    msg.update(action="configure",mode=line[6:].strip(),title=p["title"],lead=p["lead"],members=list(p["team"]))
                elif line in ("/stop","/stop_turn"):
                    msg.update(action="stop_turn" if p["stage"]=="chat" else "pause")
                elif line.startswith(("/interrupt ","/queue ")) and p["stage"]=="chat":
                    msg.update(action="interrupt" if line.startswith("/interrupt ") else "say",text=line.split(" ",1)[1])
                elif line in ("/pause","/resume","/lock"):
                    msg.update(action=line[1:])
                elif line.startswith("/revise "):
                    msg.update(action="revise",text=line[8:])
                elif line==f"/approve R{p['round']:02d}":
                    msg.update(action="approve",round=p["round"])
                elif line.startswith("/"):
                    info="不支持该指令。"
                    continue
                else:
                    msg.update(action="say",text=line)
            pid=call(port,key,"talk",msg)["project"]["id"]
        except (ValueError,IndexError) as exc:
            info=str(exc)


def main():
    if sys.stdout and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser(description="BeagleAgent · 本地科研协作工作台")
    parser.add_argument("mode",choices=["ui","tui","status","lab-tui"],nargs="?",default="tui")
    parser.add_argument("--port",type=int,default=DEFAULT_PORT)
    parser.add_argument("--open",action="store_true",help="启动服务后在默认浏览器打开工作台")
    parser.add_argument("--local",action="store_true",help="独立运行，不连接 SSH，不在本机保存会话")
    opts=parser.parse_args()
    key=os.environ.get("BEAGLE_ACCESS_KEY","")
    if opts.mode=="ui":
        serve(opts.port,key,opts.open,standalone=opts.local)
        return
    try:
        if opts.mode=="status":
            room=call(opts.port,key,"room")
            print(serialize(dict(release=room.get("release","0.5"),archive=room.get("archive"),credits=room.get("credits"),
                                 cli=room["info"]["version"],ready=room["info"]["ready"],
                                 agy=room["info"].get("agy"),server2={k:{f:v.get(f) for f in ("ready","version","error")}
                                  for k,v in room["info"].get("server2",{}).items()},projects=len(room["projects"]))))
        elif opts.mode=="lab-tui":
            tui(opts.port,key)
        else:
            team_tui(opts.port,key)
    except (EOFError,KeyboardInterrupt):
        return
    except (URLError,ValueError) as e:
        sys.exit(f"未连接工作台。请先运行 python -B beagleagent.py ui。{e}")


if __name__=="__main__":
    main()
