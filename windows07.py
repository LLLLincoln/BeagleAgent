"""Local UI and optional subscription worker. Server2 owns the scheduler."""
import json
import subprocess
import threading
import time
import quota09
import webbrowser

import agy_link
import archive
import codex_link
import credits
import custom08
from desktop_quota import share_codex,public_meter
import team
from lab import require,unique


class RPC:
    def __init__(self):
        self.lock=threading.Lock()
        self.proc=None

    def _drop(self):
        proc,self.proc=self.proc,None
        if proc:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()

    def close(self):
        with self.lock:
            self._drop()

    def call(self,op,**fields):
        raw=archive.encode(dict(op=op,**fields))
        require(len(raw)<=1200000,"单次请求过大，请减少选中的内容。")
        with self.lock:
            timer=None
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self._drop()
                    self.proc=subprocess.Popen(archive.command("hub"),stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=codex_link.HIDDEN,
                        env=codex_link.system_env())
                proc=self.proc
                timer=threading.Timer(80,proc.kill)
                timer.daemon=True
                timer.start()
                proc.stdin.write(raw)
                proc.stdin.flush()
                line=proc.stdout.readline(40*1024*1024)
                if not line.endswith(b"\n"):
                    raise OSError
                data=json.loads(line)
                if not isinstance(data,dict) or not ("error" in data or "result" in data):
                    raise OSError
            except (OSError,ValueError):
                self._drop()
                # No automatic replay of a write whose outcome is unknown.
                raise ValueError("Server2 连接中断，正在重连。请核对进度后再提交。") from None
            finally:
                if timer:
                    timer.cancel()
        if "error" in data:
            raise ValueError(data["error"])
        return data["result"]


class Bridge:
    archive=None

    def __init__(self,address,rpc=None,background=True):
        self.address=address
        self.peer=unique()
        self.version=""
        self.rpc=rpc or RPC()
        self.drive=self
        self.grant=credits.Grant()
        self.custom=custom08.Providers()
        self.stop=threading.Event()
        self.running={}
        self.lock=threading.RLock()
        self.info=None
        self.cached_meter={}
        self.sent=None
        self.probing=threading.Lock()
        self.next_probe=0
        self.service=None
        self.thread=threading.Thread(target=self._loop,daemon=True)
        if background:
            self.thread.start()

    def probe(self):
        if not self.probing.acquire(blocking=False):
            return
        try:
            info=codex_link.probe()
            info["shared_codex"]=share_codex()
            info["agy"]=agy_link.probe()
            info["models"].update(info["agy"].get("models",{}))
            with self.lock:
                self.info=dict(info,external=self.custom.public())
                self.quota_source=info
            def update(name,report):
                with self.lock:
                    if not self.stop.is_set() and self.quota_source is info:
                        self.info=quota09.add(self.info,name,report)
            quota09.local_reports(info,update)
        except Exception:
            self.info=dict(ready=False,version="",error="请重新检测 Windows CLI。",agy={"ready":False})
        finally:
            self.next_probe=time.monotonic()+codex_link.DISCOVERY_TTL
            self.probing.release()

    def _view(self,result):
        if "rev" in result:
            info=result.get("info") or {}
            codex=(info.get("server2") or {}).get("codex") or {}
            self.cached_meter=(public_meter(codex.get("quota")) if info.get("shared_codex") is True
                               and codex.get("ready") is True else {})
            self.version=result["rev"]
            result["credits"]=self.grant.status()
            result["local_history"]=True
        return result

    def shared_meter(self):
        return public_meter(self.cached_meter) if share_codex() else {}

    def snapshot(self,pid="",seen=""):
        return self._view(self.rpc.call("room",id=pid,rev=seen))

    def image(self,pid,index,number):
        return self.rpc.call("image",id=pid,index=index,number=number)

    def perform(self,msg):
        require(not credits.SECRET.search(json.dumps(msg,ensure_ascii=False)),
                "含有疑似密钥，未发送至 Server2。")
        if msg.get("action")=="check":
            threading.Thread(target=self.probe,daemon=True).start()
        self.custom.before(msg)
        response=self._view(self.rpc.call("talk",message=msg))
        self.custom.after(msg,response)
        return response

    def notify(self,params):
        return self.rpc.call("notify",params=params)

    def phone(self,params):
        return self.rpc.call("phone",params=params)

    def provider(self,params):
        require(not self.rpc.call("status")["active"],"请等待当前发言结束。")
        self.custom.configure(params)
        with self.lock:
            self.info=dict(self.info or {},external=self.custom.public())
            self.sent=None
        self.tick()
        return self.custom.public()

    def set_credits(self,params):
        require(not self.rpc.call("status")["active"],"请等待当前发言结束。")
        self.grant.set(params)
        self.sent=None
        self.tick()
        return self.grant.status()

    def check_key(self,params):
        return self.grant.check_key(params)

    def connect(self,params):
        raise ValueError("请在 Server2 终端直接运行 Beagle --drive。Windows 不接收云盘凭据。")

    def _turn(self,task,cancel):
        try:
            model,effort=task["model"],task["effort"]
            info=self.info or {}
            require(task["kind"] in ("local","grant","external") and isinstance(task["prompt"],str)
                    and 0<len(task["prompt"])<=180000 and not credits.SECRET.search(task["prompt"])
                    and type(task["planning"]) is bool,"无效的本地请求。")
            args=(task["prompt"],model,effort,cancel)
            opts={}
            if "images" in task:
                require(task["kind"]=="local","截图限订阅通道。")
                opts["images"]=team.images09.validate(task["images"])
            if task["kind"]=="external":
                raw,usage=self.custom.turn(task["project"],task["member"],*args,planning=task["planning"])
                result=dict(raw=raw,usage=usage)
            elif task["kind"]=="grant":
                require(model in credits.RATES,"不支持的 API 模型。")
                reply,channel=self.grant.attempt(*args,planning=task["planning"])
                result=dict(reply=reply,channel=channel)
            else:
                require(effort in info.get("models",{}).get(model,()),"请重新选择本机模型。")
                raw,usage=team.route(*args,planning=task["planning"],**opts)
                result=dict(raw=raw,usage=usage)
            if credits.SECRET.search(json.dumps(result,ensure_ascii=False)):
                result=dict(error="回复含有疑似密钥，已拦截。")
        except codex_link.Unavailable as exc:
            result=dict(error=str(exc))
        except Exception:
            result=dict(error="Windows 调用未成功，请核对模型和登录状态。")
        try:
            if not cancel.is_set() and not self.stop.is_set():
                self.rpc.call("result",peer=self.peer,id=task["id"],result=result)
        except ValueError:
            pass
        finally:
            with self.lock:
                self.running.pop(task["id"],None)

    def tick(self):
        with self.lock:
            if self.stop.is_set():
                return
            info=self.info
            params={"info":info} if info and self.sent is not info else {}
            msg=self.rpc.call("poll",peer=self.peer,grant=self.grant.status()["active"],direct_vision=True,**params)
            self.sent=info if self.service==msg["service"] or params else None
            self.service=msg["service"]
            if msg["open"]=="workspace":
                threading.Thread(target=webbrowser.open,args=(self.address,),daemon=True).start()
            for ident,cancel in self.running.items():
                if ident not in msg["live"]:
                    cancel.set()
            for task in msg["tasks"]:
                if task["id"] not in self.running and len(self.running)<4:
                    cancel=self.running[task["id"]]=threading.Event()
                    threading.Thread(target=self._turn,args=(task,cancel),daemon=True).start()

    def _loop(self):
        while not self.stop.is_set():
            try:
                if time.monotonic()>=self.next_probe and not self.probing.locked():
                    threading.Thread(target=self.probe,daemon=True).start()
                self.tick()
                self.stop.wait(.85)
            except Exception:
                self.sent=None
                self.stop.wait(3)

    def close(self):
        self.stop.set()
        with self.lock:
            for cancel in self.running.values():
                cancel.set()
        try:
            self.rpc.call("detach",peer=self.peer)
        except ValueError:
            pass
        self.grant.set({"clear":True})
        self.custom.close()
        self.rpc.close()
