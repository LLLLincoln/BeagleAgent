"""Phone confirmation for a Server2-owned Google device grant."""
import getpass
import json
import secrets
import sys
import time

import drive
import portable08 as fmt
from server2 import drive_login07 as device
from server2.rclone08 import Client


STORE=device.DATA/"google-drive-08.json"


def provision():
    print("首次设置一次。你的 Google Cloud 项目 → 受众 → In production")
    print("客户端类型须为「电视和输入功能受限的设备」。输入内容不回显。")
    print("https://console.cloud.google.com/auth/clients")
    ident=getpass.getpass("Client ID: ").strip()
    secret=getpass.getpass("Client secret: ").strip()
    return device.validate(dict(client_id=ident,client_secret=secret))


def login(state,client,initialize=False):
    token=device.authorize(client)
    old=device.read_private(STORE) if STORE.exists() else {}
    expected=old.get("folder") or state.get("folder","")
    device.check(expected or initialize,"仅允许显式初始化空白工作空间。")
    target=Client(expected,client,token,create=initialize and not expected)
    epoch=old.get("epoch","Epoch-000001_Server2_"+secrets.token_hex(4))
    workspace=old.get("workspace",secrets.token_hex(8))
    data=dict(credentials=client,refresh_token=token["refresh_token"],folder=target.folder,
              workspace=workspace,epoch=epoch)
    if not old:
        target.claim(workspace,epoch)
    else:
        target.workspace,target.epoch=workspace,epoch
        target.guard()
    device.write_private(STORE,json.dumps(data).encode())


def activate(call):
    # The resident must obtain a fresh access token itself to prove offline access.
    call({"op":"reload_drive"})
    end=time.monotonic()+180
    while time.monotonic()<end:
        view=call({"op":"status"})["drive"]
        if view["state"]!="authorizing":
            device.check(view["state"]=="ready" and view["saved_client"] and not view["problem"],
                         view["problem"] or "请稍后检查 Beagle --status。")
            return
        time.sleep(1)
    raise RuntimeError("等待 Drive 验证超时。请检查 Beagle --status。")


def run(call,initialize=False):
    import fcntl
    device.check(sys.stdin.isatty() and sys.stdout.isatty(),"请在 Server2 SSH 终端运行 Beagle --drive。")
    with (device.DATA/"device08.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        status=call({"op":"status"})
        state=status["drive"]
        device.check(status["release"]=="0.8" and not status["active"] and state["state"]!="authorizing",
                     "请在 0.8 任务空闲时再试。")
        if state["state"]=="ready" and not state["problem"]:
            print("Server2 已连接 Google Drive，无需重复授权。")
            return
        if STORE.exists() and state["state"]=="off":
            activate(call)
        else:
            device.check(STORE.exists() or (initialize and not state["count"]),
                         "未发现原授权，禁止自动初始化。首次使用请运行 Beagle --drive-init。")
            if STORE.exists():
                client=device.validate(device.read_private(STORE)["credentials"])
            elif device.CLIENT.exists():
                client=device.credentials()
            else:
                client=provision()
            try:
                login(state,client,initialize)
                activate(call)
            except (drive.DriveError,fmt.Invalid) as exc:
                raise RuntimeError(str(exc)) from None
        print("Server2 已验证 Google 离线续期。仅新建会话经 rclone 上传到 BeagleAgent。")
