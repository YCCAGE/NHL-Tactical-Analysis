import base64, copy, datetime as dt, json, unittest
from rc4_pregame_checkpoint import label, publish, timestamp

NOW = timestamp("2026-12-20T23:05:00Z")
DAY = "2026-12-21"
CARD = {"kind":"game","date_kst":DAY,"observed_utc":"2026-12-20T23:04:50Z",
        "game_id":2026020570,"scheduled_start_utc":"2026-12-21T00:00:00Z",
        "away":"NYR","home":"PHI","order":["PHI","DRAW","NYR"],"pick":"PHI",
        "official_state":"FUT","market":"REG_3WAY_60",
        "sources":["https://www.nhl.com/"],"gaps":[]}
for k in ("away_win_path","home_win_path","draw_path","strongest_counter","why_first_over_second"):
    CARD[k]="Synthetic fixture for unit tests only."

class Cases(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(label(DAY,CARD,NOW),"2026020570.json")
    def test_invalid(self):
        for change in ({"order":["PHI","PHI","DRAW"]},{"pick":"NYR"},{"official_state":"LIVE"},
                       {"observed_utc":"2026-12-20T22:30:00Z"},{"date_kst":"2026-12-22"},
                       {"strongest_counter":""},{"scheduled_start_utc":"2026-12-20T23:04:55Z"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                label(DAY,{**CARD,**change},NOW)
    def test_immutable_write_and_pinned_readback(self):
        expected={}
        def api(route,method="GET",data=None):
            if method=="PUT":
                self.assertNotIn("sha",data)
                self.assertEqual(data["branch"],"rc4-data-test")
                if ".receipt.json" in route:
                    expected["proof"]=data["content"]
                    return {"commit":{"sha":"proof-commit"}}
                expected["content"]=data["content"]
                return {"commit":{"sha":"test-commit","committer":{"date":"2026-12-20T23:05:01Z"}},
                        "content":{"sha":"test-blob"}}
            if ".receipt.json" in route:
                self.assertTrue(route.endswith("?ref=proof-commit"))
                self.assertEqual(json.loads(base64.b64decode(expected["proof"]))["commit"],"test-commit")
                return {"content":expected["proof"]}
            self.assertTrue(route.endswith("?ref=test-commit"))
            self.assertEqual(json.loads(base64.b64decode(expected["content"])),CARD)
            return {"sha":"test-blob",**expected}
        self.assertTrue(publish(DAY,CARD,api,lambda:NOW)["readback"])
    def test_reject_mismatch(self):
        def api(route,method="GET",data=None):
            if method=="PUT":
                return {"commit":{"sha":"test-commit"},"content":{"sha":"test-blob"}}
            return {"sha":"other","content":""}
        with self.assertRaisesRegex(ValueError,"readback mismatch"):
            publish(DAY,CARD,api,lambda:NOW)
    def test_reject_late_server_commit(self):
        expected={}
        def api(route,method="GET",data=None):
            if method=="PUT":
                expected["content"]=data["content"]
                return {"commit":{"sha":"test-commit","committer":{"date":"2026-12-21T00:00:00Z"}},
                        "content":{"sha":"test-blob"}}
            return {"sha":"test-blob",**expected}
        with self.assertRaisesRegex(ValueError,"too late"):
            publish(DAY,CARD,api,lambda:NOW)
    def test_no_false_complete(self):
        with self.assertRaisesRegex(ValueError,"complete requires"):
            label(DAY,{"kind":"finish","date_kst":DAY,"observed_utc":"2026-12-20T23:04:50Z",
                 "eligible_ids":[2026020570],"saved_ids":[],"status":"COMPLETE"},NOW)
    def test_complete_reopens_claimed_card(self):
        finish={"kind":"finish","date_kst":DAY,"observed_utc":"2026-12-20T23:04:50Z",
                "eligible_ids":[2026020570],"saved_ids":[2026020570],"status":"COMPLETE"}
        def api(route):
            self.assertTrue(route.endswith("2026020570.json?ref=rc4-data-test"))
            return {"content":base64.b64encode(b'{}').decode()}
        with self.assertRaises(KeyError):
            publish(DAY,finish,api,lambda:NOW)

if __name__=="__main__":
    unittest.main()
