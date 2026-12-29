"""Public workspace actions. The CLI process boundary receives fictional prompts."""
import sys
sys.dont_write_bytecode=True
import time
import json
import io
import threading
from unittest.mock import patch
import unittest

import beagleagent
from team import Room
from test_team import Responder, mixed_probe


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.cli=Responder()
        self.room=Room(self.cli,mixed_probe)
        self.addCleanup(self.room.close)
        self.pid=""

    def now(self):
        return self.room.snapshot(self.pid)

    def do(self,action,**kw):
        s=self.now()
        p=s["project"] or {}
        base={k:p[k] for k in ("id","seq","ticket","round") if k in p}
        s=self.room.perform({**base,"action":action,"rev":s["rev"],**kw})
        self.pid=(s["project"] or {}).get("id","")
        return s

    def settle(self):
        for _ in range(400):
            p=self.now()["project"]
            if p["paused"] or not p["queue"]:
                return p
            time.sleep(.005)
        self.fail("任务未结束")

    def test_contact_lifecycle_and_duplicate_names(self):
        initial=self.now()["contacts"]
        self.assertEqual(initial["gemini"]["model"],"gemini-4-neon")
        clone=dict(initial["pi"],name="量纲复核员",job="核验单位",limit=6)
        changed=self.do("save_contact",card=clone)["contacts"]
        key,=set(changed)-set(initial)
        self.assertEqual(changed[key]["limit"],6)
        with self.assertRaises(ValueError):
            self.do("save_contact",card=clone)
        saved=self.do("save_contact",contact=key,card=dict(clone,name="审核员"))["contacts"]
        self.assertEqual(saved[key]["name"],"审核员")
        self.assertNotIn(key,self.do("delete_contact",contact=key)["contacts"])

    def test_direct_is_private_and_handoff_is_deliberate(self):
        first=self.do("open_chat",members=["pi"],mode="direct")["project"]["id"]
        self.do("say",text="仅甲可见的实验笔记")
        self.settle()
        self.do("open_chat",members=["pi"],mode="direct")
        self.do("say",text="本会话核对温度")
        self.settle()
        self.assertNotIn("仅甲可见",self.cli.calls[-1][1])
        self.do("configure",members=["gemini"],mode="direct")
        self.do("say",text="接着复核")
        p=self.settle()
        self.assertIn("本会话核对温度",self.cli.calls[-1][1])
        self.assertEqual(p["messages"][-1]["model"],"gemini-4-neon")
        self.assertEqual(p["messages"][1]["name"],"Scout")
        self.assertEqual(self.room.snapshot(first)["project"]["calls"],1)

    def test_blind_review_gets_only_same_material_across_vendors(self):
        self.do("open_chat",mode="independent",members=["pi","critic","gemini"])
        self.do("say",text="之前的材料不能进入盲审")
        self.settle()
        start=len(self.cli.calls)
        self.do("configure",members=["critic","gemini"],mode="blind")
        self.do("say",text="新的盲审材料")
        p=self.settle()
        prompts=[prompt for _,prompt in self.cli.calls[start:]]
        self.assertEqual(len(prompts),2)
        self.assertEqual(prompts[0],prompts[1])
        self.assertNotIn("之前的材料",prompts[0])
        self.assertIn("新的盲审材料",prompts[0])
        self.assertEqual(set(p["team"]),{"critic","gemini"})
        with self.assertRaises(ValueError):
            self.do("configure",members=["pi","check"],mode="blind")
        with self.assertRaises(ValueError):
            self.do("approve")

    def test_mention_overrides_one_turn_and_discussion_exchanges_then_summarizes(self):
        self.do("open_chat",members=["pi","critic","gemini"],mode="discussion",lead="pi")
        once={"critic":{"model":"claude-sonnet-5-5","effort":"medium"}}
        self.do("say",text="@Claude 先复核假设",overrides=once)
        p=self.settle()
        self.assertEqual(p["calls"],1)
        self.assertEqual(p["messages"][-1]["model"],"claude-sonnet-5-5")
        self.do("say",text="讨论样本偏差")
        p=self.settle()
        self.assertEqual(p["messages"][-1]["label"],"主持汇总")
        replies=[msg for msg in p["messages"] if msg["label"]=="回应分歧"]
        self.assertEqual({m["role"] for m in replies},{"critic","gemini"})
        self.assertIn("claude-opus-5-5",{m["model"] for m in replies})
        for label,prompt in self.cli.calls:
            if label=="回应分歧":
                self.assertIn("Gemini · 首轮观点",prompt)
                self.assertIn("Claude · 首轮观点",prompt)
                self.assertNotIn("回应分歧 测试文本",prompt)
        self.do("configure",mode="cross",members=["pi","dev","gemini"])
        self.do("say",text="核验同一份解答")
        p=self.settle()
        self.assertEqual([m["role"] for m in p["messages"] if m["label"]=="跨厂商核验"],["gemini"])
        self.assertIn("Scout · 起草候选",next(q for t,q in self.cli.calls if t=="跨厂商核验"))

    def test_coordinator_selects_from_roster_and_dispatches_distinct_work(self):
        def coordinator(prompt,model,effort,cancel):
            if "本次任务为自动分派。" in prompt:
                return json.dumps({"assignments":[{"number":2,"task":"核对单位"}]}),{}
            if "本次任务为拆分任务。" in prompt:
                return json.dumps({"assignments":[{"number":2,"task":"核对单位"},{"number":3,"task":"检查时间划分"},
                                                  {"number":1,"task":"主持汇总"}]}),{}
            return self.cli(prompt,model,effort,cancel)
        self.room=Room(coordinator,mixed_probe)
        self.addCleanup(self.room.close)
        self.do("open_chat",members=["pi","dev","gemini"],mode="auto")
        self.do("say",text="复核一下这个定义")
        p=self.settle()
        self.assertEqual([m["role"] for m in p["messages"]],["me","pi","dev"])
        self.do("configure",members=["pi","dev","gemini"],mode="parallel")
        self.do("say",text="分工")
        p=self.settle()
        self.assertEqual(p["messages"][-1]["label"],"主持汇总")
        inputs=[q for t,q in self.cli.calls if t=="分工处理" and '"任务": "分工"' in q]
        self.assertEqual(len(inputs),2)
        self.assertTrue(any('"分配给你的任务": "核对单位"' in q for q in inputs))
        self.assertTrue(any('"分配给你的任务": "检查时间划分"' in q for q in inputs))

    def test_call_cap_applies_across_sessions_and_failed_turn_can_end(self):
        card=dict(self.now()["contacts"]["critic"],limit=1)
        self.do("save_contact",contact="critic",card=card)
        self.do("open_chat",mode="direct",members=["critic"])
        self.do("say",text="first")
        self.assertEqual(self.settle()["calls"],1)
        self.do("open_chat",mode="direct",members=["critic"])
        self.do("say",text="second")
        p=self.settle()
        self.assertTrue(p["paused"])
        self.assertIn("上限",p["issue"])
        self.assertEqual(self.now()["usage_by_agent"]["critic"]["attempts"],1)
        self.do("stop_turn")
        self.assertFalse(self.now()["project"]["queue"])
        self.do("save_contact",contact="critic",card=dict(card,limit=2))
        self.do("say",text="third")
        self.assertEqual(self.settle()["calls"],1)

    def test_user_locks_scope_and_selected_researchers_vote(self):
        initial=self.now()["contacts"]
        cards=self.do("save_contact",card=dict(initial["dev"],name="建模专家"))["contacts"]
        expert,=set(cards)-set(initial)
        self.do("open_chat",mode="research",members=["check",expert,"critic","gemini","pi"],
                lead="check",builder=expert,verifier="pi",topic="虚构课题",scope="不要扩充样本")
        p=self.settle()
        self.assertEqual(p["stage"],"draft")
        self.assertEqual(p["messages"][-1]["role"],"check")
        with self.assertRaises(ValueError):
            self.do("approve")
        self.do("lock",brief="保持范围不变")
        p=self.settle()
        self.assertEqual(p["stage"],"review")
        self.assertEqual(set(p["votes"]),{expert,"critic","gemini","pi"})
        self.assertEqual([m["role"] for m in p["messages"] if m["label"]=="提出方法"],[expert])
        with self.assertRaises(ValueError):
            self.do("configure",members=["pi","critic"],mode="independent")
        self.do("revise",text="请解释反例")
        p=self.settle()
        self.assertEqual(p["brief"],"保持范围不变")
        self.assertEqual(p["round"],2)
        self.assertEqual(self.do("approve")["project"]["stage"],"done")

    def test_only_allowed_expert_sees_material_after_pi_invites_them(self):
        def choose(prompt,model,effort,cancel):
            if "本次任务为选择专家。" in prompt:
                return json.dumps({"assignments":[{"number":1,"task":"核验量纲"}]}),{}
            return self.cli(prompt,model,effort,cancel)
        self.room=Room(choose,mixed_probe)
        self.addCleanup(self.room.close)
        initial=self.now()["contacts"]
        for name in ("测量员","分析员"):
            self.do("save_contact",card=dict(initial["dev"],name=name))
        pool=[k for k in self.now()["contacts"] if k not in initial]
        self.do("open_chat",members=list(initial),mode="research",lead="pi",builder="dev",verifier="check",
                pool=pool,topic="误差口径")
        self.assertNotIn(pool[0],self.settle()["team"])
        self.do("lock")
        p=self.settle()
        self.assertIn(pool[0],p["votes"])
        self.assertNotIn(pool[1],p["team"])
        self.assertEqual(p["stage"],"review")

    def test_additional_message_waits_for_previous_turn_and_can_be_withdrawn(self):
        self.do("open_chat",members=["pi","critic"],mode="independent")
        self.cli.wait.clear()
        self.do("say",text="第一题")
        try:
            self.do("say",text="第二题 @Claude")
            outbox=self.do("say",text="取消这条")["project"]["outbox"]
            self.assertEqual(len(outbox),2)
            self.do("withdraw",queued=outbox[-1]["id"])
            with self.assertRaises(ValueError):
                self.do("configure",members=["dev","check"],mode="independent")
        finally:
            self.cli.wait.set()
        p=self.settle()
        self.assertEqual(p["calls"],3)
        self.assertEqual(p["messages"][-1]["role"],"critic")
        self.assertEqual(p["round"],2)
        self.assertFalse(p["outbox"])
        for _,prompt in self.cli.calls:
            self.assertNotIn("取消这条",prompt)
            if "本次任务为独立回答" in prompt:
                self.assertNotIn("第二题",prompt)

    def test_interrupt_summary_discards_late_reply_and_waiting_tasks(self):
        merging=threading.Event()
        cancelled=threading.Event()
        def merge(prompt,model,effort,cancel):
            if "本次任务为主持汇总。" in prompt:
                merging.set()
                if cancel.wait(2):
                    cancelled.set()
            return self.cli(prompt,model,effort,cancel)
        self.room.runner=merge
        self.do("open_chat",mode="discussion",members=["pi","dev"],lead="pi")
        earlier=self.do("say",text="核算平均偏差")["project"]
        self.assertTrue(merging.wait(2))
        self.do("say",text="排在队尾的问题")
        p=self.do("say",text=" 先不讨论了！ ",seq=earlier["seq"])["project"]
        self.assertTrue(cancelled.wait(1))
        self.assertFalse(p["queue"] or p["outbox"])
        self.assertEqual(p["messages"][-1]["label"],"已停止")
        self.assertEqual(p["calls"],3)
        self.assertEqual(p["round"],1)
        self.assertEqual(self.do("say",text="先不讨论了")["project"],p)
        self.assertFalse(any(x["label"]=="主持汇总" for x in self.now()["project"]["messages"]))

    def test_interrupt_validates_new_assignment_then_replaces_old_turn(self):
        self.do("open_chat",mode="discussion",members=["pi","dev"],lead="pi")
        self.cli.wait.clear()
        try:
            old=self.do("say",text="旧问题")["project"]
            self.do("say",text="无需再问")
            workers=list(self.room.active.values())
            self.assertEqual(len(workers),2)
            for change in [dict(text="@未知成员 请回答"),dict(text="无效设置",overrides={"bad":{}})]:
                with self.assertRaises(ValueError):
                    self.do("interrupt",**change)
            self.assertFalse(any(x.is_set() for x in workers))
            self.assertEqual(len(self.now()["project"]["outbox"]),1)
            p=self.do("interrupt",seq=old["seq"],text="@Scout 仅复核单位")["project"]
            self.assertTrue(all(x.is_set() for x in workers))
            self.assertFalse(p["outbox"])
            self.assertEqual([x["role"] for x in p["queue"]],["pi"])
            self.assertEqual(p["round"],2)
            self.assertNotEqual(p["ticket"],old["ticket"])
            with self.assertRaises(ValueError):
                self.do("stop_turn",ticket=old["ticket"])
        finally:
            self.cli.wait.set()
        p=self.settle()
        self.assertEqual(p["calls"],1)
        self.assertEqual([x["label"] for x in p["messages"]][-3:],["已打断","点名回复","点名回复"])
        self.assertFalse(any("无需再问" in prompt for _,prompt in self.cli.calls))

    def test_old_round_cannot_interrupt_new_one_and_quoted_words_are_content(self):
        self.do("open_chat",mode="direct",members=["pi"])
        self.do("say",text="解释“先不讨论了”这句话。")
        first=self.settle()
        self.cli.wait.clear()
        try:
            current=self.do("say",text="下一轮")["project"]
            self.assertEqual(current["ticket"],first["ticket"])
            for action in ("stop_turn","interrupt","pause"):
                with self.assertRaises(ValueError):
                    self.do(action,round=first["round"],seq=first["seq"],text="旧页面指令")
            self.assertEqual(self.now()["project"]["queue"],current["queue"])
            self.assertFalse(self.do("stop_turn")["project"]["queue"])
        finally:
            self.cli.wait.set()

    def test_stopping_research_preserves_lock_and_pending_reviews(self):
        self.do("open_chat",mode="research",members=["pi","dev","critic","check"],
                lead="pi",builder="dev",verifier="check",topic="虚构课题")
        self.settle()
        self.cli.wait.clear()
        try:
            self.do("lock",brief="保持样本集不变")
            p=self.do("say",text="先不讨论了")["project"]
            self.assertTrue(p["paused"] and p["queue"])
            self.assertEqual(p["stage"],"discuss")
            self.assertEqual(p["brief"],"保持样本集不变")
            with self.assertRaises(ValueError):
                self.do("approve")
        finally:
            self.cli.wait.set()
        self.do("resume")
        self.assertEqual(self.settle()["stage"],"review")

    def test_blind_review_never_treats_plain_material_as_a_command(self):
        self.do("open_chat",mode="blind",members=["pi","critic"])
        self.do("say",text="先不讨论了")
        self.assertEqual(self.settle()["calls"],2)

    def test_terminal_and_web_share_the_same_private_and_group_sessions(self):
        server=beagleagent.WebServer(("127.0.0.1",0),beagleagent.Handler)
        server.key=""
        server.room=self.room
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            output=io.StringIO()
            commands="/agents\n/dm Claude\n/handoff Gemini\n/group discussion 质疑组 Scout Claude Gemini\n/quit\n"
            with patch("sys.stdin",io.StringIO(commands)),patch("sys.stdout",output):
                beagleagent.team_tui(server.server_port,"")
            result=beagleagent.call(server.server_port,"","room")
            self.assertEqual([(q["mode"],q["lead"]) for q in result["projects"]],
                             [("discussion","pi"),("direct","gemini")])
            self.assertIn("claude-opus-5-5",output.getvalue())
            self.assertFalse(self.cli.calls)
        finally:
            server.shutdown()
            worker.join()
            server.server_close()

    def test_invalid_dispatch_pauses_without_calling_any_unselected_contact(self):
        def outside(prompt,model,effort,cancel):
            if "本次任务为自动分派。" in prompt:
                return json.dumps({"assignments":[{"number":7,"task":"越界请求"}]}),{}
            return self.cli(prompt,model,effort,cancel)
        self.room=Room(outside,mixed_probe)
        self.addCleanup(self.room.close)
        self.do("open_chat",mode="auto",members=["pi","critic"])
        self.do("say",text="检查资料")
        p=self.settle()
        self.assertTrue(p["paused"])
        self.assertEqual(self.cli.calls,[])
        self.assertIn("未派出",p["issue"])

    def test_direct_sessions_can_be_distinguished_and_retain_title_after_handoff(self):
        self.do("open_chat",members=["pi"],mode="direct")
        self.do("say",text="只复核输入量纲\n忽略附录")
        self.settle()
        p=self.do("configure",members=["gemini"],mode="direct")["project"]
        self.assertIn("只复核输入量纲",p["title"])
        self.assertIn("Gemini",p["title"])
        self.assertNotIn("附录",p["title"])
