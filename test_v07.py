"""All server, desktop, database and Drive fixtures stay in process memory."""
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

import archive
import collab
import drive
import windows07
from server2 import keeper,resident
from server2.store07 import ServerDrive
from test_drive import Files,CONNECT
from test_server2 import status
from test_team import mixed_probe
from test_v06 import settle


class LocalProtocol:
    def __init__(self,hub):
        self.hub=hub
    def call(self,op,**kwargs):
        return self.hub.handle(dict(op=op,**kwargs))
    def close(self):
        pass


class Flow(unittest.TestCase):
    def setUp(self):
        self.db=keeper.connect(":memory:",check_same_thread=False)
        self.cloud=Files()
        self.calls=[]
        self.gate=threading.Event()
        self.gate.set()
        def turn(engine,prompt,model,effort,cancel,**kwargs):
            self.calls.append((engine,prompt))
            self.gate.wait(2)
            return json.dumps(dict(text="虚构答复",stance="讨论")),{}
        with patch.object(keeper,"connect",return_value=self.db):
            self.hub=resident.Hub(Path("unused"),lambda:status()["server2"],turn)
        self.addCleanup(self.hub.close)
        self.r=self.hub.room
        self.r.drive.client=self.cloud
        self.r.drive.folder=self.cloud.folder
        self.r.drive.state="ready"
        self.b=windows07.Bridge("http://127.0.0.1:8794/",LocalProtocol(self.hub),False)
        self.b.info=mixed_probe()
        self.b.tick()
        self.addCleanup(self.b.close)

    def new(self,roles=None,mode="direct",**kwargs):
        p=self.b.perform(dict(action="open_chat",members=roles or ["s2_codex"],mode=mode,**kwargs))["project"]
        self.settled(p)
        return p

    def settled(self,p):
        settle(lambda:not self.r.archive.count and not self.r.snapshot(p["id"])["project"]["queue"])

    def send(self,p):
        self.b.perform(dict(action="say",text="只讨论虚构样本",ticket=p["ticket"],id=p["id"]))

    def test_real_protocol_no_disk_and_no_cloud_pre_auth(self):
        self.assertEqual(archive.command("hub")[-1],"beagle-hub-v2")
        self.assertEqual(self.b.snapshot()["release"],"0.7")
        self.r.drive.state="off"
        with self.assertRaisesRegex(ValueError,"Drive"):
            self.new()
        self.assertEqual(len(self.r.projects),0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM state").fetchone()[0],0)

    def test_server_finishes_multiple_waves_after_client_detach(self):
        p=self.new(["s2_codex","s2_agy","s2_claude"],"discussion")
        self.gate.clear()
        self.send(p)
        settle(lambda:len(self.calls)==3)
        self.b.close()
        self.assertFalse(self.hub.status()["desktop"])
        self.gate.set()
        self.settled(p)
        self.assertEqual(len(self.calls),6)
        self.assertEqual(self.hub.status()["drive"]["pending"],0)
        body=self.db.execute("SELECT body FROM state WHERE id=?",(p["id"],)).fetchone()[0]
        self.assertNotIn("虚构",body)
        data=json.loads(drive.read_verified(self.cloud,json.loads(body)))
        self.assertEqual(data["project"]["calls"],6)

    def test_mixed_reconnect_resumes_queued_local_once(self):
        p=self.new(["s2_codex","pi"],"independent")
        self.hub.desktop.detach()
        self.hub.presence()
        self.send(p)
        settle(lambda:len(self.calls)==1 and not self.r.active)
        with patch("team.route",return_value=(json.dumps(dict(stance="讨论",text="本机回答")),{})) as route:
            self.b.tick()
            settle(lambda:bool(self.hub.desktop.jobs))
            self.b.tick()
            self.settled(p)
            self.assertEqual(route.call_count,1)
            self.assertEqual(len(self.calls),1)

    def test_screenshot_follows_a_single_task_to_windows(self):
        from server2.vision_sample import sample
        image=sample()[0]
        p=self.new(["pi"])
        with patch("team.route",return_value=(json.dumps(dict(stance="讨论",text="seen")),dict(vision_source="native"))) as route:
            self.b.perform(dict(action="say",text="",images=[image],ticket=p["ticket"],id=p["id"]))
            settle(lambda:bool(self.hub.desktop.jobs))
            self.b.tick()
            self.settled(p)
            self.assertEqual(route.call_count,1)
            self.assertEqual(route.call_args.kwargs["images"],[image])
            self.assertNotIn(image,route.call_args.args[0])
        current=self.b.snapshot(p["id"])["project"]
        index=next(i for i,m in enumerate(current["messages"]) if m.get("image_count"))
        self.assertEqual(self.b.image(p["id"],index,0)["url"],image)

    def test_four_readers_across_bridge_exchange_only_after_gemini(self):
        from server2.vision_sample import sample
        image=sample(True)[0]
        p=self.new(["pi","s2_codex","s2_claude","gemini"],"discussion")
        hold=threading.Event()
        calls=[]
        def respond(host,prompt,model,effort,cancel,**opts):
            calls.append((host,prompt,opts.get("images")))
            if model.startswith("gemini-"):
                hold.wait(4)
            raw=json.dumps(dict(text="evidence-"+host+"-"+model,stance="讨论"))
            return raw,dict(vision_source="native")
        self.r.remote_runner=respond
        self.addCleanup(hold.set)
        def cycle(n):
            self.b.tick()
            return self.r.projects[p["id"]]["calls"]==n
        with patch("team.route",side_effect=lambda *a,**kw:respond("desktop",*a,**kw)):
            self.b.perform(dict(action="say",text="@所有人 核对粉色标记",images=[image],ticket=p["ticket"],id=p["id"]))
            settle(lambda:cycle(3) and len(calls)==4)
            self.assertCountEqual([h for h,_,_ in calls],["desktop","desktop","codex","claude"])
            self.assertTrue(all("evidence-" not in text for _,text,_ in calls))
            hold.set()
            settle(lambda:cycle(8))
            self.settled(p)
        self.assertEqual(len(calls),8)
        self.assertTrue(all(pics==[image] and image not in text for _,text,pics in calls))
        self.assertTrue(all("evidence-desktop-gemini" in text for _,text,_ in calls[4:]))
        s=self.b.snapshot(p["id"])
        self.assertTrue(s["direct_vision"])
        self.assertTrue(all(m.get("vision_source")=="native" for m in s["project"]["messages"][-8:]))

    def test_desktop_cannot_request_drive_login(self):
        self.r.drive.state="off"
        with patch("webbrowser.open") as launch,patch.object(self.r.drive,"begin") as begin:
            with self.assertRaisesRegex(ValueError,"Server2"):
                self.b.connect(CONNECT)
            self.hub.desktop.open="drive"
            self.b.tick()
            launch.assert_not_called()
            begin.assert_not_called()
            self.assertFalse(self.cloud.files)
            self.assertEqual(self.hub.status()["drive"]["state"],"off")

    def test_failed_readback_keeps_queue_and_retries(self):
        self.cloud.broken=True
        p=self.b.perform(dict(action="open_chat",mode="direct",members=["s2_codex"]))["project"]
        settle(lambda:self.r.archive.state=="drive_error")
        self.assertEqual(self.db.execute("SELECT count(*) FROM outbox07").fetchone()[0],1)
        self.assertEqual(keeper.revision(self.db),"")
        self.cloud.broken=False
        self.r.archive.changed.set()
        self.settled(p)
        self.assertEqual(self.db.execute("SELECT count(*) FROM outbox07").fetchone()[0],0)

    def test_selected_chat_stays_in_one_project_and_out_of_blind_review(self):
        first=self.new()
        selected=[dict(name="甲",text="样本编码 SKY931")]
        self.b.perform(dict(action="attach_history",sources=selected,id=first["id"],seq=first["seq"],ticket=first["ticket"]))
        self.send(first)
        self.settled(first)
        self.assertIn("SKY931",self.calls[0][1])
        other=self.new()
        self.send(other)
        self.settled(other)
        blind=self.new(["s2_codex","s2_agy"],"blind",sources=selected)
        self.send(blind)
        self.settled(blind)
        self.assertNotIn("SKY931",str(self.calls[1:]))
        ref=self.r.drive.refs[first["id"]]
        self.assertIn(b"SKY931",drive.read_verified(self.cloud,ref))
        self.assertNotIn(b"SKY931",drive.read_verified(self.cloud,self.r.drive.refs[other["id"]]))
        with self.assertRaises(ValueError):
            collab.attach_history(dict(first,storage="server2"),selected)
        with self.assertRaises(ValueError):
            collab.attach_history(first,[dict(name="bad",text="client_secret=syntheticsecret")])

    def test_research_team_all_server(self):
        team=["s2_pi","s2_codex","s2_claude","s2_agy","s2_check"]
        p=self.new(team,"research",lead=team[0],builder=team[1],verifier=team[-1],
                   topic="虚构数据",sources=[dict(name="已确认",text="SKY023")])
        self.assertEqual(self.r.snapshot(p["id"])["project"]["stage"],"draft")
        self.assertIn("SKY023",self.calls[0][1])
        self.assertEqual(p["team"]["s2_check"]["effort"],"max")


if __name__=="__main__":
    unittest.main()
