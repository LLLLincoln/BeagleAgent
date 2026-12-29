"""Behavior at the ACP boundary. Only in-memory protocol messages."""
import json
from pathlib import Path
from threading import Event
import unittest

from agy_vision import protocol, Unavailable
from server2.vision_sample import sample


class VisionProtocol(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.cancel=Event()
        self.url=sample(True)[0]
        self.queue=[]
        self.capable=True
        self.unauthenticated=False
        self.tool=False
        self.config=[
            dict(id="model",currentValue="gemini-other",options=[dict(value="gemini-4-neon")]),
            dict(id="mode",currentValue="plan"),
            dict(id="thought_level",currentValue="medium",options=[dict(value="xhigh")])]

    def send(self,msg):
        self.calls.append(msg)
        method=msg["method"]
        params=msg["params"]
        if method=="initialize":
            result=dict(agentCapabilities=dict(promptCapabilities=dict(image=self.capable)))
        elif method=="session/new":
            self.assertEqual(params["mcpServers"],[])
            if self.unauthenticated:
                self.queue.append(dict(id=msg["id"],error=dict(code=-32000,message="private error")))
                return
            result=dict(sessionId="one",configOptions=self.config)
        elif method=="session/set_config_option":
            row=next(c for c in self.config if c["id"]==params["configId"])
            row["currentValue"]=params["value"]
            result=dict(configOptions=self.config)
        else:
            self.assertEqual(method,"session/prompt")
            self.assertEqual(params["sessionId"],"one")
            self.assertEqual(params["prompt"][0],dict(type="image",mimeType="image/png",data=self.url.split(",")[1]))
            self.assertNotIn(self.url,params["prompt"][-1]["text"])
            def chunk(session,kind,content):
                update=dict(sessionUpdate=kind,content=dict(type="text",text=content))
                self.queue.append(dict(method="session/update",params=dict(sessionId=session,update=update)))
            chunk("different","agent_message_chunk","other session")
            chunk("one","agent_thought_chunk","unpublished")
            if self.tool:
                chunk("one","tool_call","untrusted")
            chunk("one","agent_message_chunk",'{"stance":"讨论",')
            chunk("one","agent_message_chunk",'"text":"visible"}')
            result=dict(stopReason="end_turn",usage=dict(inputTokens=56,outputTokens=19))
        self.queue.append(dict(id=msg["id"],result=result))

    def request(self):
        def read():
            return (json.dumps(self.queue.pop(0))+"\n").encode()
        return protocol(self.send,read,Path("unused"),"check",[self.url],"gemini-4-neon","xhigh",False,self.cancel)

    def test_only_selected_session_public_answer_with_exact_model(self):
        raw,usage=self.request()
        self.assertEqual(json.loads(raw),dict(stance="讨论",text="visible"))
        self.assertEqual((usage["actual_model"],usage["actual_effort"]),("gemini-4-neon","xhigh"))
        self.assertEqual((usage["vision_source"],usage["input_tokens"]),("native",56))
        self.assertEqual([m["method"] for m in self.calls],["initialize","session/new",
            "session/set_config_option","session/set_config_option","session/prompt"])

    def test_no_image_capability_never_sends_picture(self):
        self.capable=False
        with self.assertRaisesRegex(Unavailable,"支持图片"):
            self.request()
        self.assertEqual(len(self.calls),1)

    def test_missing_login_never_triggers_oauth_or_sends_picture(self):
        self.unauthenticated=True
        with self.assertRaisesRegex(Unavailable,"订阅登录") as caught:
            self.request()
        self.assertNotIn("private error",str(caught.exception))
        self.assertEqual([m["method"] for m in self.calls],["initialize","session/new"])

    def test_no_silent_downgrade(self):
        self.config[2]["options"]=[]
        with self.assertRaisesRegex(Unavailable,"思考等级"):
            self.request()
        self.assertNotIn("session/prompt",[m["method"] for m in self.calls])

    def test_tool_stops_the_request(self):
        self.tool=True
        with self.assertRaisesRegex(Unavailable,"工具调用"):
            self.request()

    def test_cancel_before_start(self):
        self.cancel.set()
        with self.assertRaisesRegex(Unavailable,"已取消"):
            self.request()
        self.assertFalse(self.calls)
