"""Image messages through the workbench and live scheduler. In-memory fixtures only."""
import json
import threading
import unittest
from unittest.mock import patch

import team
import images09
from test_server2 import status
from test_v06 import settle
from server2.vision_sample import sample


class Screenshots(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        def reply(prompt,model,effort,cancel,**opts):
            self.calls.append((prompt,opts.get("images")))
            return json.dumps(dict(stance="讨论",text="seen")),dict(vision_source="native") if opts.get("images") else {}
        self.room=team.Room(reply,status)
        self.addCleanup(self.room.close)
        self.room.remote_runner=lambda engine,*args,**options:reply(*args,**options)
        self.image=sample()[0]

    def open(self,mode,*members,**config):
        return self.room.perform(dict(action="open_chat",mode=mode,members=list(members),**config))["project"]

    def say(self,p,text="",**fields):
        return self.room.perform(dict({"action":"say","text":text,"id":p["id"],"ticket":p["ticket"],
                                      "seq":p["seq"],"round":p["round"]},**fields))["project"]

    def test_image_only_message_is_visual_input_for_this_turn_only(self):
        p=self.open("direct","pi")
        with patch.object(self.room.grant,"attempt",side_effect=AssertionError("paid fallback")):
            self.say(p,images=[self.image])
            settle(lambda:not self.room.active)
        self.assertEqual(self.calls[0][1],[self.image])
        self.assertNotIn(self.image,self.calls[0][0])
        self.say(p,"Next turn")
        settle(lambda:not self.room.active)
        self.assertIsNone(self.calls[1][1])
        self.assertNotIn(self.image,self.calls[1][0])
        other=self.open("direct","dev")
        self.assertNotIn(self.image,str(other))

    def test_group_visual_round_and_lazy_private_read(self):
        p=self.open("discussion","s2_codex","s2_claude")
        self.say(p,"Compare",images=[self.image])
        settle(lambda:not self.room.active)
        self.assertEqual(len(self.calls),4)
        self.assertTrue(all(x==[self.image] and self.image not in s for s,x in self.calls))
        view=self.room.snapshot(p["id"])["project"]
        self.assertNotIn(self.image,str(view))
        n=next(i for i,x in enumerate(view["messages"]) if x.get("image_count"))
        self.assertEqual(self.room.image(p["id"],n,0)["url"],self.image)
        private=self.open("direct","dev")
        for ident,i,j in [(private["id"],n,0),(p["id"],n,-1),(p["id"],-1,0),(p["id"],n,True)]:
            with self.assertRaises(ValueError):
                self.room.image(ident,i,j)

    def test_four_independent_views_before_discussion(self):
        p=self.open("discussion","pi","s2_codex","s2_claude","gemini")
        release=threading.Event()
        self.addCleanup(release.set)
        def reply(prompt,model,effort,cancel,**opts):
            self.calls.append((prompt,opts.get("images")))
            if model.startswith("gemini-") and "first-claim" not in prompt:
                release.wait(4)
            return json.dumps(dict(stance="讨论",text="first-claim-"+model)),dict(vision_source="native")
        self.room.runner=reply
        self.room.remote_runner=lambda engine,*args,**opts:reply(*args,**opts)
        self.say(p,"Compare colors",images=[self.image])
        settle(lambda:len(self.calls)>=4 and len(self.room.active)==1)
        self.assertEqual(len(self.calls),4)
        self.assertTrue(all("first-claim" not in prompt for prompt,_ in self.calls))
        release.set()
        settle(lambda:not self.room.active)
        self.assertEqual(len(self.calls),8)
        self.assertTrue(all("first-claim-gemini-" in prompt for prompt,_ in self.calls[4:]))
        self.assertTrue(all(images==[self.image] for _,images in self.calls))
        rows=self.room.snapshot(p["id"])["project"]["messages"][-8:]
        self.assertEqual([r["label"] for r in rows],["首轮观点"]*4+["回应分歧"]*3+["主持汇总"])
        self.assertTrue(all(r.get("vision_source")=="native" and r["channel"]=="subscription" for r in rows))

    def test_missing_gemini_receipt_stops_before_peer_review(self):
        p=self.open("discussion","pi","s2_codex","s2_claude","gemini")
        original=self.room.runner
        def missing(prompt,model,*args,**opts):
            raw,usage=original(prompt,model,*args,**opts)
            return raw,{} if model.startswith("gemini-") else usage
        self.room.runner=missing
        with patch.object(self.room.grant,"attempt",side_effect=AssertionError("paid fallback")):
            self.say(p,"@all 检查颜色",images=[self.image])
            settle(lambda:not self.room.active)
        view=self.room.snapshot(p["id"])["project"]
        self.assertTrue(view["paused"])
        self.assertIn("原图",view["issue"])
        self.assertLessEqual(len(self.calls),4)
        self.assertFalse(any(x["label"] in ("回应分歧","主持汇总") for x in view["messages"]))

    def test_incompatible_desktop_never_receives_picture_for_gemini(self):
        from server2.resident import Windows
        from codex_link import Unavailable
        win=Windows()
        win.poll(dict(peer="old"))
        with self.assertRaisesRegex(Unavailable,"版本"):
            win.local("check","gemini-4-neon","xhigh",threading.Event(),images=[self.image])
        self.assertFalse(win.jobs)

    def test_gemini_direct_never_calls_codex(self):
        import agy_link
        import codex_link
        with patch("agy_link.binary",return_value="agy"),patch("agy_link.ram_workspace") as ram, \
             patch("agy_link.require_login"),patch("codex_link.request",side_effect=AssertionError("unexpected transcript")), \
             patch("agy_link.native_vision",create=True,side_effect=codex_link.Unavailable("ineligible")) as vision:
            with self.assertRaisesRegex(codex_link.Unavailable,"ineligible"):
                agy_link.request("private","gemini-4-neon","xhigh",threading.Event(),images=[self.image])
            vision.assert_called_once()

    def test_reject_malformed_attachments_before_queuing(self):
        p=self.open("discussion","s2_codex","s2_agy")
        for images in ([],[self.image]*4,["data:image/png;base64,QQ=="],["https://example.org"],
                       ["data:image/svg+xml;base64,QQ=="],["z"*840001]):
            with self.assertRaises(ValueError):
                self.say(p,images=images)
        self.assertFalse(self.calls)
        self.say(p,"@S2-Codex 审查",images=[self.image])
        settle(lambda:not self.room.active)
        self.assertEqual(len(self.calls),1)

    def test_claude_payload_is_a_native_image(self):
        from server2.worker import parameters
        args,_,data,_=parameters("claude","claude-opus","high",False,"question",None,images=[self.image])
        self.assertIn("--input-format",args)
        image,text=json.loads(data)["message"]["content"]
        self.assertEqual(image["source"]["data"],self.image.split(",")[1])
        self.assertEqual(image["source"]["media_type"],"image/png")
        self.assertEqual(text["text"],"question")
        self.assertNotIn(self.image,str(args))

    def test_cloud_roundtrip_keeps_images_and_still_checks_text(self):
        import portable08
        p=self.open("direct","pi")
        self.say(p,images=[self.image])
        settle(lambda:not self.room.active)
        doc=dict(self.room.projects[p["id"]],storage="drive")
        restored=portable08.public_project(doc)
        self.assertEqual(restored["messages"][-2]["images"],[self.image])
        restored["messages"][-2]["text"]="sk-"+"a"*26
        with self.assertRaisesRegex(ValueError,"凭据"):
            portable08.public_project(restored)

    def test_direct_blocks_preserve_bytes_and_order(self):
        import agy_vision
        urls=[self.image,sample(True)[0]]
        blocks=agy_vision.blocks("check",urls,False)
        self.assertEqual([x["type"] for x in blocks],["image","image","text"])
        self.assertEqual([x["data"] for x in blocks[:2]],[url.split(",")[1] for url in urls])
        self.assertNotIn(urls[0],blocks[-1]["text"])
