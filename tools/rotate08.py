"""Offline regression helper for an in-memory RPC."""
import time

def check(ok,message):
    if not ok:
        raise SystemExit(message)


def verify(rpc, create):
    title = "【0.8 测试】正式版密钥轮换 · 自动备份"
    def status():
        s = rpc.call("status")
        d = s["drive"]
        check(s["release"] == "0.8" and d["state"] == "ready" and d["saved_client"]
              and d["scope"].endswith("drive.file") and d["transport"] == "rclone" and not d["problem"]
              and not s["active"] and s["archive"]["state"] == "ready", "Drive or coordinator is not ready.")
        return s
    initial = status()
    prev = initial["drive"]
    projects = rpc.call("room")["projects"]
    tests = [p for p in projects if p["title"] == title]
    check(len(tests) <= 1, "Unexpected duplicate. Stopped.")
    if not tests:
        check(create and not prev["pending"], "No existing test or queue still busy.")
        test = rpc.call("talk", message={"action":"open_chat", "title":title,
                        "mode":"direct", "members":["s2_codex"]})["project"]
        check(not test["messages"] and test["calls"] == 0, "Unexpected test content.")
        print("One new empty direct chat created. No model call.", flush=True)
    else:
        test = tests[0]
        print("Read-only verification of existing rotation test.", flush=True)
    check(test["kind"] == "direct" and test["storage"] == "drive", "Not a backed-up DM.")
    end = time.monotonic() + 240
    while time.monotonic() < end:
        s = status()
        d = s["drive"]
        check(d["folder"] == prev["folder"] and d["epoch"] == prev["epoch"]
              and s["legacy"] == initial["legacy"] and s["service"] == initial["service"], "Identity changed.")
        if not d["pending"] and not s["archive"]["pending"]:
            check(d["count"] == prev["count"] + int(not tests) and
                  (tests or d["revision"] > prev["revision"]), "Unexpected backup version.")
            proof = rpc.call("verify_cloud", id=test["id"])
            check(proof["verified"] and proof["kind"] == "direct" and proof["revision"] == d["revision"]
                  and proof["messages"] == 0 and proof["calls"] == 0, "Cloud readback failed.")
            print("Drive verified. Revision", int(proof["revision"]), "bytes", proof["size"],
                  "Drive sessions", d["count"], "legacy", s["legacy"], "pending 0, model calls 0.")
            return
        time.sleep(2)
    raise SystemExit("Backup still pending. Do not replay.")
