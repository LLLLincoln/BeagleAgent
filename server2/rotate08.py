"""One interactive Server2 credential change. Run with python3 -I -B on the owner TTY."""
import getpass
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import time
import warnings

def require(ok):
    if not ok:
        raise ValueError("precondition")


def idle(status, saved):
    view = status["drive"]
    require(status["release"] == "0.8" and not status["active"]
            and status["archive"]["state"] == "ready" and not status["archive"]["pending"]
            and view["transport"] == "rclone" and view["saved_client"] and view["state"] == "ready"
            and not view["problem"] and not view["pending"] and view["folder"] == saved["folder"]
            and view["epoch"] == saved["epoch"])


def switch(device, login, call, old, updated, other):
    # The rollback copy is held only in process memory, never in a sidecar file.
    original = login.STORE.read_bytes()
    require(json.loads(original) == old)
    alternate = None
    if other:
        alternate = device.CLIENT.read_bytes()
        require(json.loads(alternate) == other)
    try:
        if other:
            copy = dict(other, installed=dict(other["installed"], **updated["credentials"]))
            device.write_private(device.CLIENT, json.dumps(copy).encode())
        device.write_private(login.STORE, json.dumps(updated).encode())
        login.activate(call)
        require(device.read_private(login.STORE) == updated)
        view = call({"op": "status"})["drive"]
        require(view["folder"] == old["folder"] and view["epoch"] == old["epoch"]
                and view["state"] == "ready" and not view["problem"])
    except BaseException:
        device.write_private(login.STORE, original)
        if alternate is not None:
            device.write_private(device.CLIENT, alternate)
        for _ in range(90):
            if call({"op": "status"})["drive"]["state"] != "authorizing":
                login.activate(call)
                break
            time.sleep(1)
        raise


def rotate(device, login, transport, call):
    phase = 21
    try:
        old = device.read_private(login.STORE)
        before = device.validate(old["credentials"])
        require(old["workspace"] and old["refresh_token"])
        status = call({"op":"status"})
        idle(status, old)
        other = None
        if device.CLIENT.exists():
            extra = device.read_private(device.CLIENT)
            if extra["installed"]["client_id"] == before["client_id"]:
                other = extra
        phase = 22
        print("Server2 · BeagleAgent 0.8   |   Rotate the existing device client only")
        print("仅粘贴一次新的 Client secret，回车后按提示用电脑确认。不显示输入。", flush=True)
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            value = getpass.getpass("NEW Client secret: ").strip()
        client = device.validate(dict(client_id=before["client_id"], client_secret=value))
        require(not secrets.compare_digest(before["client_secret"], client["client_secret"]))
        phase = 23
        def show(line):
            print(line.replace("手机打开", "在电脑浏览器打开"), flush=True)
        token = device.authorize(client, show=show)
        phase = 24
        require(int(token.get("refresh_token_expires_in", 31536000)) > 604800)
        require(not secrets.compare_digest(token["refresh_token"], old["refresh_token"]))
        new = dict(old, credentials=client, refresh_token=token["refresh_token"])
        phase = 25
        renewed = transport.renew(new)
        new["refresh_token"] = renewed["refresh_token"]
        phase = 26
        target = transport.Client(old["folder"], client, renewed, create=False)
        target.workspace, target.epoch = old["workspace"], old["epoch"]
        target.guard()
        phase = 27
        current = call({"op":"status"})
        require(current["service"] == status["service"])
        idle(current, old)
        require(device.read_private(login.STORE) == old)
        phase = 28
        switch(device, login, call, old, new, other)
        print("Server2 已更新并验证新凭据，原 Drive 目录和工作空间未变。", flush=True)
        return 0
    except (Exception, KeyboardInterrupt):
        print("未完成。保留原 Google 密钥，请只报告步骤编号。Step", phase, flush=True)
        return phase
