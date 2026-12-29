"""Model a mixed round using the resident scheduler and in-memory Windows peer."""
import json
from contextlib import nullcontext
from pathlib import Path
import subprocess
import threading
import unittest
from unittest.mock import Mock,patch
from urllib.parse import urlsplit

import agy_link
import agy_vision
import codex_link
import custom08
import credits
import remote_link
from server2 import worker, resident
import test_v07
from test_v06 import settle


class BudgetTests(unittest.TestCase):
    def run_cli(self, channel, seconds, *, stop=False, effort="max"):
        mod = {"codex":codex_link,"gemini":agy_link,"server":worker}[channel]
        cancel = threading.Event()
        now = [0]
        def communicate(data, timeout):
            if not now[0]:
                now[0] = seconds
                if stop:
                    cancel.set()
                raise subprocess.TimeoutExpired("synthetic", .5)
            return b"ok",b""
        proc = Mock(returncode=0)
        proc.communicate.side_effect=communicate
        proc.poll.return_value=0
        clock=Mock()
        clock.monotonic.side_effect=lambda:now[0]
        self.parse = Mock(return_value=("reply",{}))
        self.started = Mock(return_value=proc)
        with patch.object(mod,"time",clock),patch.object(mod.subprocess,"Popen",self.started):
            if channel=="server":
                with patch.object(worker,"check",return_value={"ready":True,"models":{"claude-opus":[effort]}}), \
                     patch.object(worker.tempfile,"TemporaryDirectory",return_value=nullcontext("memory")), \
                     patch.object(worker,"parameters",return_value=(["cli"],{},b"question",self.parse)):
                    return worker.run_turn("claude","claude-opus",effort,False,"test",cancel)["text"]
            with patch.object(mod,"ram_workspace",return_value=nullcontext(Path("memory"))), \
                 patch.object(mod,"parse_response",self.parse):
                if channel=="codex":
                    with patch.object(mod,"_live",{"gpt-test":[effort]}),patch.object(mod,"account",return_value="cli"), \
                         patch.object(mod,"command",return_value=(["cli"],{})):
                        return mod.request("test","gpt-test",effort,cancel)[0]
                with patch.object(mod,"binary",return_value="cli"),patch.object(mod,"environment",return_value={}), \
                     patch.object(mod,"require_login"),patch.object(mod,"command",return_value=["cli"]):
                    return mod.request("test","gemini-test",effort,cancel)[0]

    def test_long_thinking_is_one_call_for_all_efforts(self):
        for channel in ("server","codex","gemini"):
            for effort in ("default","low","medium","high","xhigh","max"):
                with self.subTest(channel=channel,effort=effort):
                    self.assertEqual(self.run_cli(channel,86400,effort=effort),"reply")
                    self.started.assert_called_once()
                    self.parse.assert_called_once()

    def test_manual_stop_is_not_reported_as_a_timeout(self):
        for channel in ("server","codex","gemini"):
            with self.subTest(channel=channel):
                with self.assertRaises(codex_link.Unavailable) as caught:
                    self.run_cli(channel,86400,stop=True)
                self.assertIn("取消",str(caught.exception))
                self.assertNotIn("超时",str(caught.exception))
                self.started.assert_called_once()

    def test_older_remote_entry_has_no_turn_deadline(self):
        with patch.object(remote_link,"exchange",return_value={"text":"ok","usage":{}}) as send:
            remote_link.request("claude","sample","claude-opus","max",threading.Event())
        self.assertIsNone(send.call_args.args[2])

    def test_connect_deadline_is_separate_from_waiting_for_model(self):
        with patch("http.client.HTTPSConnection") as http:
            conn=http.return_value
            conn.getresponse.return_value.status=200
            conn.getresponse.return_value.read.return_value=b'{}'
            stop=threading.Event()
            credits.post("dummy",{},stop)
            self.assertIsNotNone(http.call_args.kwargs["timeout"])
            conn.sock.settimeout.assert_called_with(None)
            conn.reset_mock()
            row=dict(url=urlsplit("https://example.org/v1"),secret="")
            custom08.Providers._request(row,"/chat/completions",{"model":"example"},cancel=stop)
            self.assertIsNotNone(http.call_args.kwargs["timeout"])
            conn.sock.settimeout.assert_called_with(None)
            conn.reset_mock()
            custom08.Providers._request(row,"/models")
            conn.sock.settimeout.assert_not_called()

    def test_image_turn_has_no_clock_cutoff(self):
        folder=Path("memory")
        proc=Mock()
        with patch.object(Path,"mkdir"),patch.object(Path,"write_text"), \
             patch.object(agy_vision.subprocess,"Popen",return_value=nullcontext(proc)), \
             patch.object(agy_vision,"time") as clock, \
             patch.object(agy_vision,"protocol",return_value=("answer",{})):
            self.assertEqual(agy_vision.native_vision("cli",folder,{"HOME":str(folder/"home")},
                "test",["image"],"gemini-test","max",threading.Event()),("answer",{}))
            clock.monotonic.assert_not_called()
            proc.terminate.assert_not_called()

    def test_desktop_disconnect_still_interrupts_the_wait(self):
        peer=resident.Windows()
        peer.peer="test"
        with patch.object(resident,"time") as clock:
            clock.monotonic.side_effect=[0,60]
            with self.assertRaisesRegex(codex_link.Unavailable,"离线"):
                peer.local("sample","gpt-test","max",threading.Event())
        self.assertFalse(peer.jobs)

    def test_desktop_bridge_outlives_a_slow_cli_with_live_heartbeat(self):
        peer=resident.Windows()
        peer.peer="test"
        now=[0]
        clock=Mock()
        clock.monotonic.side_effect=lambda:now[0]
        def wait(delay):
            now[0]+=43200
            peer.last=now[0]
            if now[0]>=86400:
                next(iter(peer.jobs.values()))["result"]={"raw":"done","usage":{}}
                return True
            return False
        done=Mock()
        done.wait.side_effect=wait
        with patch.object(resident,"time",clock),patch.object(resident.threading,"Event",return_value=done):
            self.assertEqual(peer.local("sample","gpt-test","max",Mock(is_set=lambda:False)),("done",{}))
        self.assertFalse(peer.jobs)


class MixedTimeout(unittest.TestCase):
    def setUp(self):
        self.f = test_v07.Flow()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()

    def test_resident_reports_unlimited_wait_to_cli_and_desktop(self):
        self.assertIsNone(self.f.hub.status()["max_turn_seconds"])
        self.assertIsNone(self.f.b.snapshot()["max_turn_seconds"])

    def test_server_scout_can_finish_when_windows_disconnects(self):
        f=self.f
        p=f.new(["pi","s2_claude","gemini"],"discussion",lead="pi")
        m=dict(action="set_model",member="pi",engine="codex",model="gpt-6.3-astra",effort="max",
               name="Scout",id=p["id"],seq=p["seq"],ticket=p["ticket"])
        q=f.b.perform(m)["project"]
        f.settled(q)
        self.assertEqual(q["team"]["pi"]["job"],p["team"]["pi"]["job"])
        self.assertEqual(q["messages"],p["messages"])
        f.gate.clear()
        f.b.perform(dict(action="say",text="@Scout sample",ticket=q["ticket"],id=q["id"]))
        settle(lambda:len(f.calls)==1)
        f.b.close()
        f.gate.set()
        f.settled(q)
        self.assertEqual([e for e,prompt in f.calls],["codex"])

    def test_both_failures_stay_visible_after_two_continues(self):
        f = self.f
        p = f.new(["pi", "s2_claude", "gemini"], "discussion")
        gate = threading.Event()
        self.addCleanup(gate.set)
        calls = []
        def remote(*args, **options):
            calls.append("claude")
            gate.wait(3)
            raise codex_link.Unavailable("服务器讨论被中止或超时。")
        def local(prompt, model, effort, cancel, **options):
            if model.startswith("gpt-"):
                calls.append("scout")
                gate.wait(3)
                raise codex_link.Unavailable("讨论已取消或超时，未自动重试。")
            calls.append("gemini")
            return json.dumps(dict(text="sample", stance="讨论")), {}
        def poll():
            f.b.tick()
            return f.r.snapshot(p["id"])["project"]
        f.r.remote_runner = remote
        with patch("team.route", side_effect=local):
            f.b.perform(dict(action="say", text="@all 虚构测试", id=p["id"], ticket=p["ticket"]))
            for i in range(3):
                settle(lambda: poll()["calls"] == 1 and len(calls) >= 3 + i * 2)
                gate.set()
                settle(lambda: poll()["paused"] and not f.r.active and not f.r.archive.count)
                p = poll()
                if i < 2:
                    gate.clear()
                    f.b.perform(dict(action="resume", **{k:p[k] for k in ("id","seq","ticket","round")}))
            self.assertEqual(calls.count("gemini"), 1)
            self.assertEqual(len(p["queue"]), 2)
            self.assertTrue("Claude" in p["issue"] and "Scout" in p["issue"], p["issue"])

    def test_a_timeout_preserves_late_answers_and_retries_only_failed_member(self):
        f = self.f
        p = f.new(["pi", "s2_claude", "gemini"], "discussion")
        attempts = []
        allow_failure, finish = threading.Event(), threading.Event()
        self.addCleanup(finish.set)
        self.addCleanup(allow_failure.set)

        def remote(engine, prompt, model, effort, cancel, **options):
            attempts.append(engine)
            if attempts.count(engine) == 1:
                allow_failure.wait(3)
                raise codex_link.Unavailable("服务器讨论被中止或超时。")
            return json.dumps(dict(text="remote", stance="讨论")), {}

        def local(prompt, model, effort, cancel, **options):
            attempts.append("local")
            finish.wait(3)
            return json.dumps(dict(text=model, stance="讨论")), {}

        f.r.remote_runner = remote
        def view():
            return f.r.snapshot(p["id"])["project"]
        def poll():
            f.b.tick()
            return view()

        with patch("team.route", side_effect=local):
            f.b.perform(dict(action="say", text="@all 虚构测试", id=p["id"], ticket=p["ticket"]))
            settle(lambda: poll() and len(attempts) == 3)
            allow_failure.set()
            settle(lambda: poll()["paused"])
            finish.set()
            settle(lambda: poll() and not f.r.active and not f.r.archive.count)
            paused = view()
            self.assertEqual(paused["calls"], 2, (paused["issue"], len(paused["queue"]), attempts))
            self.assertEqual(len(paused["queue"]), 1)
            f.b.perform(dict(action="resume", **{k:paused[k] for k in ("id","seq","ticket","round")}))
            settle(lambda: not poll()["queue"])
            self.assertEqual(view()["calls"], 3)
            self.assertCountEqual(attempts, ["local","local","claude","claude"])
