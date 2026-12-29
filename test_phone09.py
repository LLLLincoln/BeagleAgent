"""Public pairing, mobile workbench and scheduler. Only synthetic in-memory sessions."""
import json
import http.client
import secrets
import threading
import unittest
from urllib.parse import urlsplit
from unittest.mock import patch

import team
from test_server2 import status
from test_v06 import settle
from server2.mobile09 import Gateway


class Phone(unittest.TestCase):
    def setUp(self):
        self.room=team.Room(probe=status)
        self.addCleanup(self.room.close)
        self.room.runner=lambda *a,**k:(json.dumps(dict(text="local",stance="讨论")),{})
        self.p=self.room.perform(dict(action="open_chat",mode="discussion",members=["s2_codex","s2_agy"],
                                      title="Demo group"))["project"]
        self.private=self.room.perform(dict(action="open_chat",mode="direct",members=["pi"]))["project"]
        self.clock=1000
        self.api=Gateway(self.room,lambda:False,clock=lambda:self.clock)
        self.addCleanup(self.api.close)
        self.api.online("https://test-only.trycloudflare.com")

    def link(self,p=None):
        p=p or self.p
        entry=self.api.admin(dict(action="issue",id=p["id"],confirm=True))
        link=urlsplit(entry["link"])
        self.assertEqual(link.scheme,"https")
        self.assertFalse(link.query)
        self.assertNotIn(p["id"],link.path)
        return link.path.split("/")[2],link.fragment

    def test_server_check_uses_no_credentials_or_model(self):
        from server2 import verify09
        def opened(edge):
            edge.online("https://fake-test-only.trycloudflare.com")
        def request(link,payload=None,cookie=""):
            if not payload:
                return 200,{},""
            try:
                view,key=g.exchange(link.path.split("/")[2],payload,cookie)
            except PermissionError:
                return 403,{},""
            return 200,view,key
        original=Gateway.admin
        r,g,ident=verify09.example()
        self.addCleanup(r.close)
        self.assertIsNone(r.archive)
        with patch.object(verify09,"example",return_value=(r,g,ident)),patch.object(
              verify09,"request",side_effect=request),patch.object(
              Gateway,"admin",autospec=True,side_effect=lambda api,m:opened(api) if m["action"]=="start" else original(api,m)):
            self.assertTrue(verify09.verify().startswith("PASS"))
        self.assertFalse(g.devices)

    def pair(self,p=None):
        self.slot,secret=self.link(p)
        claim,self.cookie=self.api.exchange(self.slot,{"action":"pair","code":secret},"")
        return claim

    def call(self,action="read",**options):
        return self.api.exchange(self.slot,dict(action=action,**options),self.cookie)[0]

    def post(self,view,action,**options):
        opts=dict(version=view["version"],seq=view["seq"],nonce=secrets.token_hex(16))
        opts.update(options)
        return self.call(action,**opts)

    def test_phone_image_scope_interrupt_and_idempotence(self):
        from server2.vision_sample import sample
        url=sample()[0]
        calls=[]
        def run(engine,prompt,model,effort,cancel,**kw):
            if kw.get("images"):
                calls.append(kw["images"])
            else:
                cancel.wait(2)
            return json.dumps(dict(stance="讨论",text="Synthetic")),dict(vision_source="native") if kw.get("images") else {}
        self.room.remote_runner=run
        page=self.pair()
        old=self.post(page,"say",text="@S2-Codex old")
        with self.assertRaises(ValueError):
            self.post(old,"interrupt",text="@S2-Codex invalid",images=["bad"])
        self.assertTrue(self.room.active)
        opts=dict(text="@S2-Codex check",images=[url],nonce=secrets.token_hex(16))
        self.post(old,"interrupt",**opts)
        self.post(old,"interrupt",**opts)
        settle(lambda:not self.room.active)
        self.assertEqual(calls,[[url]])
        updated=self.call()
        self.assertNotIn(url,str(updated))
        i=next(i for i,x in enumerate(updated["messages"]) if x.get("image_count"))
        self.assertEqual(self.call("image",index=i,number=0),dict(url=url))
        with self.assertRaises(ValueError):
            self.call("image",index=i,number=0,id=self.private["id"])
        self.call("leave")
        with self.assertRaises(PermissionError):
            self.call("image",index=i,number=0)

    def test_phone_group_images_need_no_transcription_permission(self):
        from server2.vision_sample import sample
        url=sample(True)[0]
        calls=[]
        def run(engine,prompt,model,effort,cancel,**opts):
            calls.append((engine,opts.get("images")))
            return json.dumps(dict(stance="讨论",text="Synthetic")),dict(vision_source="native")
        self.room.remote_runner=run
        self.post(self.pair(),"say",text="@所有人 比较",images=[url])
        settle(lambda:not self.room.active)
        updated=self.call()
        self.assertFalse(updated["paused"])
        self.assertEqual(len(calls),4)
        self.assertEqual({k for k,imgs in calls[:2] if imgs==[url]},{"codex","agy"})
        self.assertNotIn(url,str(updated))
        self.assertEqual([m.get("vision_source") for m in updated["messages"][-4:]],["native"]*4)

    def test_phone_and_desktop_share_group_when_pc_offline_and_interrupt_once(self):
        started=threading.Event()
        finish=threading.Event()
        self.addCleanup(finish.set)
        def turn(engine,prompt,model,effort,cancel,**kwargs):
            if "old" in prompt and "revised" not in prompt:
                started.set()
                finish.wait(3)
                return json.dumps(dict(stance="讨论",text="cancelled answer")),{}
            return json.dumps(dict(stance="讨论",text="fresh answer")),{}
        self.room.remote_runner=turn
        self.room.defer_local=lambda:True
        page=self.pair()
        self.assertFalse(page["desktop"])
        active=self.post(page,"say",text="old")
        self.assertTrue(started.wait(1))
        self.post(active,"say",text="queued")
        self.assertEqual(self.call()["waiting"],1)
        nonce=secrets.token_hex(16)
        update=self.post(active,"interrupt",text="@S2-Codex revised",nonce=nonce)
        self.post(active,"interrupt",text="@S2-Codex revised",nonce=nonce)
        with self.assertRaises(ValueError):
            self.post(active,"stop_turn")
        finish.set()
        settle(lambda:not self.room.active)
        actual=self.room.snapshot(self.p["id"])["project"]
        self.assertEqual(actual["round"],update["round"])
        self.assertEqual(actual["messages"][-1]["text"],"fresh answer")
        self.assertEqual(actual["calls"],1)
        self.assertFalse(actual["outbox"])
        self.assertNotIn("cancelled answer",str(self.call()))
        for action in ("shutdown","open_chat","provider","set_model","configure","attach_history"):
            with self.assertRaises(ValueError):
                self.post(update,action)
        with self.assertRaises(ValueError):
            self.post(update,"say",id=self.private["id"],text="should not be routed")
        self.assertEqual(len(self.room.snapshot()["projects"]),2)

    def test_one_use_scoped_link_and_immediate_revocation(self):
        slot,key=self.link()
        with self.assertRaises(PermissionError):
            self.api.exchange(slot,dict(action="pair",code="x"*43),"")
        data,cookie=self.api.exchange(slot,dict(action="pair",code=key),"")
        self.assertEqual(data["title"],self.p["title"])
        self.assertNotIn(self.private["id"],json.dumps(data))
        self.assertNotIn("sources",data)
        self.assertNotIn("ticket",data)
        with self.assertRaises(PermissionError):
            self.api.exchange(slot,dict(action="pair",code=key),"")
        with self.assertRaises(PermissionError):
            self.api.exchange(slot,dict(action="read"),"")
        with self.assertRaises(ValueError):
            self.api.exchange(slot,dict(action="read",id=self.private["id"]),cookie)
        self.api.admin(dict(action="revoke",device=slot))
        with self.assertRaises(PermissionError):
            self.api.exchange(slot,dict(action="read"),cookie)
        slot,key=self.link()
        self.clock+=600
        with self.assertRaises(PermissionError):
            self.api.exchange(slot,dict(action="pair",code=key),"")

    def test_same_account_is_opt_in_and_remains_visible_while_desktop_is_offline(self):
        import quota09
        p=self.room.perform(dict(action="open_chat",mode="discussion",members=["pi","s2_codex"]))["project"]
        self.room.info["server2"]["codex"]["quota"]=quota09.result([quota09.row(300,77)])
        self.room.info["quota"]=quota09.result([quota09.row(300,20)])
        self.assertFalse(self.pair(p)["desktop"])
        def members():
            return {m["role"]:m for m in self.call()["members"]}
        self.assertEqual(members()["pi"]["quota"]["windows"][0]["left"],20)
        self.room.info["shared_codex"]=True
        local,remote=members()["pi"],members()["s2_codex"]
        self.assertTrue(local["quota"]["shared"])
        self.assertFalse(local["online"])
        self.assertTrue(remote["online"])
        self.assertEqual(local["quota"]["windows"],remote["quota"]["windows"])
        self.assertEqual(local["quota"]["windows"][0]["left"],77)
        self.clock+=7*86400
        with self.assertRaises(PermissionError):
            self.call()

    def test_workbench_makes_the_qr_offline_for_a_single_selected_group(self):
        import beagleagent
        with patch("socket.create_connection",side_effect=AssertionError("external QR service")):
            info=beagleagent.phone_qr(self.api.admin(dict(action="issue",id=self.p["id"],confirm=True)))
            self.assertNotIn("link",info)
            self.assertGreater(info["qr"]["size"],33)
            self.assertRegex(info["qr"]["path"],r"^[0-9 Mhvz-]+$")
        self.assertFalse(self.api.admin({"action":"list"})["link"])
        with self.assertRaises(ValueError):
            self.link(self.private)
        self.api.admin({"action":"stop"})
        self.assertFalse(self.api.admin({"action":"list"})["devices"])
    def test_approve_current_proposal_only_and_never_start_experiment(self):
        self.room.runner=lambda *a,**k:(json.dumps(dict(text="SYNTHETIC",stance="支持")),{})
        p=self.room.perform(dict(action="open_chat",mode="research",members=["pi","dev","critic","check"],
              lead="pi",builder="dev",verifier="check",topic="Scope"))["project"]
        self.pair(p)
        settle(lambda:self.call()["stage"]=="draft")
        draft=self.call()
        self.assertEqual(draft["brief"],"SYNTHETIC")
        with self.assertRaises(ValueError):
            self.post(draft,"lock")
        self.post(draft,"lock",confirm=True)
        settle(lambda:self.call()["stage"]=="review")
        review=self.call()
        self.assertEqual(len(review["votes"]),3)
        with self.assertRaises(ValueError):
            self.post(review,"approve",confirm=True,seq=draft["seq"])
        self.post(review,"revise",text="Check the evidence",confirm=True)
        settle(lambda:self.call()["stage"]=="review")
        with self.assertRaises(ValueError):
            self.post(review,"approve",confirm=True)
        final=self.post(self.call(),"approve",confirm=True)
        self.assertEqual(final["stage"],"done")
        self.assertIn("未授权或执行实验",final["decision"])
        self.assertFalse(final["jobs"])

    def test_relay_only_serves_phone_routes_no_cache_and_requires_the_right_origin(self):
        from server2.edge09 import MobileHTTP
        server=MobileHTTP(self.api)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever,args=(.03,),daemon=True).start()
        self.addCleanup(server.shutdown)
        slot,key=self.link()
        origin=self.api.origin
        path="/d/"+slot+"/"
        def request(path,body=None,cookie="",source=origin):
            req=http.client.HTTPConnection(*server.server_address,timeout=2)
            headers={"Host":urlsplit(origin).netloc,"Origin":source,"Content-Type":"application/json",
                     "X-Beagle-Mobile":"09","Cookie":cookie}
            req.request("GET" if body is None else "POST",path,
                        None if body is None else json.dumps(body),headers)
            response=req.getresponse()
            raw=response.read()
            req.close()
            self.assertIn("no-store",response.getheader("Cache-Control"))
            return response.status,response.getheader("Set-Cookie",""),raw
        self.assertEqual(request("/room")[0],404)
        self.assertEqual(request("/talk",{})[0],404)
        self.assertNotIn(b"Demo group",request(path)[2])
        self.assertEqual(request(path,{"action":"read"})[0],403)
        claim={"action":"pair","code":key}
        self.assertEqual(request(path,claim,source="https://other.example")[0],403)
        status,cookie,response=request(path,claim)
        self.assertEqual(status,200)
        for flag in ("HttpOnly","Secure","SameSite=Strict","Path=/"):
            self.assertIn(flag,cookie)
        self.assertNotIn(key.encode(),response)
        cookie=cookie.split(";")[0]
        self.assertEqual(request(path,{"action":"read"},cookie)[0],200)
        self.assertEqual(request(path,{"action":"leave"},cookie)[0],200)
        self.assertEqual(request(path,{"action":"read"},cookie)[0],403)
