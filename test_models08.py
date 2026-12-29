"""Public workbench and scheduling tests with fictional data, entirely in memory."""
import json
import subprocess
import threading
import time
import unittest
from unittest.mock import patch

import team
from test_server2 import status


class Workbench(unittest.TestCase):
    def test_custom_routes_require_opt_in_and_never_disclose_keys_to_the_server(self):
        from windows07 import Bridge
        from unittest.mock import MagicMock
        rpc=MagicMock()
        rpc.call.return_value={"active":0,"service":"test","open":"","live":[],"tasks":[]}
        bridge=Bridge("",rpc,False)
        self.addCleanup(bridge.close)
        bridge.info=status()
        params=dict(action="connect",url="https://example.org/v1",secret="fictional-value",label="DeepSeek")
        with patch("http.client.HTTPSConnection") as http:
            with self.assertRaises(ValueError):
                bridge.provider(params)
            http.assert_not_called()
            response=http.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=b'{"data":[{"id":"deepseek-chat"}]}'
            bridge.provider(dict(params,confirmed=True))
            model=next(iter(bridge.info["external"]["models"]))
            self.assertNotIn("fictional-value",str(rpc.call.call_args_list))
            self.assertNotIn("example.org",str(rpc.call.call_args_list))
            job=dict(id="a",project="one",member="critic",kind="external",prompt="demo",model=model,
                     effort="default",planning=False)
            bridge._turn(job,threading.Event())
            self.assertEqual(http.return_value.request.call_count,1)
            self.assertIn("error",rpc.call.call_args.kwargs["result"])
            rpc.call.return_value={"rev":"v","project":{"id":"one","team":{"critic":{"model":model}}}}
            bridge.perform(dict(action="set_model",member="critic",model=model,engine="external",id="one",
                                external_confirmed=True))
            response.read.return_value=b'{"model":"deepseek-chat","choices":[{"message":{"content":"Hello"}}]}'
            bridge._turn(job,threading.Event())
            self.assertEqual(http.return_value.request.call_count,2)
            result=rpc.call.call_args.kwargs["result"]
            self.assertEqual(result["usage"]["actual_model"],"deepseek-chat")
            self.assertEqual(json.loads(result["raw"])["text"],"Hello")
            bridge._turn(dict(job,project="two"),threading.Event())
            self.assertEqual(http.return_value.request.call_count,2)
            self.assertNotIn("fictional-value",str(rpc.call.call_args_list))
            self.assertNotIn("example.org",str(rpc.call.call_args_list))

    def test_reviewer_can_change_provider_without_changing_its_role_or_other_reviewers(self):
        p=self.act(None,"open_chat",mode="discussion",members=["pi","critic","gemini"])
        old=p["team"]["critic"]
        options=dict(member="critic",engine="claude",model="claude-opus-5-6",effort="max",name="Claude")
        server=self.act(p,"set_model",**options)
        self.assertEqual(server["team"]["critic"]["engine"],"claude")
        self.assertEqual(server["team"]["critic"]["effort"],"max")
        selected=dict(options,engine="external",model="ext:abcd1234:kimi-k2",effort="default",name="Kimi")
        with self.assertRaises(ValueError):
            self.act(server,"set_model",**selected)
        self.info["external"]=dict(ready=True,models={selected["model"]:["default"]})
        kimi=self.act(server,"set_model",**selected)
        self.assertEqual(kimi["team"]["critic"]["name"],"Kimi")
        self.assertEqual(kimi["team"]["critic"]["prompt"],old["prompt"])
        self.assertEqual(kimi["team"]["critic"]["job"],old["job"])
        self.assertEqual(kimi["team"]["gemini"],p["team"]["gemini"])
        self.assertEqual((kimi["messages"],kimi["calls"]),([],0))
        self.assertEqual(self.room.snapshot()["contacts"]["critic"],old)

    def setUp(self):
        self.info=status()
        self.info["server2"]["claude"]["models"]["claude-opus-5-6"]=["high","max"]
        self.room=team.Room(probe=lambda:self.info)
        self.addCleanup(self.room.close)

    def act(self,p,action,**fields):
        version={k:p[k] for k in ("id","ticket","seq")} if p else {}
        return self.room.perform(dict(version,action=action,**fields))["project"]

    def test_turn_shows_cli_response_without_changing_requested_values(self):
        from server2 import worker
        p=self.act(None,"open_chat",mode="direct",members=["s2_claude"])
        stream=[{"type":"system","subtype":"init","model":"claude-opus-5-6","effort":"max"},
                {"type":"assistant","message":{"model":"claude-opus-5-6"}},
                {"type":"result","subtype":"success","structured_output":{"text":"ok","stance":"讨论"},
                 "modelUsage":{"claude-opus-5-6":{},"claude-haiku-5-5":{}}}]
        def runner(*args,**kw):
            return worker.claude_result(0,b"\n".join(json.dumps(row).encode() for row in stream),b"")
        self.room.remote_runner=runner
        self.act(p,"say",text="sample",overrides={"s2_claude":{"model":"claude-opus-5-6","effort":"max"}})
        for _ in range(150):
            p=self.room.snapshot(p["id"])["project"]
            if not p["queue"] or p["paused"]:
                break
            time.sleep(.01)
        self.assertFalse(p["paused"],p["issue"])
        self.assertEqual(p["calls"],1)
        message=p["messages"][-1]
        self.assertEqual((message["actual_model"],message["actual_effort"]),("claude-opus-5-6","max"))
        self.assertEqual(message["channel"],"subscription")
        self.assertEqual(p["team"]["s2_claude"]["model"],"claude-opus")

    def test_only_cli_fields_can_attest_a_model_or_effort(self):
        from server2 import worker
        from pathlib import Path
        from tempfile import TemporaryDirectory
        def runner(engine,prompt,model,effort,cancel,**kw):
            with TemporaryDirectory() as tmp:
                args,env,_,parse=worker.parameters(engine,model,effort,False,prompt,Path(tmp))
                self.assertEqual(args[args.index("--model")+1],"claude-opus-5-6")
                self.assertEqual(args[args.index("--effort")+1],"max")
                self.assertNotIn("ANTHROPIC_API_KEY",env)
                return parse(0,b'{"type":"result","subtype":"success","structured_output":{"text":"ok","stance":"ok","effort":"high","model":"invented"},"modelUsage":{"claude-opus-5-6":{}}}',b"")
        self.room.remote_runner=runner
        p=self.act(None,"open_chat",mode="direct",members=["s2_claude"])
        self.act(p,"say",text="sample",overrides={"s2_claude":{"model":"claude-opus-5-6","effort":"max"}})
        for _ in range(150):
            p=self.room.snapshot(p["id"])["project"]
            if not p["queue"] or p["paused"]:
                break
            time.sleep(.01)
        self.assertFalse(p["paused"],p["issue"])
        m=p["messages"][-1]
        self.assertEqual((m["actual_model"],m["actual_effort"],m["effort"]),("claude-opus-5-6",None,"max"))

    def test_desktop_refresh_includes_new_gemini(self):
        from test_v07 import LocalProtocol
        from windows07 import Bridge
        from server2 import resident,keeper
        from pathlib import Path
        db=keeper.connect(":memory:",check_same_thread=False)
        with patch.object(keeper,"connect",return_value=db):
            hub=resident.Hub(Path("unused"),lambda:status()["server2"],release="0.8")
        self.addCleanup(hub.close)
        b=Bridge("http://127.0.0.1:8794/",LocalProtocol(hub),False)
        self.addCleanup(b.close)
        def cli(args,**kw):
            if "--version" in args:
                out=b"1.6.4"
            elif "models" in args:
                out=b"gemini-5-demo-medium\tGemini demo"
            elif "--help" in args:
                out=b"--settings --json-schema --input-format --log-file"
            else:
                out=b""
            return subprocess.CompletedProcess(args,0,out,b"")
        with patch("subprocess.run",side_effect=cli),patch("agy_link.binary",return_value="agy"), \
                patch("codex_link.probe",return_value=dict(ready=True,models={"gpt-6-luna":["medium"]})), \
                patch("agy_link._live",None):
            b.probe()
            b.tick()
            s=b.snapshot()
        self.assertEqual(s["info"]["models"],{"gpt-6-luna":["medium"],"gemini-5-demo":["medium"]})

    def test_check_lists_only_observed_models_per_machine_and_caps_effort(self):
        from server2 import worker
        def cli(args,**kw):
            name=args[0].split("/")[-1].split(chr(92))[-1]
            if "--version" in args:
                out=b"2.1.358"
            elif "login" in args:
                out=b"Logged in using ChatGPT"
            elif "auth" in args:
                out=b'{"loggedIn":true,"authMethod":"claude.ai","subscriptionType":"pro"}'
            elif name=="codex" and "models" in args:
                out=b'{"models":[{"slug":"gpt-7-demo","visibility":"list","supported_reasoning_levels":[{"effort":"max"},{"effort":"ultra"},{"effort":"high"}]}]}'
            elif name=="agy" and "models" in args:
                out=b"gemini-5-blue-xhigh\tGemini Blue\nclaude-opus-5-5-high\tClaude Opus 5.5\n--flags-high\n"
            elif name=="claude" and "stream-json" in args:
                self.assertNotIn(b'"type": "user"',kw["input"])
                out=b'{"type":"control_response","response":{"subtype":"success","response":{"models":[{"value":"opus","resolvedModel":"claude-opus-5-6","supportedEffortLevels":["max","high"]}]}}}'
            else:
                raise AssertionError("unexpected CLI call")
            return subprocess.CompletedProcess(args,0,out,b"")
        with patch("subprocess.run",side_effect=cli):
            self.room.probe=lambda:dict(status(),server2=worker.dispatch({"op":"probe"},threading.Event()))
            s=self.room.perform({"action":"check"})
        r=s["info"]["server2"]
        self.assertEqual(r["codex"]["models"]["gpt-7-demo"],["high","max"])
        self.assertEqual(r["agy"]["models"],{"gemini-5-blue":["xhigh"]})
        self.assertEqual(r["claude"]["models"]["claude-opus-5-6"],["high","max"])
        self.assertNotIn("gpt-7-demo",s["info"]["models"])

    def test_replace_only_one_group_member_without_call_or_global_edit(self):
        old=self.act(None,"open_chat",mode="discussion",members=["pi","critic","s2_codex"])
        cloud=self.room.snapshot()["contacts"]["s2_claude"]
        change=dict(member="critic",replacement="s2_claude",model="claude-opus-5-6",effort="max")
        with self.assertRaises(ValueError):
            self.act(old,"replace_member",**dict(change,model="claude-opus-9-9"))
        p=self.act(old,"replace_member",**change)
        self.assertEqual(list(p["team"]),["pi","s2_claude","s2_codex"])
        self.assertEqual(p["team"]["pi"],old["team"]["pi"])
        self.assertEqual((p["messages"],p["calls"],p["queue"]),([],0,[]))
        c=p["team"]["s2_claude"]
        self.assertEqual((c["model"],c["effort"],c["engine"]),("claude-opus-5-6","max","claude"))
        self.assertEqual(self.room.snapshot()["contacts"]["s2_claude"],cloud)
        p=self.act(p,"configure",mode="discussion",members=list(p["team"]),lead="pi")
        self.assertEqual(p["team"]["s2_claude"],c)
