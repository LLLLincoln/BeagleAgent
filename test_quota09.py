"""Public subscription meters, independent of vendors' internal billing."""
import json
import unittest
from unittest.mock import patch
import quota09


class Quotas(unittest.TestCase):
    def test_opted_in_desktop_reuses_only_a_recent_meter_no_projects_or_credentials(self):
        from windows07 import Bridge
        from local_workspace import paired_meter
        bridge=Bridge("http://127.0.0.1:8794/",background=False)
        self.assertFalse(bridge.shared_meter())
        info=dict(server2={"codex":dict(ready=True,quota=dict(quota09.result(
            [quota09.row(300,77)]),private="sensitive"))})
        with patch("windows07.share_codex",return_value=True):
            bridge._view(dict(rev="1",info=info,projects=["sensitive"]))
            self.assertFalse(bridge.shared_meter())
            info["shared_codex"]=True
            bridge._view(dict(rev="2",info=info,projects=["sensitive"]))
            value=bridge.shared_meter()
            self.assertNotIn("sensitive",str(value))
            with patch("http.client.HTTPConnection") as new:
                response=new.return_value.getresponse.return_value
                response.status=200
                response.read.return_value=json.dumps(value).encode()
                self.assertEqual(paired_meter()["windows"][0]["left"],77)
                self.assertEqual(new.call_args.args[:2],("127.0.0.1",8794))
                response.status=403
                self.assertFalse(paired_meter()["windows"])
            info["server2"]["codex"]["quota"]["checked"]-=3600
            bridge._view(dict(rev="3",info=info))
            self.assertFalse(bridge.shared_meter())
        with patch("windows07.share_codex",return_value=False):
            self.assertFalse(bridge.shared_meter())

    def test_read_only_codex_limits_do_not_expose_identity_or_billing(self):
        reply={"rateLimits":{"primary":{"usedPercent":24,"windowDurationMins":300,"resetsAt":1900000000},
                             "secondary":{"usedPercent":100,"windowDurationMins":10080,"resetsAt":1900200000},
                             "credits":{"balance":"123.45"}},"email":"hide-me"}
        report=quota09.codex_limits(reply)
        self.assertEqual([w["left"] for w in report["windows"]],[76,0])
        self.assertNotIn("hide-me",str(report))
        self.assertNotIn("balance",str(report))
        self.assertEqual(quota09.codex_limits({})["windows"],[])

    def test_which_agent_uses_the_quota(self):
        data={"groups":[{"buckets":[dict(id="3p-weekly",remaining_fraction=.4,window="weekly"),
                     dict(id="gemini-5h",remaining_fraction=.9,window="5h",reset_time="2027-01-01T00:00:00Z")]}]}
        r=quota09.agy_limits({"command":{"data":data}})
        self.assertEqual([x["left"] for x in r["windows"]],[90,40])
        self.assertEqual(r["windows"][0]["reset"],1798761600)
        self.assertEqual([x["group"] for x in r["windows"]],["gemini","3p"])
        c=quota09.claude_limits(b'{"type":"result","result":"Current session: 45% used\\nCurrent week (all models)\\n15% used"}')
        self.assertEqual([v["left"] for v in c["windows"]],[55,85])
        self.assertEqual(quota09.claude_limits(b'{"type":"result","result":"context: 50%"}')["windows"],[])
