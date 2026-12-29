"""Server2 SSH terminal only. Google device authorization, no local HTTP listener."""
import getpass
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import stat
import struct
import sys
import time
from urllib.parse import urlencode

HOME=Path.home()
DATA=HOME/".local/share/beagleagent"
APP=DATA/"release07"
CLIENT=HOME/".config/beagleagent/google-device.json"
STORE=DATA/"google-drive-07.json"
GRANT="urn:ietf:params:oauth:grant-type:device_code"
import drive


def check(ok,reason):
    if not ok:
        raise RuntimeError(reason)


def private(path):
    info=path.lstat()
    check(path.resolve()==path and info.st_uid==os.getuid() and not info.st_mode&0o077,
          "请先检查 BeagleAgent 目录或文件权限。")
    return info


def write_private(path,data):
    tmp=path.with_name(".beagle-"+secrets.token_hex(10))
    with os.fdopen(os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp,path)


def read_private(path):
    info=private(path)
    check(stat.S_ISREG(info.st_mode) and info.st_size<=16384,"配置文件不符合要求。")
    return json.loads(path.read_bytes())


def validate(client):
    ident,secret=client["client_id"],client["client_secret"]
    check(re.fullmatch(r"\d+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com",ident)
          and re.fullmatch(r"[A-Za-z0-9_-]{12,160}",secret),"应用信息格式无效。")
    return dict(client_id=ident,client_secret=secret)


def credentials():
    if CLIENT.exists():
        client=read_private(CLIENT)["installed"]
        return validate(client)
    if STORE.exists():
        return validate(read_private(STORE)["credentials"])
    raise RuntimeError("Google Drive 连接尚未由部署者启用。")


def google(path,params):
    conn=http.client.HTTPSConnection("oauth2.googleapis.com",timeout=20)
    try:
        conn.request("POST",path,urlencode(params).encode(),{"Content-Type":"application/x-www-form-urlencoded"})
        response=conn.getresponse()
        data=json.loads(response.read(65536))
        if response.status!=200:
            return {"error":data.get("error","unknown")}
        return data
    finally:
        conn.close()


def authorize(client,post=google,clock=time.monotonic,sleep=time.sleep,show=print):
    flow=post("/device/code",dict(client_id=client["client_id"],scope=drive.SCOPE))
    check("error" not in flow,"Google 拒绝设备码申请。请核对设备类型、客户端 ID 和 Drive API。")
    url=flow.get("verification_url") or flow.get("verification_uri")
    code=flow["user_code"]
    check(url in ("https://www.google.com/device","https://google.com/device","https://accounts.google.com/device")
          and re.fullmatch(r"[A-Za-z0-9-]{4,30}",code),"Google 验证地址或设备码异常。")
    deadline=clock()+min(int(flow["expires_in"]),1800)
    interval=max(5,int(flow.get("interval",5)))
    show("手机打开 "+url+"  输入 "+code)
    show("确认 BeagleAgent 授权后，Server2 自动同步新会话。请勿分享设备码。")
    while clock()+interval<deadline:
        sleep(interval)
        token=post("/token",dict(client,device_code=flow["device_code"],grant_type=GRANT))
        err=token.get("error")
        if err=="authorization_pending":
            continue
        if err=="slow_down":
            interval+=5
            continue
        if err in ("expired_token","invalid_grant"):
            break
        check(err!="access_denied","你已取消授权。")
        check(not err,"Google 拒绝授权。请检查应用类型、测试用户和客户端信息。")
        check(token.get("access_token") and token.get("refresh_token") and token.get("scope")==drive.SCOPE
              and token.get("token_type","").lower()=="bearer","没有获得仅限 drive.file 的离线权限。")
        token["deadline"]=clock()+int(token["expires_in"])-90
        return token
    raise RuntimeError("设备码已过期。请重新运行 Beagle --drive。")


def idle(status):
    archive=status["archive"]
    quiet=(archive["state"]=="ready" and archive["pending"]==0) or archive["state"]=="drive_error"
    return status["release"]=="0.7" and status["active"]==0 and quiet and status["drive"]["state"]!="authorizing"


def reload_idle(call,initial):
    """Load the new server credential at a quiet boundary, never signal a PID by name."""
    import fcntl
    with (DATA/"start07.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as channel:
            channel.settimeout(5)
            channel.connect(str(DATA/"hub07.sock"))
            pid,uid,_=struct.unpack("3i",channel.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            check(uid==os.getuid() and pid>1,"无法确认服务归属。")
            handle=os.pidfd_open(pid)
            try:
                channel.sendall(b'{"op":"status"}\n')
                with channel.makefile("rb") as stream:
                    current=json.loads(stream.readline(65536))["result"]
                check(current["service"]==initial["service"] and idle(current),
                      "服务忙，已保存授权，未重启。请在空闲时重试。")
                signal.pidfd_send_signal(handle,signal.SIGTERM)
            finally:
                os.close(handle)
        deadline=time.monotonic()+20
        with (DATA/"writer.lock").open("a") as writer:
            while True:
                try:
                    fcntl.flock(writer,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    check(time.monotonic()<deadline,"等待服务退出超时。")
                    time.sleep(.15)
    deadline=time.monotonic()+100
    while time.monotonic()<deadline:
        state=call({"op":"status"})["drive"]
        if state["state"]!="authorizing":
            check(state["state"]=="ready" and state["saved_client"] and not state["problem"],
                  "授权已保存，云端目录确认未完成。请检查 Beagle --status。")
            return
        time.sleep(1)
    raise RuntimeError("授权已保存，等待云端目录确认超时。")


def run(call):
    import fcntl
    with (DATA/"device07.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        initial=call({"op":"status"})
        state=initial["drive"]
        if state["state"]=="ready" and not state["problem"]:
            print("Server2 已连接 Google Drive。")
            return
        if STORE.exists() and state["state"]=="off":
            reload_idle(call,initial)
        else:
            check(idle(initial),"请等待现有任务和归档完成后再登录。")
            check(sys.stdin.isatty() and sys.stdout.isatty(),"请使用 SSH 终端执行 Beagle --drive。")
            client=credentials()
            token=authorize(client)
            target=drive.Client(state.get("folder",""),client,token)
            payload=dict(credentials=client,refresh_token=token["refresh_token"],folder=target.folder,client_type="device")
            write_private(STORE,json.dumps(payload).encode())
            reload_idle(call,initial)
        print("Server2 已连接 Google Drive · BeagleAgent / logs。仅归档新会话。")
