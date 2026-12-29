"""In-memory archive test helper, provided with a fake RPC by test_v08."""
import time

DM="【0.8 测试】Server2 离线归档"
GROUP="【0.8 测试】空群聊归档"


def check(ok,message):
    if not ok:
        raise SystemExit(message)


def validate(s):
    check(s["release"]=="0.8" and s["drive"].get("transport")=="rclone","0.8 is not running.")
    check(s["drive"]["state"]=="ready" and s["drive"]["saved_client"] and not s["drive"]["problem"],
          "Server2 Drive authorization or readback is not ready.")
    check(s["agents"].get("codex") and s["agents"].get("agy"),"Required subscription CLI unavailable.")


def settled(rpc,service,legacy,delay=120):
    end=time.monotonic()+delay
    while time.monotonic()<end:
        s=rpc.call("status")
        check(s["service"]==service and not s["desktop"] and s["legacy"]==legacy,"Service or session boundary changed.")
        if not s["active"] and not s["drive"]["pending"] and not s["archive"]["pending"] and s["archive"]["state"]=="ready":
            validate(s)
            return s
        time.sleep(2)
    raise SystemExit("Timed out. Inspect archive status before retrying. No replay.")


def run(rpc,verify_only):
    s=rpc.call("status")
    validate(s)
    check(not s["active"] and not s["archive"]["pending"] and not s["drive"]["pending"] and s["archive"]["state"]=="ready",
          "Archive or agent busy. No test started.")
    service,legacy,count=s["service"],s["legacy"],s["drive"]["count"]
    if not verify_only:
        time.sleep(1)
        settled(rpc,service,legacy)
    projects=rpc.call("room")["projects"]
    old=[p for p in projects if p["title"] in (DM,GROUP) or p["title"].endswith(" · "+DM)]
    if not verify_only:
        check(not old,"Test already exists. No second model call.")
        p=rpc.call("talk",message=dict(action="open_chat",mode="direct",members=["s2_codex"],title=DM))["project"]
        check(p["storage"]=="drive" and not p["messages"],"Unexpected DM state.")
        settled(rpc,service,legacy)
        rpc.call("talk",message=dict(action="say",id=p["id"],ticket=p["ticket"],seq=p["seq"],
            text=DM+"\n虚构算术测试。2+3 等于几？只回答数字，不调用工具。",
            overrides={"s2_codex":dict(model="gpt-6-luna",effort="medium")}))
        rpc.close()
        print("No Windows bridge or verification connection for 20 seconds.",flush=True)
        time.sleep(20)
        settled(rpc,service,legacy,240)
        g=rpc.call("talk",message=dict(action="open_chat",mode="discussion",members=["s2_codex","s2_agy"],
                                          title=GROUP))["project"]
        done=settled(rpc,service,legacy)
        check(done["drive"]["count"]==count+2 and done["drive"]["pending"]==0,"Unexpected cloud count.")
        print("Server2 service unchanged. Legacy:",legacy,"Cloud delta: 2. Pending: 0.")
        old=[p,g]
    check(len(old)==2 and all(p["storage"]=="drive" for p in old),"Expected the two test projects only.")
    for p in old:
        result=rpc.call("verify_cloud",id=p["id"])
        check(result["verified"] and result["kind"]==p["kind"],"Remote readback failed.")
        if p["kind"]=="direct":
            reply=rpc.call("room",id=p["id"])["project"]
            check(result["calls"]==1 and result["messages"]==2 and not reply["queue"]
                  and reply["messages"][-1].get("channel")=="subscription"
                  and reply["messages"][-1]["role"]=="s2_codex","Subscription reply not confirmed.")
        else:
            check(result["calls"]==0,"Unexpected group model invocation.")
        print(result["kind"],"verified",result["size"],"bytes,",result["messages"],"messages,",
              result["calls"],"subscription replies")
