"""Optional, isolated HTTPS smoke test. No access to the resident workspace or real models."""
import http.client
import json
from pathlib import Path
import secrets
import sys
import time
from urllib.parse import urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import team
from server2.mobile09 import Gateway


def probe():
    codex={"gpt-6.3-astra":["medium","max"]}
    return dict(ready=False,models=codex,agy=dict(ready=False),
        server2={"codex":dict(ready=True,models=codex),
                 "agy":dict(ready=True,models={"gemini-4-neon":["xhigh"]})})


def echo(*args,**kwargs):
    return json.dumps(dict(stance="讨论",text="SYNTHETIC RECEIPT")),{}


def example():
    room=team.Room(echo,probe)
    room.remote_runner=echo
    room.defer_local=lambda:True
    p=room.perform(dict(action="open_chat",title="Synthetic only",mode="discussion",
                        members=["s2_codex","s2_agy"]))["project"]
    return room,Gateway(room,lambda:False),p["id"]


def request(link,payload=None,cookie=""):
    headers={"Origin":"https://"+link.netloc,"Content-Type":"application/json",
             "X-Beagle-Mobile":"09","Cookie":cookie}
    conn=http.client.HTTPSConnection(link.netloc,timeout=8)
    try:
        conn.request("GET" if payload is None else "POST",link.path,
                     None if payload is None else json.dumps(payload),headers)
        response=conn.getresponse()
        content=response.read(120000)
        status=response.status
        session=response.getheader("Set-Cookie","").split(";")[0]
        return status,json.loads(content) if status==200 and payload else {},session
    finally:
        conn.close()


def verify():
    room,api,pid=example()
    stage="startup"
    try:
        api.admin(dict(action="start",confirm=True))
        expiry=time.monotonic()+53
        while not api.origin and not api.problem and time.monotonic()<expiry:
            time.sleep(.5)
        if not api.origin:
            return "temporary endpoint unavailable"
        link=urlsplit(api.admin(dict(action="issue",id=pid,confirm=True))["link"])
        stage="HTTPS"
        until=time.monotonic()+42
        while time.monotonic()<until:
            try:
                if request(link)[0]==200:
                    break
            except (OSError,http.client.HTTPException):
                pass
            time.sleep(2)
        else:
            return "HTTPS unavailable"
        stage="pairing"
        status,view,cookie=request(link,dict(action="pair",code=link.fragment))
        if status!=200 or not cookie or view.get("desktop") is not False:
            return "pairing not confirmed"
        if request(link,dict(action="pair",code=link.fragment))[0]!=403:
            return "replay check failed"
        stage="messaging"
        send=dict(action="say",seq=view["seq"],version=view["version"],
                  nonce=secrets.token_hex(16),text="@S2-Codex synthetic")
        if request(link,send,cookie)[0]!=200:
            return "message not confirmed"
        until=time.monotonic()+5
        while room.active and time.monotonic()<until:
            time.sleep(.05)
        status,view,_=request(link,dict(action="read"),cookie)
        if status!=200 or view["messages"][-1]["text"]!="SYNTHETIC RECEIPT":
            return "receipt not confirmed"
        stage="revocation"
        api.admin(dict(action="revoke",device=link.path.split("/")[2]))
        if request(link,dict(action="read"),cookie)[0]!=403:
            return "revocation not confirmed"
        return "PASS HTTPS, one-use, offline echo and revoke"
    except Exception as exc:
        return stage+" "+type(exc).__name__
    finally:
        api.close()
        room.close()


if __name__=="__main__":
    print("Mobile check:",verify(),flush=True)
