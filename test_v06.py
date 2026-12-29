"""Offline regression tests, no account access and no filesystem fixtures."""
import datetime
import http.client
import json
import queue
import threading
import time
import unittest
from unittest.mock import Mock,patch

import archive
import beagleagent
import credits
import team
from codex_link import Unavailable
from server2 import keeper
from test_server2 import status
from test_team import Responder


def params(amount="200"):
    day=datetime.date.today()+datetime.timedelta(days=10)
    return {"secret":"sk-"+"synthetic"*5,"grant_only":True,"amount":amount,"until":str(day)}


def done():
    return 200,dict(status="completed",usage={"input_tokens":100,"output_tokens":5},
                    output=[dict(type="message",content=[dict(type="output_text",
                         text=json.dumps(dict(stance="讨论",text="虚构意见")))])])


def settle(predicate):
    for _ in range(200):
        if predicate():
            return
        time.sleep(.012)
    raise AssertionError("Timed out")


class Grants(unittest.TestCase):
    def setUp(self):
        self.post=Mock(return_value=done())
        self.g=credits.Grant(transport=self.post)
        self.args=("topic","gpt-6.3-astra","max",threading.Event())

    def test_off_by_default_and_no_hidden_key(self):
        self.assertEqual(self.g.attempt(*self.args),(None,"subscription"))
        for entry in [dict(params(),grant_only=False),params("200.01"),params("0"),dict(params(),until="2020-01-01")]:
            with self.assertRaises(ValueError):
                self.g.set(entry)
        self.post.assert_not_called()
        self.g.set(params())
        self.assertNotIn(params()["secret"],json.dumps(self.g.status()))
        self.g.set({"clear":True})
        self.assertFalse(self.g.status()["configured"])

    def test_responses_body_tools_store_and_schema(self):
        self.g.set(params())
        reply,path=self.g.attempt(*self.args)
        payload=self.post.call_args.args[1]
        self.assertEqual(path,"api")
        self.assertEqual(payload["reasoning"],{"effort":"max"})
        self.assertEqual(payload["text"]["format"]["name"],"beagle_reply")
        self.assertTrue(payload["text"]["format"]["strict"])
        self.assertFalse(payload["store"] or payload["tools"])
        self.assertEqual(reply[1]["output_tokens"],5)
        self.assertGreater(self.g.status()["estimated"],0)
        self.g.attempt(*self.args,planning=True)
        self.assertEqual(self.post.call_args.args[1]["text"]["format"]["name"],"beagle_plan")

    def test_paste_project_key_from_common_wrappers(self):
        raw="sk-proj-"+"fictional_sample-"*9+"end"
        for form,paste in (
            ("plain",raw),("quotes",'"'+raw+'"'),("bearer","Bearer "+raw),
            ("header","Authorization: Bearer "+raw),
            ("environment","export OPENAI_API_KEY='"+raw+"'"),
            ("powershell",'$env:OPENAI_API_KEY = "'+raw+'"'),
            ("boundary_mark","\ufeff"+raw+"\u200b"),
        ):
            with self.subTest(form=form):
                self.g.set(dict(params(),secret=paste))
                self.assertTrue(self.g.key==raw)
                self.assertNotIn(raw,json.dumps(self.g.status()))
                self.post.assert_not_called()

    @patch("credits.http.client.HTTPSConnection")
    def test_manual_key_check_reads_only_models_and_never_activates(self,https):
        c=https.return_value
        result=c.getresponse.return_value
        result.status=200
        result.read.return_value=b'{"data":[{"id":"gpt-6-luna"},{"id":"other"}]}'
        key=params()["secret"]
        self.assertEqual(self.g.check_key({"secret":key}),dict(accepted=True,models=["gpt-6-luna"]))
        self.assertFalse(self.g.status()["configured"])
        https.assert_called_once_with("api.openai.com",timeout=12)
        self.assertEqual(c.request.call_args.args,("GET","/v1/models"))
        self.g.set(params())
        for code in (401,403,429):
            result.status=code
            with self.assertRaises(credits.KeyInputError) as err:
                self.g.check_key({"secret":""})
            self.assertIn(str(code),str(err.exception))
            self.assertNotIn(key,str(err.exception))
        self.assertTrue(self.g.status()["active"])
        self.post.assert_not_called()
        self.assertEqual(self.g.status()["calls"],0)

    @patch("credits.http.client.HTTPSConnection")
    def test_shortened_key_is_never_sent(self,https):
        with self.assertRaisesRegex(credits.KeyInputError,"遮挡"):
            self.g.check_key({"secret":"sk-proj-test…abcd"})
        https.assert_not_called()

    def test_invalid_key_cannot_replace_an_existing_grant(self):
        self.g.set(params())
        before=self.g.status()
        fixture=params()["secret"]
        for form,bad,hint in (
            ("project_id","proj_"+"synthetic"*3,"项目 ID"),
            ("organization","org-"+"synthetic"*3,"组织 ID"),
            ("masked","sk-proj-***abcd","完整"),
            ("short","sk-proj-1234","完整"),
            ("wrong_vendor","sk-ant-"+"synthetic"*4,"OpenAI"),
            ("admin","sk-admin-"+"synthetic"*4,"管理员"),
            ("spaces",fixture+" another","空格"),
            ("two_keys",fixture+"\n"+fixture,"单个"),
            ("wrong_type",None,"密钥"),
        ):
            with self.subTest(form=form):
                with self.assertRaises(ValueError) as error:
                    self.g.set(dict(params("199"),secret=bad))
                self.assertNotIn(str(bad),str(error.exception))
                self.assertIn(hint,str(error.exception))
                self.assertEqual(before,self.g.status())
                self.assertTrue(self.g.key==fixture)
                self.post.assert_not_called()

    def test_exhaustion_does_not_retry_paid_api(self):
        self.post.return_value=(429,{"error":{"code":"credit_balance_exhausted"}})
        self.g.set(params())
        for _ in range(3):
            self.assertEqual(self.g.attempt(*self.args),(None,"fallback"))
        self.assertEqual(self.post.call_count,1)
        self.assertFalse(self.g.status()["active"])

    def test_rate_is_not_balance(self):
        self.post.return_value=(429,{"error":{"code":"rate_limit_exceeded"}})
        self.g.set(params())
        self.assertEqual(self.g.attempt(*self.args),(None,"rate"))
        self.assertTrue(self.g.status()["active"])

    def test_declines_unpriced_or_expired(self):
        self.g.set(params("0.01"))
        self.assertEqual(self.g.attempt(*self.args),(None,"budget"))
        self.assertEqual(self.g.attempt("hello","gpt-new","max",threading.Event()),(None,"subscription"))
        self.g.today=lambda:datetime.date.today()+datetime.timedelta(days=10)
        self.assertEqual(self.g.attempt(*self.args),(None,"fallback"))
        self.post.assert_not_called()

    def test_concurrent_reservations_do_not_exceed_cap(self):
        start=threading.Event()
        finish=threading.Event()
        def slow(*a):
            start.set()
            finish.wait(2)
            return done()
        self.g.set(params("0.50"))
        self.post.side_effect=slow
        thread=threading.Thread(target=self.g.attempt,args=self.args)
        thread.start()
        try:
            self.assertTrue(start.wait(1))
            self.assertEqual(self.g.attempt(*self.args),(None,"budget"))
            self.assertEqual(self.post.call_count,1)
            with self.assertRaises(ValueError):
                self.g.set(params())
        finally:
            finish.set()
            thread.join(2)
        self.assertEqual(self.g.status()["reserved"],0)

    def test_cancel_during_response_interrupts_socket_without_resubmission(self):
        g=credits.Grant()
        g.set(params())
        cancel=self.args[-1]
        closed=threading.Event()
        def wait_for_stop():
            cancel.set()
            if not closed.wait(1):
                raise TimeoutError
            raise ConnectionResetError
        with patch("credits.http.client.HTTPSConnection") as client:
            conn=client.return_value
            conn.sock.shutdown.side_effect=lambda _how:closed.set()
            conn.getresponse.side_effect=wait_for_stop
            with self.assertRaises(Unavailable):
                g.attempt(*self.args)
            self.assertTrue(closed.is_set())
            conn.close.assert_called_once()
            conn.request.assert_called_once()
        self.assertFalse(g.status()["active"])
        self.assertGreater(g.status()["estimated"],0)

    def test_timeout_and_refusal_never_double_submit(self):
        self.g.set(params())
        self.post.side_effect=TimeoutError(params()["secret"])
        with self.assertRaises(Unavailable) as e:
            self.g.attempt(*self.args)
        self.assertNotIn(params()["secret"],str(e.exception))
        self.assertFalse(self.g.status()["active"])
        self.assertEqual(self.post.call_count,1)
        self.post.side_effect=None
        self.post.return_value[1]["status"]="incomplete"
        self.g.set(params())
        with self.assertRaises(Unavailable):
            self.g.attempt(*self.args)


class Integration(unittest.TestCase):
    def setUp(self):
        self.cli=Responder()
        self.room=team.Room(self.cli,status)
        self.addCleanup(self.room.close)
        self.post=Mock(return_value=done())
        self.room.grant=credits.Grant(transport=self.post)

    def send(self,role):
        p=self.room.perform(dict(action="open_chat",mode="direct",members=[role]))["project"]
        self.room.perform(dict(action="say",id=p["id"],ticket=p["ticket"],seq=p["seq"],text="虚构问题"))
        def current():
            return self.room.snapshot(p["id"])["project"]
        settle(lambda:not current()["queue"] or current()["paused"])
        self.assertFalse(current()["paused"],current()["issue"])
        return current()["messages"][-1]

    def test_real_routing_falls_back_on_original_machine(self):
        self.room.set_credits(params())
        self.assertEqual(self.send("pi")["channel"],"api")
        self.assertFalse(self.cli.calls)
        self.post.return_value=429,dict(error=dict(code="credit_balance_exhausted"))
        with patch("team.remote_link.request",return_value=(json.dumps(dict(stance="讨论",text="服务器")),{})) as r:
            self.assertEqual(self.send("s2_codex")["channel"],"fallback")
            self.assertEqual(r.call_args.args[0],"codex")
            self.assertNotIn(params()["secret"],str(r.call_args))
            self.assertEqual(self.send("pi")["channel"],"fallback")
            self.assertEqual(len(self.cli.calls),1)
        self.assertEqual(self.post.call_count,2)

    def test_stop_reaches_all_four_running_members_and_ignores_late_results(self):
        signals=queue.Queue()
        def hold(where,prompt,model,effort,cancel,**kw):
            signals.put((where,cancel))
            cancel.wait(3)
            return json.dumps(dict(stance="讨论",text="迟到的发言")),{}
        self.room.runner=lambda *args,**kw:hold("windows",*args,**kw)
        with patch("team.remote_link.request",side_effect=hold):
            p=self.room.perform(dict(action="open_chat",mode="discussion",lead="pi",
                       members=["pi","s2_codex","s2_agy","s2_claude"]))["project"]
            args=dict(id=p["id"],ticket=p["ticket"])
            p=self.room.perform(dict(action="say",text="虚构任务",**args))["project"]
            started=dict(signals.get(timeout=1) for _ in range(4))
            self.assertEqual(set(started),{"windows","codex","agy","claude"})
            stopped=self.room.perform(dict(action="stop_turn",round=p["round"],**args))["project"]
            self.assertTrue(all(event.is_set() for event in started.values()))
            settle(lambda:not self.room.active)
            self.assertFalse(stopped["queue"] or stopped["calls"])
            self.assertEqual(stopped,self.room.snapshot(p["id"])["project"])
            self.assertTrue(signals.empty())

    def test_stop_while_archive_disconnected_prevents_replay_on_reconnect(self):
        a=self.room.archive=archive.Archive(self.room,"http://127.0.0.1:8794/")
        self.addCleanup(setattr,self.room,"archive",None)
        a.state="ready"
        p=self.room.perform(dict(action="open_chat",mode="direct",members=["pi"]))["project"]
        args=dict(id=p["id"],ticket=p["ticket"])
        p=self.room.perform(dict(action="say",text="等待归档",**args))["project"]
        a.state="offline"
        self.room.perform(dict(action="say",text="先不讨论了",round=p["round"],**args))
        a.state="ready"
        for label in ("open_chat","say","stop_turn"):
            rev,packet=a.pending.get(timeout=1)
            self.assertEqual(json.loads(packet)["event"],label)
            a._ack(rev)
        self.assertFalse(json.loads(packet)["project"]["queue"])
        self.assertFalse(self.cli.calls)
        self.post.assert_not_called()

    def test_others_unchanged_and_chat_rejects_secret(self):
        self.room.set_credits(params())
        with patch("team.remote_link.request",return_value=(json.dumps(dict(stance="讨论",text="回复")),{})):
            for role in ("s2_agy","s2_claude"):
                self.assertEqual(self.send(role)["channel"],"subscription")
        self.post.assert_not_called()
        with self.assertRaises(ValueError):
            self.room.perform(dict(action="open_chat",mode="direct",members=["pi"],title=params()["secret"]))

    def test_grant_paste_reports_masked_key_without_request_or_secret(self):
        # The screenshot showed a generic format error after pressing Enable.
        httpd=beagleagent.WebServer(("127.0.0.1",0),beagleagent.Handler)
        httpd.key=""
        httpd.room=self.room
        t=threading.Thread(target=httpd.serve_forever,args=(.02,),daemon=True)
        t.start()
        synthetic="sk-proj-"+"example"*3+"…last"
        try:
            c=http.client.HTTPConnection("127.0.0.1",httpd.server_port,timeout=3)
            c.request("POST","/grant",json.dumps(dict(params(),secret=synthetic)),
                      {"Origin":f"http://127.0.0.1:{httpd.server_port}","X-Beagle":"workspace","Content-Type":"application/json"})
            res=c.getresponse()
            data=res.read().decode()
            c.close()
            self.assertEqual(res.status,400)
            self.assertNotIn(synthetic,data)
            self.assertFalse(self.room.snapshot()["credits"]["configured"])
            self.post.assert_not_called()
            self.assertEqual(json.loads(data)["field"],"grantKey")
            self.assertIn("完整",json.loads(data)["error"])
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(1)

    def test_credential_route_same_origin_redacted_no_store(self):
        httpd=beagleagent.WebServer(("127.0.0.1",0),beagleagent.Handler)
        httpd.key=""
        httpd.room=self.room
        t=threading.Thread(target=httpd.serve_forever,daemon=True)
        t.start()
        try:
            for origin,expected in [("https://untrusted.invalid",403),("http://127.0.0.1:%s"%httpd.server_port,200)]:
                c=http.client.HTTPConnection("127.0.0.1",httpd.server_port,timeout=3)
                c.request("POST","/grant",json.dumps(params()),{"Origin":origin,"X-Beagle":"workspace","Content-Type":"application/json"})
                res=c.getresponse()
                self.assertEqual(res.status,expected)
                self.assertIn("no-store",res.headers["Cache-Control"])
                self.assertNotIn(params()["secret"],res.read().decode())
                c.close()
            self.assertNotIn(params()["secret"],json.dumps(self.room.snapshot()))
            self.post.assert_not_called()
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(1)

    def test_archive_commit_before_execution_and_recovery(self):
        self.room.set_credits(params())
        self.room.archive=archive.Archive(self.room,"http://127.0.0.1:8794/")
        a=self.room.archive
        self.addCleanup(setattr,self.room,"archive",None)
        with self.assertRaises(ValueError):
            self.room.perform(dict(action="open_chat",mode="direct",members=["pi"]))
        a.state="ready"
        p=self.room.perform(dict(action="open_chat",mode="direct",members=["pi"]))["project"]
        self.room.perform(dict(action="say",id=p["id"],ticket=p["ticket"],seq=p["seq"],text="虚构问题"))
        self.post.assert_not_called()
        for _ in range(3):
            rev,body=a.pending.get(timeout=2)
            self.assertNotIn(params()["secret"].encode(),body)
            a._ack(rev)
        self.assertEqual(self.post.call_count,1)
        self.assertEqual(a.info()["pending"],0)
        record=json.loads(body)
        self.assertEqual(record["project"]["messages"][-1]["channel"],"api")
        fresh=team.Room(self.cli,status)
        self.addCleanup(fresh.close)
        record["project"]["queue"]=[{"id":"pending"}]
        fresh.restore({"profile":record["profile"],p["id"]:record["project"]})
        self.assertTrue(fresh.snapshot(p["id"])["project"]["paused"])
        self.assertFalse(fresh.grant.status()["configured"])

    def test_server_transaction_and_duplicate_ack(self):
        db=keeper.connect(":memory:")
        self.addCleanup(db.close)
        record=dict(op="save",base="",rev="1"*32,event="say",profile=dict(contacts={},meter={}),
                    project=dict(id="2"*16,messages=[{"text":"测试"}]))
        keeper.save(db,record)
        keeper.save(db,record)
        self.assertEqual(db.execute("SELECT count(*) FROM events").fetchone()[0],1)
        with self.assertRaises(ValueError):
            keeper.save(db,dict(record,rev="3"*32))
        self.assertEqual(keeper.revision(db),record["rev"])
        self.assertEqual(json.loads(db.execute("SELECT body FROM state WHERE id=?",("2"*16,)).fetchone()[0]),
                         record["project"])
