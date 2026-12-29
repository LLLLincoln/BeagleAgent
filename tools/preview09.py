"""Loopback UI exercise with a fictional in-memory team. No SSH, provider or Drive."""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import team
import beagleagent
import quota09
from test_server2 import status
from server2.edge09 import PhoneHandler
from server2.mobile09 import Gateway
from server2.vision_sample import sample


def reply(*a,**kwargs):
    time.sleep(.7)
    return json.dumps(dict(stance="讨论",text="已收到你的补充，保留原有讨论范围。")),dict(vision_source="native") if kwargs.get("images") else {}


class Sample(team.Room):
    def __init__(self):
        super().__init__(reply,status)
        self.remote_runner=reply
        self.phone_api=Gateway(self,lambda:False)
        self.phone_api.online("https://synthetic-only.trycloudflare.com")
        for k,p in self.info["server2"].items():
            p["quota"]=quota09.result([quota09.row(300,72,time.time()+3500),
                                       quota09.row(10080,56,time.time()+123456)])
        p=self.perform(dict(action="open_chat",title="离线演示 · 预测误差",mode="discussion",
                       members=["s2_codex","s2_claude","s2_agy"]))["project"]
        self.current=p["id"]
        p=self.projects[self.current]
        team.post(p,"me","自由讨论","演示数据中三次预测误差为 1、2、0。可以说模型总会高估吗？",images=[sample()[0]])
        team.post(p,"s2_codex","首轮观点","平均误差为 1。第三次预测误差为 0，已经给出了一个反例。",model="gpt-6.3-astra",effort="max")
        team.post(p,"s2_claude","方法质疑","要估计未来的平均偏差，还需要知道这三个样本是怎么选的。",model="claude-opus",effort="high")

    def phone(self,params):
        return self.phone_api.admin(params)

    def snapshot(self,pid="",seen=""):
        s=super().snapshot(pid,seen)
        if "rev" in s:
            s.update(demo=True,mobile_access=False,model_discovery=1,desktop=False,release="0.8",resident=True)
        return s


class DesktopPreview(beagleagent.Handler):
    def do_POST(self):
        if self.path not in ("/talk","/image"):
            return self.send(403,{"error":"离线演示不支持连接服务、授权或导入私人资料。"})
        super().do_POST()


class Demo(PhoneHandler):
    def origin(self):
        return self.headers.get("Host")=="127.0.0.1:8811"

    def do_GET(self):
        if self.path=="/" and self.origin():
            info=room.phone(dict(action="issue",id=room.current,confirm=True))
            u=urlsplit(info["link"])
            self.send_response(302)
            self.send_header("Location",u.path+"#"+u.fragment)
            self.send_header("Cache-Control","no-store")
            self.end_headers()
        else:
            super().do_GET()

    def do_POST(self):
        if self.headers.get("Origin")=="http://127.0.0.1:8811":
            self.headers.replace_header("Origin",room.phone_api.origin)
        super().do_POST()


if __name__=="__main__":
    room=Sample()
    with beagleagent.WebServer(("127.0.0.1",8812),DesktopPreview) as desk:
        desk.key=""
        desk.room=room
        # Use only the preview port, no tunnel and no persistent session.
        with ThreadingHTTPServer(("127.0.0.1",8811),Demo) as browser:
            browser.api=room.phone_api
            for server in (browser,desk):
                threading.Thread(target=server.serve_forever,daemon=True).start()
            print("Offline demo (fictional replies, 6 minutes). Ctrl+C to quit.",flush=True)
            print("Desktop http://127.0.0.1:8812/#chat/"+room.current,flush=True)
            print("Mobile layout, same computer only http://127.0.0.1:8811/",flush=True)
            try:
                time.sleep(360)
            except KeyboardInterrupt:
                pass
            finally:
                desk.shutdown()
                browser.shutdown()
                room.close()
