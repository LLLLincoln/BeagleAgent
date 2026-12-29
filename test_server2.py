"""Offline tests exercise the public Room API and the SSH worker boundary."""
import json
import threading
import time
import unittest
from unittest.mock import patch

import team
from test_team import mixed_probe


def status():
    info=mixed_probe()
    info["server2"]={
        "codex":dict(ready=True,version="0.180.0",models={"gpt-6.3-astra":["medium","max"]}),
        "agy":dict(ready=True,version="1.6.4",models={"gemini-4-neon":["medium","xhigh"]}),
        "claude":dict(ready=True,version="2.1.358",models={"claude-opus":["medium","high"]})}
    return info


class MixedRoom(unittest.TestCase):
    def setUp(self):
        self.info=status()
        self.room=team.Room(probe=lambda:self.info)
        self.addCleanup(self.room.close)
        self.calls=[]
        def run(where):
            def respond(prompt,model,effort,cancel,**kw):
                self.calls.append((where,prompt,model,effort))
                return json.dumps(dict(stance="讨论",text=where+"的观点")),{}
            return respond
        for target,fn in [("team.link.request",run("local")),("team.remote_link.request",
                lambda engine,*args,**kw:run(engine)(*args,**kw))]:
            p=patch(target,side_effect=fn)
            p.start()
            self.addCleanup(p.stop)

    def chat(self,roles,mode="discussion",overrides=None):
        p=self.room.perform(dict(action="open_chat",members=roles,mode=mode,lead=roles[0]))["project"]
        self.room.perform(dict(action="say",id=p["id"],seq=p["seq"],ticket=p["ticket"],
                               text="虚构讨论",overrides=overrides or {}))
        for _ in range(200):
            p=self.room.snapshot(p["id"])["project"]
            if p["paused"] or not p["queue"]:
                return p
            time.sleep(.01)
        self.fail("pending work")

    def test_all_remote_providers_can_reply_to_local(self):
        p=self.chat(["pi","s2_codex","s2_agy","s2_claude"])
        self.assertFalse(p["paused"],p["issue"])
        self.assertEqual(len(self.calls),8)
        for engine in ("codex","agy","claude"):
            self.assertTrue(any(x==engine and "local的观点" in prompt for x,prompt,*_ in self.calls))
            self.assertIn(engine+"的观点",self.calls[-1][1])
            self.assertTrue(any(m.get("engine")==engine for m in p["messages"]))

    def test_offline_no_fallback(self):
        self.info["server2"]["claude"]["ready"]=False
        p=self.chat(["s2_claude"],"direct")
        self.assertTrue(p["paused"])
        self.assertEqual(self.calls,[])

    def test_override_does_not_change_host_or_blind_vendor(self):
        p=self.chat(["s2_codex"],"direct",{"s2_codex":dict(model="gpt-6.3-astra",effort="medium")})
        self.assertEqual(self.calls[0][0],"codex")
        self.assertEqual(p["messages"][-1]["engine"],"codex")
        with self.assertRaises(ValueError):
            self.chat(["pi","s2_codex"],"blind")
        with self.assertRaises(ValueError):
            self.chat(["s2_claude"],"direct",{"s2_claude":dict(model="claude-opus-5-5",effort="high")})

    def test_cannot_choose_ssh_destination(self):
        s=self.room.snapshot()
        with self.assertRaises(ValueError):
            self.room.perform(dict(action="save_contact",rev=s["rev"],card=dict(s["contacts"]["pi"],
                              name="bad",engine="other-host")))


class WorkerTests(unittest.TestCase):
    def test_provider_and_prompt_validation(self):
        from server2 import worker
        for m in ({"op":"shell"},{"op":"turn","engine":"other"},
                  {"op":"probe","command":"whoami"},
                  {"op":"turn","engine":"codex","model":"--help","effort":"high",
                   "planning":False,"prompt":"test"}):
            with self.assertRaises(ValueError):
                worker.dispatch(m,threading.Event())

    def test_claude_only_subscription(self):
        from server2 import worker
        self.assertFalse(worker.subscribed("claude",0,b'{"loggedIn":true,"authMethod":"api_key"}'))
        self.assertTrue(worker.subscribed("claude",0,b'{"loggedIn":true,"authMethod":"claude.ai","subscriptionType":"pro"}'))
        self.assertFalse(worker.subscribed("codex",0,b'Logged in using an API key'))
        self.assertFalse(worker.subscribed("agy",1,b''))
