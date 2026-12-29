"""A fresh PC with no SSH, no persistent profile and no provider requests."""
import json
import unittest
from unittest.mock import patch

import collab
import portable08 as fmt
from test_server2 import status
from test_v06 import settle
from test_v08 import Cloud
from test_drive import CREDENTIALS
import local_workspace as local


def version(p):
    return {k:p[k] for k in ("id","ticket","seq")}


def direct():
    return dict(action="open_chat",mode="direct",members=["pi"])


class LocalWork(unittest.TestCase):
    def pc(self):
        room=local.Standalone(probe=status,refresh=False)
        self.addCleanup(room.close)
        return room

    def test_without_any_server_or_drive(self):
        room=self.pc()
        with patch("remote_link.request") as ssh:
            self.assertFalse(room.snapshot()["info"]["server2"])
            p=room.perform(direct())["project"]
            self.assertEqual(p["storage"],"memory")
            room.runner=lambda *a,**k: (json.dumps(dict(text="Hello",stance="讨论")),dict(input_tokens=1))
            room.perform(dict(version(p),action="say",text="A test"))
            settle(lambda:not room.snapshot(p["id"])["project"]["queue"])
            self.assertEqual(room.snapshot(p["id"])["project"]["messages"][-1]["text"],"Hello")
            self.assertEqual(room.drive.view()["pending"],0)
            ssh.assert_not_called()

    def test_recover_old_server_in_memory_no_replay_then_continue(self):
        original=collab.open_chat(direct(),self.pc().contacts,status())
        original.update(storage="drive",sources=[dict(name="Fiction",text="ORANGE-42")],
                        queue=[{"id":"old-job"}],outbox=[{"text":"do not send"}])
        remote=Cloud()
        fmt.publish(remote,remote.epoch,remote.workspace,"1".zfill(20),{original["id"]:original})
        blank=self.pc()
        with patch("portable08.unpack",side_effect=AssertionError("disk")),patch("remote_link.request") as ssh:
            blank.restore_archive(remote)
            p=blank.snapshot(original["id"])["project"]
            self.assertTrue(p["recovered"])
            self.assertFalse(p["queue"] or p["outbox"])
            with self.assertRaises(ValueError):
                blank.perform(dict(version(p),action="say",text="test"))
            with self.assertRaises(ValueError):
                blank.perform(dict(version(p),action="local_continue"))
            q=blank.perform(dict(version(p),action="local_continue",confirmed=True,cloud=False))["project"]
            self.assertNotEqual(q["id"],p["id"])
            self.assertEqual(q["kind"],"direct")
            self.assertEqual(q["sources"],p["sources"])
            self.assertFalse(q["queue"] or q["outbox"])
            self.assertFalse(blank.active)
            self.assertEqual(blank.snapshot(p["id"])["project"],p)
            ssh.assert_not_called()

    def test_cloud_new_only_verified_on_fresh_pc(self):
        files={}
        class Store:
            folder="private_folder"
            def restore(self):
                return local.read_devices(files.keys(),lambda name,size:files[name])
            def write(self,name,data):
                files[name]=data
                return files[name]
        with patch("local_workspace.connect_store",return_value=Store()):
            first=self.pc()
            old=first.perform(direct())["project"]
            params=dict(CREDENTIALS,action="connect",scope="new",method="device")
            first.drive.connect(params)
            settle(lambda:first.drive.view()["state"]=="ready")
            self.assertFalse(files)
            p=first.perform(dict(direct(),sources=[dict(name="Test",text="MEM-93")]))["project"]
            g=first.perform(dict(action="open_chat",mode="discussion",members=["pi","critic"]))["project"]
            settle(lambda:not first.drive.view()["pending"])
            self.assertEqual(len(files),2)
            self.assertNotIn(old["id"],str(files))
            self.assertNotIn(CREDENTIALS["client_secret"],str(files))
            first.close()
            blank=self.pc()
            blank.drive.connect(params)
            settle(lambda:blank.drive.view()["state"]=="ready")
            self.assertEqual(blank.snapshot(p["id"])["project"]["sources"][0]["text"],"MEM-93")
            self.assertEqual(blank.snapshot(g["id"])["project"]["kind"],"group")
            self.assertIsNone(blank.snapshot(old["id"])["project"])
            self.assertEqual(len(files),2)
            with self.assertRaises(ValueError):
                local.read_devices(files.keys(),lambda name,size:b"{}")

    def test_research_restores_without_any_cli_or_remote_login(self):
        research=collab.open_chat(dict(mode="research",members=["pi","dev","critic","check"],
             lead="pi",builder="dev",verifier="check",topic="Fictional study"),self.pc().contacts,status())
        research.update(storage="drive",brief="Stop at MARK-17",stage="draft",
                        sources=[dict(name="Fiction",text="SKY-81")])
        cloud=Cloud()
        fmt.publish(cloud,cloud.epoch,cloud.workspace,"1".zfill(20),{research["id"]:research})
        blank=local.Standalone(probe=lambda:dict(models={},ready=False,agy=dict(ready=False)),refresh=False)
        self.addCleanup(blank.close)
        with patch("remote_link.request") as ssh,patch.object(blank,"runner") as generation:
            blank.restore_archive(cloud)
            page=blank.snapshot(research["id"])
            self.assertFalse(page["contacts"])
            self.assertEqual(page["project"]["brief"],"Stop at MARK-17")
            self.assertTrue(page["project"]["recovered"])
            fork=blank.perform(dict(version(page["project"]),action="local_continue",confirmed=True,cloud=False))["project"]
            self.assertEqual(fork["mode"],"discussion")
            self.assertEqual(fork["sources"],research["sources"])
            self.assertIn("MARK-17",fork["messages"][-1]["text"])
            self.assertFalse(fork["queue"] or fork["outbox"] or blank.active)
            ssh.assert_not_called()
            generation.assert_not_called()

    def test_unavailable_remote_is_not_run_or_silently_replaced(self):
        blank=self.pc()
        old=collab.open_chat(direct(),blank.contacts,status())
        old["team"]["pi"].update(engine="codex",model="gpt-6.3-astra",effort="max")
        old.update(storage="drive",sources=[dict(name="Fiction",text="BIRD-23")])
        blank.add_readonly({old["id"]:old})
        source=blank.snapshot(old["id"])["project"]
        p=blank.perform(dict(version(source),action="local_continue",cloud=False,confirmed=True))["project"]
        with self.assertRaisesRegex(ValueError,"更换模型"):
            blank.perform(dict(version(p),action="say",text="test"))
        self.assertFalse(blank.snapshot(p["id"])["project"]["queue"])
        next_slot=blank.perform(dict(version(p),member="pi",action="set_model",engine="local",name="Scout",
                                     model="gpt-6.3-astra",effort="max"))["project"]
        self.assertEqual(next_slot["sources"],source["sources"])
        self.assertEqual(next_slot["team"]["pi"]["engine"],"local")
        self.assertEqual(source["team"]["pi"]["engine"],"codex")

    def test_readback_mismatch_does_not_count_as_a_backup(self):
        from unittest.mock import MagicMock
        pc=self.pc()
        pc.drive.client=MagicMock()
        pc.drive.state="ready"
        pc.drive.client.write.return_value=b"wrong"
        p=pc.perform(direct())["project"]
        settle(lambda:bool(pc.drive.view()["problem"]))
        self.assertEqual(pc.drive.view()["pending"],1)
        self.assertFalse(pc.drive.view()["verified"])
        pc.drive.client.write.side_effect=lambda name,data:data
        pc.drive.connect({"action":"retry"})
        settle(lambda:not pc.drive.view()["pending"])
        self.assertEqual(pc.drive.view()["verified"][p["id"]],p["seq"])
