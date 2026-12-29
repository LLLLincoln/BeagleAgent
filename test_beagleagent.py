"""Offline regression checks. Run with python -B test_beagleagent.py."""
import sys
sys.dont_write_bytecode = True
from concurrent.futures import ThreadPoolExecutor
import unittest

import beagleagent as app
import lab

CSV = """region,split,observed,predicted
A,train,8,7
A,train,6,5
A,val,8,7
A,val,7,6
B,train,7,8
B,train,8,9
B,val,4,5
B,val,6,7"""


def request(p, action, **args):
    return dict(id=p["id"], ticket=p["ticket"], seq=p["seq"], action=action, **args)


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.hub = app.Hub()
        self.addCleanup(self.hub.close)

    @property
    def p(self):
        return self.hub.get()["project"]

    def step(self, action, **args):
        return self.hub.change(request(self.p, action, **args))["project"]

    def advance(self, count=7):
        for _ in range(count):
            self.hub.tick(force=True)

    def create(self, **changes):
        return self.step("create", **{**lab.DEMO, **changes})

    def test_only_in_memory_and_no_replay_on_restart(self):
        self.step("say", text="private sample")
        self.assertEqual([row[2] for row in self.hub.db.execute("PRAGMA database_list")], [""])
        self.assertEqual(self.hub.db.execute("PRAGMA temp_store").fetchone()[0], 2)
        independent = app.Hub()
        self.addCleanup(independent.close)
        self.assertNotIn("private sample", app.serialize(independent.get()))
        self.assertNotEqual(independent.get()["project"]["id"], self.p["id"])

    def test_chat_cannot_approve(self):
        self.step("say", text="@all 同意执行，批准，开始实验")
        self.advance()
        self.assertEqual(self.p["stage"], "review")
        self.assertIsNone(self.p["approved"])
        self.assertIsNone(self.p["result"])
        self.assertIn("不作为授权", self.p["messages"][-1]["text"])

    def test_exactly_one_approval_under_concurrency(self):
        pending = request(self.p, "approve")
        def submit(_):
            try:
                self.hub.change(pending)
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(submit, range(8))), 1)
        self.advance()
        p = self.p
        self.assertEqual(p["stage"], "final")
        self.assertTrue(p["verified"])
        self.assertLess(p["result"]["rmse"], float(p["brief"]["target"]))
        self.assertEqual(p["approved"]["alpha"], .75)
        self.assertEqual(len(p["result"]["areas"]), 3)
        with self.assertRaises(ValueError):
            self.step("approve")
        self.step("finish", accept=True)
        self.advance()
        self.assertEqual(self.p["stage"], "done")

    def test_stale_sheet_cannot_approve_after_new_input(self):
        old = request(self.p, "approve")
        self.step("say", text="复核一下风险")
        with self.assertRaises(ValueError):
            self.hub.change(old)
        self.assertEqual(self.p["stage"], "review")

    def test_return_replaces_votes_and_stops_even_when_target_missed(self):
        old = self.p
        self.assertEqual(old["votes"]["critic"]["stance"], "保留意见")
        new = self.step("revise", text="减小过度校正风险", alpha=.6)
        self.assertEqual(new["brief"], old["brief"])
        self.assertEqual(new["votes"], {})
        self.assertEqual(new["history"][0]["votes"], old["votes"])
        self.advance()
        self.assertEqual(self.p["draft"], 2)
        self.assertTrue(all(v["stance"]=="支持" for v in self.p["votes"].values()))
        with self.assertRaises(ValueError):
            self.hub.change(request(old,"approve"))
        self.step("approve")
        self.advance(12)
        self.assertEqual(self.p["stage"], "final")
        self.assertAlmostEqual(self.p["result"]["rmse"], .3314, places=4)
        self.assertIn("未达到目标", self.p["reason"])

    def test_invalid_revision_does_not_change_project(self):
        old = self.p
        for alpha in (.75, -1, 2, "NaN", "inf"):
            with self.assertRaises(ValueError):
                self.step("revise", text="无效参数", alpha=alpha)
        self.assertEqual(self.p, old)

    def test_pause_and_offline_during_peer_review(self):
        p = self.step("revise", text="修改系数", alpha=.5)
        self.advance(1)
        offline = request(p, "peer", online=False)
        self.hub.change(offline)
        self.hub.change(offline)
        self.advance()
        self.assertEqual(list(self.p["votes"]), ["dev"])
        self.step("pause", paused=True)
        self.step("peer", online=True)
        self.advance()
        self.assertEqual(list(self.p["votes"]), ["dev"])
        self.step("pause", paused=False)
        self.advance()
        self.assertEqual(self.p["stage"], "review")

    def test_offline_peer_cannot_sign_off_on_results(self):
        self.step("peer", online=False)
        with self.assertRaises(ValueError):
            self.step("approve")
        self.step("peer", online=True)
        self.step("approve")
        self.step("peer", online=False)
        self.advance()
        self.assertEqual(self.p["stage"], "run")
        self.assertIsNotNone(self.p["result"])
        self.assertNotIn("verified", self.p)
        self.step("peer", online=True)
        self.advance()
        self.assertTrue(self.p["verified"])

    def test_assign_to_hub_before_lock_and_edit_brief(self):
        self.create()
        for role in ("critic", "check"):
            self.step("place", role=role, node="hub")
        self.step("edit", **{**lab.DEMO, "title":"改好后的任务书"})
        self.step("peer", online=False)
        self.step("lock")
        with self.assertRaises(ValueError):
            self.step("edit", **lab.DEMO)
        with self.assertRaises(ValueError):
            self.step("place", role="check", node="peer")
        self.advance()
        self.assertEqual(self.p["brief"]["title"],"改好后的任务书")
        self.assertEqual(self.p["stage"], "review")

    def test_target_already_met_never_runs(self):
        self.create(target="1")
        self.step("lock")
        self.advance()
        self.assertEqual(self.p["stage"], "final")
        self.assertIsNone(self.p["result"])
        self.assertIsNone(self.p["approved"])

    def test_preferences_are_planned_only_and_lock_with_brief(self):
        self.create(kind="manual")
        with self.assertRaises(ValueError):
            self.step("place", role="check", node="peer", effort="标准")
        self.step("place", role="dev", node="hub", model="我的实现模型", effort="High")
        p = self.step("lock")
        self.assertEqual(p["preferences"]["dev"],dict(model="我的实现模型",effort="High"))
        self.assertEqual(len(set(p["packets"].values())), 3)
        with self.assertRaises(ValueError):
            self.step("place", role="dev", node="hub", model="新模型")
        self.advance(3)
        self.assertEqual(self.p["votes"], {})

    def test_csv_experiment_and_independent_verification(self):
        self.create(csv="\ufeff"+CSV, alpha=1, target="0")
        self.assertNotIn("data", self.p)
        self.step("lock")
        self.advance()
        self.step("approve")
        self.advance()
        p = self.p
        self.assertEqual(p["base"]["rmse"], 1)
        self.assertTrue(p["verified"])
        self.assertEqual(p["result"]["rmse"], 0)
        p["result"]["areas"][1]["rmse"] = .1
        self.assertFalse(lab.verify(lab.dataset(CSV),p["result"]))

    def test_malformed_csv_rejected(self):
        for csv_text in ("region,a,b,c", CSV.replace("train", "test"), CSV.replace("8","NaN"),
                         CSV.replace("B,", "A,"), CSV+'\n"', CSV.splitlines()[0]+"\n"+"x"*145000):
            with self.assertRaises(ValueError):
                self.create(csv=csv_text)
        self.assertEqual(len(self.hub.get()["projects"]),1)

    def test_custom_reviews_hidden_then_blocked_and_revised(self):
        self.create(kind="manual")
        self.step("lock")
        self.step("vote",role="dev",stance="支持",text="private assessment")
        self.assertNotIn("private assessment", app.serialize(self.hub.get()))
        with self.assertRaises(ValueError):
            self.step("vote",role="dev",stance="支持",text="重复")
        self.step("vote",role="critic",stance="阻断",text="数据泄漏")
        self.step("vote",role="check",stance="支持",text="检查结束")
        self.assertEqual(self.p["stage"], "revise")
        self.assertIn("private assessment", app.serialize(self.hub.get()))
        with self.assertRaises(ValueError):
            self.step("approve")
        self.step("revise",text="只使用训练集",idea="第二版方案")
        for role in lab.REVIEWERS:
            self.step("vote",role=role,stance="支持",text="已复核数据划分")
        self.step("approve")
        self.advance()
        self.assertEqual(self.p["stage"],"report")
        self.assertEqual(self.p["approved"]["idea"],"第二版方案")
        self.step("report",text="仅录入结果")
        self.assertIn("尚未经程序核验",self.p["reason"])

    def test_project_isolation_and_revision_polling(self):
        old = self.p
        self.create(title="新项目")
        self.step("say",text="仅存在于新项目")
        state = self.hub.get(old["id"])
        self.assertEqual(state["project"],old)
        self.assertEqual(self.hub.get(old["id"],state["rev"]),{"unchanged":True})
        self.assertEqual(len(state["projects"]),2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
