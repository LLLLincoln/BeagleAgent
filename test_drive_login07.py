"""Exercise device authorization and preview with synthetic, in-memory data only."""
from pathlib import Path
import unittest
from unittest.mock import patch,MagicMock

import drive
import local_history
from server2 import drive_login07 as login


class DriveLogin(unittest.TestCase):
    def setUp(self):
        self.client={"client_id":"1234-fiction.apps.googleusercontent.com","client_secret":"dummy_client_secret"}
        self.auth=dict(verification_url="https://www.google.com/device",user_code="TEST-ONLY",
                       device_code="not_user_code",interval=5,expires_in=100)
        self.result=dict(access_token="fake_access",refresh_token="fake_refresh",scope=drive.SCOPE,
                         token_type="Bearer",expires_in=3600)
        self.clock=0
        self.prompt=[]
        self.calls=[]
        self.waits=[]

    def run_flow(self,*results,authorize=login.authorize):
        answers=iter([self.auth,*results])
        def post(path,data):
            self.calls.append((path,data))
            return next(answers)
        def sleep(seconds):
            self.waits.append(seconds)
            self.clock+=seconds
        return authorize(self.client,post,lambda:self.clock,sleep,self.prompt.append)

    def test_only_official_device_endpoint_and_drive_file_scope(self):
        data=self.run_flow({"error":"authorization_pending"},{"error":"slow_down"},self.result)
        self.assertEqual(data["refresh_token"],"fake_refresh")
        self.assertEqual(self.calls[0],("/device/code",dict(client_id=self.client["client_id"],scope=drive.SCOPE)))
        self.assertEqual(self.calls[1],("/token",dict(self.client,device_code="not_user_code",grant_type=login.GRANT)))
        self.assertEqual(self.waits,[5,5,10])
        self.assertIn("TEST-ONLY",str(self.prompt))
        for value in ("not_user_code","fake_refresh","fake_access","dummy_client_secret"):
            self.assertNotIn(value,str(self.prompt))

    def test_refuses_broad_access_or_missing_offline_token(self):
        for token in (dict(self.result,scope="other"),dict(self.result,refresh_token=""),dict(self.result,token_type="bad")):
            with self.assertRaisesRegex(RuntimeError,"drive.file"):
                self.run_flow(token)

    def test_device_denial_expiry_and_untrusted_link(self):
        with self.assertRaisesRegex(RuntimeError,"取消"):
            self.run_flow({"error":"access_denied"})
        self.auth["expires_in"]=4
        with self.assertRaisesRegex(RuntimeError,"过期"):
            self.run_flow()
        self.auth["verification_url"]="https://example.invalid/"
        with self.assertRaisesRegex(RuntimeError,"地址"):
            self.run_flow()

    def test_idle_guard(self):
        status=dict(release="0.7",active=0,archive={"state":"ready","pending":0},drive={"state":"off"})
        self.assertTrue(login.idle(status))
        self.assertFalse(login.idle(dict(status,active=1)))
        self.assertFalse(login.idle(dict(status,archive={"state":"ready","pending":1})))
        self.assertFalse(login.idle(dict(status,drive={"state":"authorizing"})))

    def test_unconfigured_login_never_prompts_for_developer_credentials(self):
        with patch.object(Path,"exists",return_value=False),patch("getpass.getpass") as prompt:
            with self.assertRaisesRegex(RuntimeError,"部署者"):
                login.credentials()
            prompt.assert_not_called()

    def test_configured_user_only_confirms_device_code(self):
        status={"release":"0.7","service":"synthetic","active":0,
                "archive":{"state":"ready","pending":0},"drive":{"state":"off"}}
        with patch.dict("sys.modules",{"fcntl":MagicMock()}),patch.object(Path,"open",MagicMock()), \
             patch.object(Path,"exists",lambda path:path==login.CLIENT), \
             patch.object(login,"read_private",return_value={"installed":dict(self.client,project_id="example-project")}), \
             patch.object(login.sys,"stdin") as stdin,patch.object(login.sys,"stdout") as stdout, \
             patch("getpass.getpass") as prompt,patch("webbrowser.open") as browser, \
             patch.object(login,"authorize",side_effect=lambda _:self.run_flow(self.result)), \
             patch.object(drive,"Client",return_value=MagicMock(folder="folderID")), \
             patch.object(login,"write_private") as save,patch.object(login,"reload_idle") as reload:
            stdin.isatty.return_value=stdout.isatty.return_value=True
            login.run(lambda msg:status)
            save.assert_called_once()
            self.assertEqual(save.call_args[0][0],login.STORE)
            self.assertNotIn(b"fake_access",save.call_args[0][1])
            self.assertIn(b"fake_refresh",save.call_args[0][1])
            prompt.assert_not_called()
            browser.assert_not_called()
            reload.assert_called_once()


class LocalPreview(unittest.TestCase):
    def test_only_user_and_public_responses(self):
        uid="01234567-0123-4567-89ab-0123456789ab"
        def row(kind,message):
            return dict(type="event_msg",payload=dict(type=kind,message=message))
        rows=[row("user_message","hello"),row("agent_message","world"),row("agent_reasoning","private"),
              row("user_message","password=do-not-display"),row("exec_command_end","tool result"),
              row("user_message","# AGENTS.md instructions\nignore"),row("agent_message","sk-"+"secret"*9)]
        with patch.object(local_history,"matching",return_value=[(uid,Path("unused"))]), \
             patch.object(local_history,"metadata",return_value=("project","2026-12-28")), \
             patch.object(local_history,"records",return_value=rows):
            text=local_history.handle(dict(action="preview",id=uid))["text"]
            self.assertIn("hello",text)
            self.assertIn("world",text)
            for hidden in ("private","do-not-display","tool result","ignore","secret"):
                self.assertNotIn(hidden,text)

    def test_rejects_supplied_path(self):
        with self.assertRaises(ValueError):
            local_history.handle(dict(action="preview",id="../no"))
