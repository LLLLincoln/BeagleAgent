"""All samples, both archive endpoints, and OAuth responses are synthetic."""
import http.client
import json
from contextlib import closing
import threading
import unittest
from unittest.mock import patch

import archive
import beagleagent
import drive
import team
from server2 import keeper
from test_server2 import status
from test_team import Responder
from test_v06 import params,settle


CREDENTIALS={"client_id":"999-fiction.apps.googleusercontent.com","client_secret":"fictional_secret"}
CONNECT=dict(CREDENTIALS,action="connect",scope="new")


class Files:
    folder="fictional_private_folder"
    def __init__(self):
        self.files={}
        self.broken=False

    def put(self,name,body):
        self.files[name]=body

    def get(self,name,size):
        return b"corrupt" if self.broken else self.files[name]


class Routing(unittest.TestCase):
    def new_room(self):
        room=team.Room(Responder(),status)
        self.addCleanup(room.close)
        room.archive=archive.Archive(room,"http://127.0.0.1/")
        room.archive.state="ready"
        self.addCleanup(setattr,room,"archive",None)
        return room

    def setUp(self):
        self.room=self.new_room()
        self.cloud=Files()
        self.db=keeper.connect(":memory:")
        self.addCleanup(self.db.close)
        mocked=patch("drive.Client",return_value=self.cloud)
        mocked.start()
        self.addCleanup(mocked.stop)

    def connect(self,room):
        room.drive.connect(CONNECT)
        settle(lambda:room.drive.state!="authorizing")
        self.assertEqual(room.drive.state,"ready",room.drive.problem)

    def save(self):
        a=self.room.archive
        rev,body=a.pending.get(timeout=2)
        self.room.drive.push(rev)
        packet=json.loads(body)
        keeper.save(self.db,packet)
        a._ack(rev)
        return packet["project"]

    def open(self,mode="direct",title="新会话"):
        return self.room.perform({"action":"open_chat","members":["pi"] if mode=="direct" else ["pi","dev"],
                                  "mode":mode,"title":title})["project"]

    def test_three_existing_sessions_never_migrate_including_when_updated(self):
        old=[self.open(title="existing") for _ in range(3)]
        for _ in old:
            self.save()
        self.connect(self.room)
        self.assertFalse(self.cloud.files)
        self.room.perform(dict(action="say",text="server-only",id=old[0]["id"],ticket=old[0]["ticket"]))
        self.save()
        self.assertIn("server-only",str(self.save()))
        self.assertFalse(self.cloud.files)
        self.room.set_credits(params())
        for mode in ("direct","discussion"):
            p=self.open(mode,title="private-title")
            marker=self.save()
            self.assertEqual(marker["storage"],drive.INDEX)
            self.assertNotIn(p["title"],str(marker))
            self.assertFalse(marker["messages"])
            self.assertEqual(self.cloud.files[drive.filename(marker)].count(b"private-title"),1)
        self.assertEqual(len(self.cloud.files),2)
        for body in self.cloud.files.values():
            for token in (b"existing",b"server-only",b'"ticket"',params()["secret"].encode()):
                self.assertNotIn(token,body)

    def test_upload_failure_preserves_committed_slot_and_stops_dispatch(self):
        self.connect(self.room)
        p=self.open()
        previous=self.save()
        self.room.perform(dict(action="say",text="drive-only",id=p["id"],ticket=p["ticket"]))
        rev,packet=self.room.archive.pending.get(timeout=1)
        self.assertNotIn(b"drive-only",packet)
        self.cloud.broken=True
        with self.assertRaises(drive.DriveError):
            self.room.drive.push(rev)
        self.assertTrue(self.room.drive.view()["pending"])
        self.assertFalse(self.room.runner.calls)
        self.cloud.broken=False
        self.assertNotIn(b"drive-only",drive.read_verified(self.cloud,previous))
        self.room.drive.push(rev)
        self.room.drive.push(rev)
        keeper.save(self.db,json.loads(packet))
        self.room.archive._ack(rev)
        final=self.save()
        self.assertEqual(len(self.cloud.files),2)
        self.assertIn(b"drive-only",drive.read_verified(self.cloud,final))
        self.assertEqual(final["slot"],previous["slot"])
        self.assertFalse(self.room.drive.view()["pending"])

    def test_restore_requires_same_folder_and_intact_snapshot_then_pauses(self):
        self.connect(self.room)
        p=self.open()
        self.save()
        self.room.perform(dict(action="say",text="one unfinished request",id=p["id"],ticket=p["ticket"]))
        rev,packet=self.room.archive.pending.get(timeout=1)
        self.room.drive.push(rev)
        marker=json.loads(packet)["project"]
        other=self.new_room()
        other.restore({p["id"]:marker})
        self.assertFalse(other.projects)
        self.assertEqual(other.drive.state,"locked")
        with self.assertRaises(ValueError):
            other.perform(dict(action="open_chat",mode="direct",members=["pi"]))
        self.cloud.broken=True
        other.drive.connect(CONNECT)
        settle(lambda:other.drive.state=="error")
        self.assertFalse(other.projects)
        self.cloud.broken=False
        self.connect(other)
        restored=other.snapshot(p["id"])["project"]
        self.assertTrue(restored["paused"])
        self.assertNotEqual(restored["ticket"],p["ticket"])
        self.assertFalse(other.runner.calls)
        with self.assertRaises(ValueError):
            self.new_room().restore({p["id"]:dict(marker,id="../other")})

    def test_drive_endpoint_scope_origin_and_no_cache(self):
        server=beagleagent.WebServer(("127.0.0.1",0),beagleagent.Handler)
        server.room=self.room
        server.key=""
        t=threading.Thread(target=server.serve_forever,args=(.02,),daemon=True)
        t.start()
        try:
            origin=f"http://127.0.0.1:{server.server_port}"
            for src,body,code in [("https://other.invalid",CONNECT,403),(None,CONNECT,400),
                                  (origin,dict(CONNECT,scope="all"),400),(origin,CONNECT,202)]:
                headers={"X-Beagle":"workspace","Content-Type":"application/json"}
                if src:
                    headers.update(Origin=src)
                c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
                c.request("POST","/drive",json.dumps(body) if code==202 or src==origin else None,headers)
                result=c.getresponse()
                response=result.read()
                self.assertEqual(result.status,code,response)
                self.assertIn("no-store",result.headers["Cache-Control"])
                self.assertNotIn(b"token",response)
                self.assertNotIn(b"fictional_secret",response)
                c.close()
        finally:
            server.shutdown()
            server.server_close()
            t.join(1)


def private(ident,mime=drive.FOLDER):
    return dict(id=ident,shared=False,trashed=False,ownedByMe=True,appProperties={"beagle":"v1"},mimeType=mime)


class Transport(unittest.TestCase):
    @patch("drive.authorize")
    @patch.object(drive.Client,"_meta")
    def test_private_only_new_directories_and_data_transfer(self,api,oauth):
        api.side_effect=[{"files":[]},private("rootTest1234"),{"files":[]},private(Files.folder),
                         private(Files.folder),{"files":[]},{"files":[private("fileTest1234","application/json")]}]
        client=drive.Client("",CREDENTIALS)
        self.assertEqual(api.call_args_list[1].args[2]["name"],"BeagleAgent")
        self.assertEqual(api.call_args_list[3].args[2]["parents"],["rootTest1234"])
        with patch.object(client,"_request") as request:
            request.side_effect=[(b"","https://www.googleapis.com/upload/drive/v3/files?upload_id=fiction"),
                                 (json.dumps(private("fileTest1234","application/json")).encode(),None),
                                 (b"data",None)]
            client.put("sample-A.json",b"data")
            self.assertEqual(client.get("sample-A.json",4),b"data")
            self.assertEqual(request.call_args_list[1].args[2],b"data")
            self.assertEqual(request.call_args_list[2].kwargs["limit"],5)

    @patch("drive.authorize")
    @patch.object(drive.Client,"_meta")
    def test_reconnect_never_creates_on_wrong_account_or_adopts_shared_folder(self,api,oauth):
        for files in ([],[dict(private("sharedFolder"),shared=True)],[private("wrongFolder")]):
            api.return_value={"files":files}
            with self.assertRaises(drive.DriveError):
                drive.Client(Files.folder,CREDENTIALS)
        self.assertTrue(all(len(call.args)==1 for call in api.call_args_list))

    @patch("drive.authorize")
    @patch.object(drive.Client,"_meta")
    def test_no_external_upload_or_shared_folder(self,api,oauth):
        api.side_effect=[{"files":[private("rootTest1234")]},{"files":[private(Files.folder)]},
                         dict(private(Files.folder),shared=True),private(Files.folder),{"files":[]}]
        client=drive.Client(Files.folder,CREDENTIALS)
        with patch.object(client,"_request",return_value=(b"","https://other.invalid/upload/drive/v3/files?x")) as req:
            with self.assertRaises(drive.DriveError):
                client.put("sample-A.json",b"data")
            req.assert_not_called()
            with self.assertRaises(drive.DriveError):
                client.put("sample-A.json",b"data")
            self.assertEqual(req.call_count,1)
            self.assertNotIn(b"data",req.call_args.args)

    @patch("drive.token_exchange")
    @patch("drive.webbrowser.open")
    def test_oauth_loopback_pkce_state_and_scope(self,launch,exchange):
        from urllib.parse import parse_qs,urlsplit
        def return_code(url,**kwargs):
            self.assertNotIn(CREDENTIALS["client_secret"],url)
            options=parse_qs(urlsplit(url).query)
            self.assertEqual(options["scope"],[drive.SCOPE])
            self.assertEqual(options["code_challenge_method"],["S256"])
            self.challenge=options["code_challenge"][0]
            target=urlsplit(options["redirect_uri"][0])
            def visit():
                for value in ("not-the-state",options["state"][0]):
                    with closing(http.client.HTTPConnection(target.hostname,target.port,timeout=3)) as c:
                        c.request("GET","/?code=fake&state="+value)
                        r=c.getresponse()
                        self.responses.append((r.status,r.read()))
            self.visitor=threading.Thread(target=visit,daemon=True)
            self.visitor.start()
            return True
        self.responses=[]
        launch.side_effect=return_code
        drive.authorize(CREDENTIALS)
        self.visitor.join(3)
        self.assertEqual([code for code,_ in self.responses],[400,200])
        self.assertNotIn(b"fake",self.responses[-1][1])
        self.assertNotEqual(exchange.call_args.args[0]["code_verifier"],self.challenge)

    def test_oauth_client_filter_and_refresh(self):
        self.assertEqual(drive.desktop_client(CONNECT),CREDENTIALS)
        for params_bad in [dict(CONNECT,client_id="test-invalid"),dict(CONNECT,scope="all"),dict(CONNECT,token="x")]:
            with self.assertRaises(ValueError):
                drive.desktop_client(params_bad)
        client=object.__new__(drive.Client)
        client.credentials=CREDENTIALS
        client.token=dict(refresh_token="test-renew",deadline=0)
        with patch("drive.token_exchange",return_value={"access_token":"next","deadline":float("inf")}) as ex:
            self.assertEqual(client._access(),"next")
            self.assertEqual(client._access(),"next")
            ex.assert_called_once()
            self.assertEqual(client.token["refresh_token"],"test-renew")
