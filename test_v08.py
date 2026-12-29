"""Drive transport, session boundaries, disconnect and recovery, with in-memory fixtures."""
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import threading
import time
import unittest
from unittest.mock import patch

import drive
import portable08 as fmt
from server2 import keeper,login08,rclone08,resident
from test_drive import CREDENTIALS
from test_server2 import status
from test_v06 import settle
from tools import verify08
from tools import drill08


TOKEN=dict(access_token="fiction_access",refresh_token="fiction_refresh",deadline=time.monotonic()+3600)
ITEM=dict(id="private_file_id",shared=False,ownedByMe=True,trashed=False,mimeType="application/json",
          appProperties=drive.MARK)


class Cloud:
    folder="private_archive"
    epoch="Epoch-000001_Server2"
    workspace="1000000000000001"
    def __init__(self):
        self.files={fmt.epoch_path(self.epoch):fmt.marker(self.epoch,self.workspace)}
        self.lock=threading.RLock()
        self.broken=False

    def names(self,folder):
        return [k.rsplit("/",1)[1] for k in self.files if k.rsplit("/",1)[0]==folder]

    def guard(self):
        fmt.check(not self.broken and fmt.head(self.names("Workspace/Epochs"))==self.epoch)

    def put(self,key,data):
        self.guard()
        fmt.check(self.files.setdefault(key,data)==data)
        return fmt.reference(key,data)

    def read(self,key,size):
        return self.files[key]


class Rotation(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from server2 import rotate08, drive_login07
        self.module=rotate08
        self.old=dict(credentials=dict(client_id="10000-abc.apps.googleusercontent.com",
                                      client_secret="old-credential-test-only"),
                      refresh_token="old",epoch=Cloud.epoch,folder=Cloud.folder,workspace=Cloud.workspace)
        self.stored=json.dumps(self.old).encode()
        self.status=dict(release="0.8",service="local",active=0,archive=dict(state="ready",pending=0),
                         drive=dict(folder=Cloud.folder,epoch=Cloud.epoch,transport="rclone",state="ready",
                                    saved_client=True,problem="",pending=0))
        path=SimpleNamespace(read_bytes=lambda:self.stored)
        self.token=dict(refresh_token="new")
        self.device=SimpleNamespace(CLIENT=SimpleNamespace(exists=lambda:False),validate=drive_login07.validate,
                                    authorize=lambda *a,**k:self.token,read_private=lambda p:json.loads(self.stored),
                                    write_private=lambda p,b:setattr(self,"stored",b))
        self.login=SimpleNamespace(STORE=path,activate=lambda call:None)
        self.transport=SimpleNamespace(renew=lambda grant:self.token,Client=lambda *a,**k:Cloud())

    def run_change(self,secret="new-credential-test-only"):
        with patch.object(self.module.getpass,"getpass",return_value=secret),patch("builtins.print") as out:
            code=self.module.rotate(self.device,self.login,self.transport,lambda m:self.status)
            self.assertNotIn(secret,str(out.call_args_list))
            return code

    def test_same_or_short_lived_grant_keeps_old(self):
        self.assertEqual(self.run_change(self.old["credentials"]["client_secret"]),22)
        self.token["refresh_token_expires_in"]=604800
        self.assertEqual(self.run_change(),24)
        self.assertEqual(json.loads(self.stored),self.old)

    def test_new_pair_and_original_identity(self):
        self.assertEqual(self.run_change(),0)
        result=json.loads(self.stored)
        self.assertEqual(result["credentials"]["client_secret"],"new-credential-test-only")
        self.assertEqual(result["refresh_token"],"new")
        for field in ("folder","workspace","epoch"):
            self.assertEqual(result[field],self.old[field])

    def test_failed_reload_rolls_back(self):
        with patch.object(self.login,"activate",side_effect=[RuntimeError(),None]) as activate:
            self.assertEqual(self.run_change(),28)
            self.assertEqual(activate.call_count,2)
        self.assertEqual(json.loads(self.stored),self.old)


class Transport(unittest.TestCase):
    def setUp(self):
        with patch.object(rclone08.Client,"_folder",return_value="private_archive"):
            self.client=rclone08.Client("",CREDENTIALS,dict(TOKEN))

    def test_short_lived_environment_only_no_command_or_secret_in_config(self):
        with patch("subprocess.run",return_value=subprocess.CompletedProcess([],0,b"ok",b"")) as run:
            self.client._pipe("private_archive","item.json","rcat",2,b"ok")
            args=run.call_args.args[0]
            kw=run.call_args.kwargs
            self.assertEqual(args[1:3],["rcat","beagle:item.json"])
            self.assertEqual(kw["input"],b"ok")
            self.assertIn("/dev/null",args)
            self.assertNotIn("fiction_access",str(args))
            self.assertNotIn("fiction_refresh",str(kw))
            self.assertNotIn(CREDENTIALS["client_secret"],str(kw))
            env=kw["env"]
            self.assertEqual(env["RCLONE_CONFIG_BEAGLE_SCOPE"],"drive.file")
            self.assertEqual(json.loads(env["RCLONE_CONFIG_BEAGLE_TOKEN"])["access_token"],"fiction_access")
            self.client._pipe("private_archive","item.json","cat",2)
            self.assertEqual(run.call_args.args[0][-2:],["--count","3"])

    def test_refresh_and_redacted_errors(self):
        self.client.token["deadline"]=0
        failure=subprocess.CompletedProcess([],1,b"",b"401 secret-forbidden")
        with patch("drive.token_exchange",return_value=dict(TOKEN)) as refresh,patch("subprocess.run",return_value=failure):
            with self.assertRaises(drive.DriveError) as exc:
                self.client._pipe("private_archive","item.json","cat",2)
            self.assertNotIn("secret-forbidden",str(exc.exception))
            self.assertEqual(refresh.call_args.args[0]["grant_type"],"refresh_token")
            self.assertEqual(self.client.token["deadline"],0)

    def test_folder_and_marker_policy(self):
        self.client.epoch=Cloud.epoch
        for invalid in ("../data","research/../../a","direct/custom-title.json"):
            with self.assertRaises(fmt.Invalid):
                self.client.put(invalid,b"abc")
        for items in ([dict(ITEM,shared=True)],[dict(ITEM,appProperties={})],[ITEM,ITEM],[dict(ITEM,trashed=True)]):
            with patch.object(self.client,"_meta",return_value={"files":[dict(i,name="item.json") for i in items]}),patch.object(self.client,"_pipe") as send:
                with self.assertRaises((drive.DriveError,fmt.Invalid)):
                    self.client._file(self.client._list("folder_12","item.json")["item.json"])
                send.assert_not_called()

    def test_refresh_persisted_on_server_only(self):
        with patch.object(login08.device,"authorize",return_value=TOKEN),patch.object(login08,"Client",return_value=self.client), \
                patch.object(login08.device,"write_private") as save,patch("webbrowser.open") as opened, \
                patch.object(self.client,"claim"),patch.object(Path,"exists",return_value=False):
            login08.login({},CREDENTIALS,True)
            self.assertEqual(save.call_args.args[0],login08.STORE)
            self.assertNotIn(b"fiction_access",save.call_args.args[1])
            self.assertIn(b"fiction_refresh",save.call_args.args[1])
            opened.assert_not_called()

    def test_epoch_conflicts_and_lost_visibility(self):
        for names in ([],["Epoch-000002_New.json"],["Epoch-000001_A.json","Epoch-000001_B.json"]):
            with self.assertRaises(fmt.Invalid):
                fmt.head(names)
        cloud=Cloud()
        cloud.files["Workspace/Epochs/Epoch-000002_New.json"]=b""
        with self.assertRaises(fmt.Invalid):
            cloud.put("old.json",b"blocked")
        self.assertNotIn("old.json",cloud.files)
        with patch.object(self.client,"_list",return_value={}),patch.object(self.client,"_meta") as post:
            with self.assertRaises(fmt.Invalid):
                self.client._folder("root","BeagleAgent",False)
            post.assert_not_called()


@unittest.skipIf(os.name=="nt" and not hasattr(sqlite3.Connection,"serialize"),
                 "Run Windows RAM-only snapshot tests with Python 3.11 or later")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.db=keeper.connect(":memory:",check_same_thread=False)
        self.cloud=Cloud()
        self.calls=[]
        self.gate=threading.Event()
        self.gate.set()
        def fake_turn(engine,prompt,model,effort,cancel,**kwargs):
            self.calls.append(engine)
            self.gate.wait(1)
            return json.dumps({"text":"5","stance":"讨论"}),dict(vision_source="native") if kwargs.get("images") else {}
        agents=status()["server2"]
        agents["codex"]["models"]=resident.worker.MODELS["codex"]
        with patch.object(keeper,"connect",return_value=self.db):
            self.hub=resident.Hub(Path("unused"),lambda:agents,fake_turn,release="0.8")
        self.addCleanup(self.hub.close)
        self.room=self.hub.room
        self.store=self.room.drive
        self.store.state="ready"
        self.store.client=self.cloud
        self.store.epoch=self.cloud.epoch
        self.store.folder=self.cloud.folder

    def new(self):
        return self.room.perform(dict(action="open_chat",mode="direct",members=["s2_codex"]))["project"]

    def test_rotation_check_is_idempotent_and_uses_no_models(self):
        from tools import rotate08
        hub=self.hub
        class RPC:
            def call(self,op,**fields):
                return hub.handle(dict(op=op,**fields))
        sleep=time.sleep
        with patch.object(Path,"is_file",return_value=True), patch("builtins.print"), \
                patch.object(rotate08.time,"sleep",side_effect=lambda _:sleep(.02)):
            rotate08.verify(RPC(),True)
            rotate08.verify(RPC(),True)
            rotate08.verify(RPC(),False)
        self.assertFalse(self.calls)
        self.assertEqual(len(self.room.projects),1)
        self.assertFalse(self.store.pending)

    def test_recover_image_without_server_from_snapshot_and_text(self):
        from server2.vision_sample import sample
        p=self.new()
        url=sample()[0]
        self.room.perform(dict(action="say",text="",images=[url],ticket=p["ticket"],id=p["id"]))
        settle(lambda:not self.room.active and not self.store.pending)
        index=fmt.open_archive(self.cloud)
        for use_text in (False,True):
            docs,method=fmt.recover(index,self.cloud.read,text_only=use_text)
            self.assertEqual(method,"jsonl" if use_text else "sqlite")
            self.assertEqual(docs[p["id"]]["messages"][-2]["images"],[url])

    def test_no_old_data_no_wrong_route(self):
        self.store.state="off"
        with self.assertRaisesRegex(ValueError,"Drive"):
            self.new()
        with self.assertRaisesRegex(ValueError,"Server2"):
            self.hub.handle({"op":"begin"})
        self.store.state="ready"
        old=dict(id="ab"*8,messages=[{"text":"LEGACY_ONLY"}],storage="server2")
        with self.room.lock:
            self.room.archive.enqueue("save",old)
        self.assertEqual(len(self.cloud.files),1)
        p=self.new()
        settle(lambda:not self.store.pending)
        self.assertTrue(all(b"LEGACY_ONLY" not in v and old["id"] not in k for k,v in self.cloud.files.items()))
        with self.assertRaises(KeyError):
            self.room.archive.readback(old["id"])
        self.assertTrue(self.room.archive.readback(p["id"])["verified"])

    def test_failed_readback_retry_and_restart(self):
        self.cloud.broken=True
        p=self.new()
        settle(lambda:self.store.problem)
        self.assertEqual(self.db.execute("SELECT count(*) FROM uploads08").fetchone()[0],1)
        self.cloud.broken=False
        self.room.archive.flush()
        body=self.db.execute("SELECT body FROM state WHERE id=?",(p["id"],)).fetchone()[0]
        self.assertNotIn("ticket",body)
        ref=json.loads(body)
        self.assertEqual(ref["kind"],"direct")
        self.assertEqual(self.db.execute("SELECT count(*) FROM uploads08").fetchone()[0],0)
        index=fmt.open_archive(self.cloud)
        data,mode=fmt.recover(index,self.cloud.read)
        self.assertEqual(mode,"sqlite")
        self.cloud.files[index["snapshot"]["path"]]=b"corrupt"
        self.assertEqual(fmt.recover(index,self.cloud.read),(data,"jsonl"))
        self.cloud.files[index["sessions"][p["id"]]["parts"][0]["path"]]=b"damaged"
        with self.assertRaises(fmt.Invalid):
            fmt.recover(index,self.cloud.read,True)

    def test_never_acknowledge_a_write_that_arrived_during_upload(self):
        cloud=self.cloud
        p=self.new()
        original=cloud.put
        def write_while_busy(key,data):
            cloud.put=original
            with self.room.lock:
                item=self.room.projects[p["id"]]
                item["messages"].append({"role":"me","text":"second version"})
                item["seq"]+=1
                self.room.archive.enqueue("say",item)
            return original(key,data)
        cloud.put=write_while_busy
        self.room.archive.flush()
        self.assertIn(p["id"],self.store.pending)
        self.room.archive.flush()
        self.assertFalse(self.store.pending)
        docs,mode=fmt.recover(fmt.open_archive(cloud),cloud.read,True)
        self.assertEqual(docs[p["id"]]["messages"][0]["text"],"second version")

    def test_new_permission_must_be_granted_at_creation(self):
        with self.room.lock:
            p=dict(id="1234567890abcdef",messages=[],storage="drive")
            with self.assertRaises(ValueError):
                self.room.archive.enqueue("say",p)
        self.assertFalse(self.store.assigned)
        self.assertFalse(self.store.pending)

    def test_pending_job_survives_process_restart_without_replay(self):
        from server2.backup08 import Journal
        from team import Room
        p=self.new()
        with self.room.lock:
            saved=self.db.serialize()
        db=keeper.connect(":memory:",check_same_thread=False)
        db.deserialize(saved)
        r=Room(probe=lambda:dict(models={},ready=False))
        r.drive=rclone08.RcloneDrive(r,Path("unused"))
        r.archive=Journal(r,db)
        self.addCleanup(r.close)
        r.archive.restore()
        self.assertIn(p["id"],r.drive.pending)
        self.assertNotEqual(r.projects[p["id"]]["ticket"],p["ticket"])
        self.assertFalse(r.active)

    def test_end_to_end_dry_run_of_once_only_verification(self):
        hub=self.hub
        class RPC:
            def call(self,op,**fields):
                return hub.handle(dict(op=op,**fields))
            def close(self):
                pass
        original=time.sleep
        with patch.object(Path,"is_file",return_value=True), \
                patch.object(verify08.time,"sleep",side_effect=lambda _:original(.01)), \
                patch("builtins.print"):
            verify08.run(RPC(),False)
            verify08.run(RPC(),True)
            with self.assertRaises(SystemExit):
                verify08.run(RPC(),False)
        self.assertEqual(self.calls,["codex"])
        self.assertEqual({p["kind"] for p in self.room.archive.prior.values()},{"direct","group"})
        self.assertEqual(len(self.cloud.names(self.cloud.epoch+"/Backups/Restore_Index")),3)
        files=self.room.archive.readback(drill=list(self.room.projects))
        report=drill08.simulate(files)
        self.assertEqual([t["mode"] for t in report["reports"]],["sqlite","jsonl"])
        self.assertLess(report["seconds"],600)


if __name__=="__main__":
    unittest.main()
