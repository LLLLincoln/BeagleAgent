"""No network, no credentials and no actual messages."""
import csv
import io
import json
import unittest
from unittest.mock import MagicMock,patch
from zipfile import ZipFile
from xml.etree import ElementTree

import collab
import mobile_review as mobile
import team
from test_server2 import status


CONFIG=dict(action="enable",confirmed=True,mail=dict(host="smtp.example.org",port=587,
            sender="a@example.org",recipient="b@example.net",secret="fiction-mail-password"))


def csv_response(rows,action="",note=""):
    content=io.StringIO()
    rows=[list(r) for r in rows]
    rows[2][1]=note
    rows[3][1]=action
    csv.writer(content).writerows(rows)
    return content.getvalue().encode()


class MobileReview(unittest.TestCase):
    def setUp(self):
        self.room=team.Room(probe=status)
        self.addCleanup(self.room.close)
        self.room.drive.state="ready"
        self.room.drive.client=MagicMock()
        self.mobile=mobile.Notices(self.room,background=False)
        self.addCleanup(self.mobile.close)
        self.p=collab.open_chat(dict(mode="research",members=["pi","dev","critic","check"],
             lead="pi",builder="dev",verifier="check",topic="Fictional hidden topic"),self.room.contacts,status())
        self.p.update(storage="drive",stage="review",proposal="=data · A & B",brief="Scope only",
             votes={k:dict(stance="支持",text="evidence") for k in ("dev","critic","check")})
        self.review=MagicMock()
        self.review.create.return_value="private_sheet_id"
        self.review.read.return_value=b""
        self.sender=MagicMock()
        self.mobile.transport=lambda *args:self.review
        self.mobile.sender=self.sender

    def add(self):
        self.room.projects[self.p["id"]]=self.p

    def test_disabled_legacy_and_normal_chats_are_silent(self):
        self.add()
        self.mobile.tick()
        self.mobile.configure(CONFIG)
        self.mobile.tick()
        for field,value in (("kind","direct"),("kind","group"),("storage","server2"),("stage","writing")):
            self.room.projects[team.unique()]=dict(self.p,**{field:value})
        self.mobile.tick()
        self.sender.assert_not_called()
        self.review.create.assert_not_called()
        self.assertNotIn("fiction-mail-password",json.dumps(self.mobile.view()))

    def test_no_side_effect_from_opening_old_or_modified_sheet(self):
        self.mobile.configure(CONFIG)
        self.add()
        self.mobile.tick()
        self.mobile.tick()
        self.assertEqual(self.sender.call_count,1)
        page=self.review.create.call_args.args[0]
        self.assertNotIn(self.p["topic"],str(self.sender.call_args.args[1:]))
        self.review.read.return_value=csv_response(page.rows,"采纳"+page.code)
        self.p["seq"]+=1
        self.mobile.tick()
        self.assertEqual(self.p["stage"],"review")
        current=self.review.create.call_args.args[0]
        self.review.read.return_value=csv_response(current.rows,"采纳"+current.code).replace(b"Scope only",b"other")
        self.mobile.tick()
        self.assertEqual(self.p["stage"],"review")
        self.review.read.return_value=csv_response(current.rows,"采纳"+current.code)
        self.mobile.tick()
        self.mobile.tick()
        self.assertEqual(self.p["stage"],"done")
        self.assertEqual(len(self.p["messages"]),1)
        self.assertFalse(self.p["queue"])

    def test_blocked_proposal_cannot_be_approved_or_inject_a_formula(self):
        self.p["stage"]="revise"
        page=mobile.Review(self.p)
        with ZipFile(io.BytesIO(page.xlsx())) as xlsx:
            sheet=ElementTree.fromstring(xlsx.read("xl/worksheets/sheet1.xml"))
            self.assertFalse(sheet.findall(".//{*}f"))
        self.assertIsNone(page.answer(csv_response(page.rows,"采纳"+page.code)))
        self.assertIsNone(page.answer(csv_response(page.rows,"退回"+page.code)))
        msg=page.answer(csv_response(page.rows,"退回"+page.code,"请核对对照"))
        self.assertEqual(msg["action"],"revise")
        self.assertEqual(msg["text"],"请核对对照")

    def test_private_sheet_cells_roundtrip_without_formula_or_automatic_approval(self):
        self.p["proposal"]='=example("A & B")\n中文、逗号, <sample>'
        page=mobile.Review(self.p)
        with ZipFile(io.BytesIO(page.xlsx())) as archive:
            xml=ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            rows=[]
            for i,row in enumerate(xml.findall(".//{*}row"),1):
                cells=row.findall("{*}c")
                self.assertEqual([cell.get("r") for cell in cells],["A"+str(i),"B"+str(i)])
                self.assertTrue(all(cell.get("t")=="inlineStr" for cell in cells))
                rows.append([cell.findtext("{*}is/{*}t") for cell in cells])
        self.assertEqual(rows,page.rows)
        self.assertIn("采纳"+page.code,rows[1][1])
        self.assertEqual([r[1] for r in rows[2:4]],["",""])
        self.assertIsNone(page.answer(csv_response(rows)))
        self.assertEqual(page.answer(csv_response(rows,"采纳"+page.code)),dict(page.version,action="approve"))

    def test_smtp_and_wechat_only_get_the_notice(self):
        with patch("smtplib.SMTP") as smtp,patch("http.client.HTTPSConnection") as https:
            self.mobile.sender=mobile.send
            https.return_value.getresponse.return_value.status=200
            https.return_value.getresponse.return_value.read.return_value=b'{"code":0}'
            self.mobile.configure(dict(CONFIG,wechat="SCT12345fictionalvalue"))
            self.add()
            self.mobile.tick()
            mail=smtp.return_value.__enter__.return_value
            mail.starttls.assert_called_once()
            message=mail.send_message.call_args.args[0]
            self.assertEqual(message["To"],"b@example.net")
            self.assertIn("docs.google.com",message.get_content())
            self.assertNotIn(self.p["topic"],message.get_content())
            self.assertIn("channel=9",str(https.return_value.request.call_args))
            self.assertNotIn(self.p["topic"],str(https.return_value.request.call_args))

    def test_disable_stops_even_an_existing_sheet_and_failed_channel_is_bounded(self):
        self.mobile.configure(dict(CONFIG,wechat="SCT12345fictionalvalue"))
        self.sender.side_effect=lambda channel,*a: None if isinstance(channel,dict) else self.unavailable()
        self.add()
        for _ in range(6):
            self.mobile.tick()
        self.assertEqual(self.sender.call_count,4)
        page=self.review.create.call_args.args[0]
        self.review.read.return_value=csv_response(page.rows,"采纳"+page.code)
        self.mobile.configure(dict(action="disable"))
        self.mobile.tick()
        self.assertEqual(self.p["stage"],"review")
        self.assertFalse(self.mobile.view()["links"])

    @staticmethod
    def unavailable():
        raise OSError

    def test_shared_or_nonowner_sheet_does_not_authorize(self):
        import drive
        page=mobile.Review(self.p)
        page.sheet="private_sheet_id"
        root=MagicMock()
        store=mobile.Sheets(root)
        item=dict(id=page.sheet,shared=False,ownedByMe=True,trashed=False,mimeType=mobile.SHEET,
                  appProperties=dict(drive.MARK,review=page.key),version="1",lastModifyingUser={"me":True})
        for edit in (dict(shared=True),dict(ownedByMe=False),dict(lastModifyingUser={"me":False})):
            root.root._meta.return_value=dict(item,**edit)
            with self.assertRaises((ValueError,drive.DriveError)):
                store.read(page)
        root.root._request.assert_not_called()

    def test_only_draft_can_be_locked_and_expired_forms_are_ignored(self):
        self.p.update(stage="draft",proposal="",votes={})
        page=mobile.Review(self.p)
        answer=csv_response(page.rows,"锁定"+page.code)
        self.assertEqual(page.answer(answer)["action"],"lock")
        self.assertIsNone(page.answer(csv_response(page.rows,"采纳"+page.code)))
        page.expires=0
        self.assertIsNone(page.answer(answer))

    def test_failure_does_not_leak_settings_or_allow_invalid_transport(self):
        with self.assertRaises(ValueError):
            self.mobile.configure(dict(CONFIG,confirmed=False))
        with self.assertRaises(ValueError):
            self.mobile.configure(dict(CONFIG,mail=dict(CONFIG["mail"],port=25)))
        self.assertFalse(self.mobile.view()["enabled"])
