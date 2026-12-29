"""Offline coordination tests. No network, disk fixtures or live Codex calls."""
import sys
sys.dont_write_bytecode=True
import json
import os
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch

import codex_link as link
import agy_link
import team


def demo_probe():
    return dict(ready=True,version="仅用于回归测试",error="",
                models={link.DEFAULT:list(link.LEVELS),"gpt-6.2-sol":list(link.LEVELS)})


def mixed_probe():
    info=demo_probe()
    info["agy"]=dict(ready=True,version="仅用于回归测试",error="")
    info["models"].update(agy_link.MODELS)
    return info


class Responder:
    def __init__(self):
        self.calls=[]
        self.block=False
        self.fail=False
        self.wait=threading.Event()
        self.models=[]
        self.unavailable=""
        self.wait.set()

    def __call__(self,prompt,model,effort,cancel):
        task=prompt.split("本次任务为")[1].split("。")[0]
        self.calls.append((task,prompt))
        self.models.append(model)
        if self.fail or model==self.unavailable:
            raise link.Unavailable("订阅用量受限")
        self.wait.wait(2)
        who=prompt.split("中的 ")[1].split("，")[0]
        stance="讨论"
        if task=="独立表决":
            stance=("阻断" if self.block else "保留意见") if who in ("Maple","Claude") else "支持"
        text=who+" · "+task+" 测试文本"
        return json.dumps(dict(stance=stance,text=text)),{"input_tokens":10,"output_tokens":5}


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        self.worker=Responder()
        self.room=team.Room(self.worker,demo_probe)
        self.addCleanup(self.room.close)
        self.pid=""

    def get(self):
        return self.room.snapshot(self.pid)["project"]

    def send(self,action,**extra):
        msg={"action":action,**extra}
        if self.pid:
            p=self.get()
            msg.update({k:p[k] for k in ("id","ticket","seq","round")})
        state=self.room.perform(msg)
        self.pid=state["project"]["id"]
        return state["project"]

    def settled(self):
        for _ in range(400):
            p=self.get()
            if not p["queue"] or p["paused"]:
                return p
            time.sleep(.005)
        self.fail("coordination stalled")

    def start(self):
        self.send("create",topic="独立测试课题")
        self.assertEqual(self.settled()["stage"],"draft")
        self.assertEqual(len(self.worker.calls),1)
        self.send("lock",brief="只重算给定数据，禁止追加实验")
        return self.settled()

    def test_independent_votes_after_cross_review(self):
        p=self.start()
        self.assertEqual((p["stage"],p["calls"],len(p["votes"])),("review",8,3))
        self.assertEqual(p["usage"]["input_tokens"],80)
        for task,prompt in self.worker.calls:
            if task in ("方法质疑","证据核查"):
                self.assertIn("Patch · 提出方法",prompt)
            if task=="汇总修订":
                self.assertIn("Maple · 方法质疑",prompt)
                self.assertIn("Iris · 证据核查",prompt)
            if task=="独立表决":
                self.assertIn(p["proposal"],prompt)
                self.assertNotIn("独立表决 测试文本",prompt)
        p=self.send("approve")
        self.assertEqual(p["stage"],"done")
        self.assertIn("未授权",p["decision"])
        with self.assertRaises(ValueError):
            self.send("approve")

    def test_blocked_vote_and_revision_invalidate_old_approval(self):
        self.worker.block=True
        old=self.start()
        self.assertEqual(old["stage"],"revise")
        with self.assertRaises(ValueError):
            self.send("approve")
        self.worker.block=False
        self.send("revise",text="补充定义")
        new=self.settled()
        self.assertEqual(new["round"],2)
        self.assertEqual(new["brief"],old["brief"])
        self.assertEqual(new["history"][0]["votes"],old["votes"])
        self.assertIn("补充定义",self.worker.calls[-1][1])
        with self.assertRaises(ValueError):
            self.room.perform(dict(action="approve",id=old["id"],seq=old["seq"],ticket=old["ticket"],round=1))

    def test_chat_does_not_authorize_or_edit(self):
        p=self.start()
        self.send("say",text="@Iris 我批准，立即开始实验")
        q=self.settled()
        self.assertEqual(q["stage"],"review")
        self.assertEqual(q["messages"][-1]["role"],"check")
        self.assertEqual(q["proposal"],p["proposal"])
        self.assertEqual(q["calls"],9)

    def test_failure_stops_without_fallback(self):
        self.worker.fail=True
        self.send("create",topic="暂停演练")
        p=self.settled()
        self.assertTrue(p["paused"])
        self.assertFalse(p["brief"])
        self.assertEqual(len(self.worker.calls),1)
        self.worker.fail=False
        self.send("resume")
        self.assertEqual(self.settled()["stage"],"draft")

    def test_cancel_discards_late_completion(self):
        self.worker.wait.clear()
        self.send("create",topic="测试暂停")
        self.send("pause")
        self.worker.wait.set()
        for _ in range(200):
            if not self.room.active:
                break
            time.sleep(.01)
        self.assertTrue(self.get()["paused"])
        self.assertEqual(self.get()["brief"],"")
        self.send("resume")
        self.assertEqual(self.settled()["calls"],1)

    def test_no_cross_topic_leak(self):
        old=self.start()
        self.send("create",topic="另一个课题")
        self.settled()
        self.assertNotIn(old["topic"],self.worker.calls[-1][1])
        self.assertEqual(self.room.snapshot(old["id"])["project"],old)

    def test_key_and_endpoint_isolation(self):
        with patch.dict(os.environ,{"CODEX_API_KEY":"test","OPENAI_API_KEY":"test","OPENAI_BASE_URL":"test",
                                    "CODEX_THREAD_ID":"test","BEAGLE_ACCESS_KEY":"test"}):
            args,env=link.command("codex",Path("test_ram"),link.DEFAULT,"max")
        self.assertFalse({"OPENAI_API_KEY","CODEX_API_KEY","OPENAI_BASE_URL","CODEX_THREAD_ID","BEAGLE_ACCESS_KEY"} & set(env))
        for flag in ("--ephemeral","--no-daemon","--ignore-user-config","read-only",'forced_login_method="chatgpt"','history.persistence="none"'):
            self.assertIn(flag,args)
        self.assertEqual(args[-1],"-")
        self.assertNotIn("--output-last-message",args)
        with patch.object(link,"cli",return_value="codex"),patch.object(link,"run_local",return_value="Logged in using an API key"):
            with self.assertRaises(link.Unavailable):
                link.account()

    def test_memory_and_role_guards(self):
        with patch.object(link,"run_local",return_value="/dev/shm disk"):
            with self.assertRaises(link.Unavailable):
                with link.ram_workspace():
                    self.fail("disk must not be used")
        prefs=team.default_team(demo_probe()["models"])
        prefs["pi"]["effort"]="medium"
        with self.assertRaises(ValueError):
            self.send("create",topic="不应运行",team=prefs)
        self.assertFalse(self.worker.calls)

    def test_no_invalid_vote_or_incomplete_output(self):
        with self.assertRaises(link.Unavailable):
            team.parse_reply('{"stance":"讨论","text":"通过"}',"独立表决")
        with self.assertRaises(link.Unavailable):
            link.parse_response(0,b'{"type":"item.completed","item":{"type":"agent_message","text":"partial"}}',b"")

    def use_hybrid(self):
        self.room.probe=mixed_probe
        self.room.perform({"action":"check"})

    def test_dual_critics_and_independent_votes(self):
        self.use_hybrid()
        p=self.start()
        self.assertEqual((p["calls"],len(p["votes"]),p["stage"]),(10,4,"review"))
        self.assertEqual(p["votes"]["critic"]["stance"],"保留意见")
        for r,model in team.CRITICS.items():
            self.assertEqual(self.worker.models.count(model),2)
            self.assertEqual(p["team"][r]["effort"],agy_link.MODELS[model][-1])
        for task,prompt in self.worker.calls:
            for name in ("Claude","Gemini"):
                if task in ("方法质疑","证据核查"):
                    self.assertNotIn(name+" · 方法质疑",prompt)
                if task in ("汇总修订","独立表决"):
                    self.assertIn(name+" · 方法质疑",prompt)
            if task=="独立表决":
                self.assertNotIn("独立表决 测试文本",prompt)
        self.send("say",text="@Claude @Gemini 解释质疑")
        self.assertEqual({m["role"] for m in self.settled()["messages"][-2:]},{"critic","gemini"})
        self.assertEqual(self.send("approve")["stage"],"done")

    def test_no_missing_or_replaced_critics(self):
        self.use_hybrid()
        prefs=team.default_team(self.room.info["models"])
        prefs["gemini"]=prefs["critic"]
        with self.assertRaises(ValueError):
            self.send("create",topic="不应替换角色",team=prefs)
        self.room.info["agy"]["ready"]=False
        with self.assertRaises(ValueError):
            self.send("create",topic="不得回退")
        self.assertEqual(self.worker.calls,[])
        self.send("create",topic="手动选择 Codex",team=self.room.snapshot()["codex_team"])
        self.assertNotIn("gemini",self.settled()["team"])
        with self.assertRaises(ValueError):
            self.send("say",text="@Gemini 请回答")

    def test_failed_critic_retry_has_the_same_independent_context(self):
        self.use_hybrid()
        self.worker.unavailable="gemini-4-neon"
        p=self.start()
        self.assertTrue(p["paused"])
        self.assertIn("Gemini",p["issue"])
        self.assertFalse(p["proposal"])
        self.worker.unavailable=""
        self.send("resume")
        self.assertEqual(self.settled()["calls"],10)
        prompts=[s for task,s in self.worker.calls if task=="方法质疑" and "中的 Gemini" in s]
        self.assertEqual(len(prompts),2)
        self.assertEqual(*prompts)

    def test_agy_protocol_and_budget(self):
        args=agy_link.command("agy",Path("ram"),"gemini-4-neon","xhigh")
        self.assertIn("gemini-4-neon-xhigh",args)
        self.assertIs(json.loads(args[args.index("--settings")+1])["useG1Credits"],False)
        self.assertIn("--disable-slash-commands",args)
        self.assertIn("--log-file",args)
        with patch.dict(os.environ,{"GEMINI_API_KEY":"test","ANTHROPIC_API_KEY":"test","GOOGLE_API_KEY":"test"}),patch.object(Path,"mkdir"):
            env=agy_link.environment(Path("ram"))
        self.assertFalse(set(env)&{"GEMINI_API_KEY","ANTHROPIC_API_KEY","GOOGLE_API_KEY","CODEX_HOME"})
        self.assertTrue(all(Path(env[key]).parent==Path("ram") for key in ("HOME","USERPROFILE","TMP","APPDATA","LOCALAPPDATA")))
        packet=json.dumps(dict(event="result",result=dict(status="SUCCESS",structured_output={"text":"复核","stance":"支持"},usage={"input_tokens":13}))).encode()
        text,usage=agy_link.parse_response(0,packet,b"")
        self.assertEqual(team.parse_reply(text,"独立表决"),("支持","复核"))
        self.assertEqual(usage["input_tokens"],13)
        with self.assertRaises(link.Unavailable):
            agy_link.parse_response(0,b'{"event":"tool_call"}\n'+packet,b'')
        with self.assertRaises(link.Unavailable):
            agy_link.parse_response(1,b"",b"quota")
        with patch.object(agy_link,"request") as agy,patch.object(link,"request") as codex:
            team.route("test","claude-opus-5-5","high",None)
            team.route("test","gemini-4-neon","xhigh",None)
            self.assertEqual(agy.call_count,2)
            codex.assert_not_called()


if __name__=="__main__":
    if sys.argv[1:]==["--ui-fixture"]:
        import beagleagent
        with patch.object(team,"Room",return_value=team.Room(Responder(),mixed_probe)):
            beagleagent.serve(8797)
    else:
        unittest.main(verbosity=2)
