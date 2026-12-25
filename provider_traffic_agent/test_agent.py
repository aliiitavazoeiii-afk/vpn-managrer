import unittest
import agent
from datetime import datetime

class AgentTests(unittest.TestCase):
    def test_example_bandwidth(self):
        self.assertEqual(agent.ratio("Bandwidth\n4180.25 / 4400 GB\n95 %")["remaining_gb"], 219.75)
    def test_persian_traffic(self):
        self.assertEqual(agent.ratio("ترافیک\n۹۲٪ ۳۸۰۰ / ۴۲۰۰ GB")["remaining_gb"],400)
    def test_fails_ambiguity(self):
        self.assertIsNone(agent.ratio("Disk Usage 8 / 40 GB Bandwidth 4180.25 / 4400 GB"))
        self.assertIsNone(agent.ratio("ترافیک 92%"))
        self.assertIsNone(agent.ratio("12 / 0 GB"))
        self.assertIsNone(agent.ratio("1,23 / 200 GB"))
    def test_url_guard(self):
        url="https://pouyanit.com/client/clientarea.php?action=productdetails&id=123"
        self.assertTrue(agent.valid_url(url,"pouyanit"))
        self.assertFalse(agent.valid_url(url.replace("pouyanit.com","pouyanit.com.evil.invalid"),"pouyanit"))
        self.assertFalse(agent.same_service(url.replace("123","124"),url,"pouyanit"))
    def test_date(self):
        self.assertEqual(agent.source_date("آخرین بروزرسانی: ۱۴۰۵/۱۰/۰۴"),"1405/10/04")
        self.assertEqual(agent.source_date("آخرین به‌روزرسانی: ۱۴۰۵/۱۰/۰۴"),"1405/10/04")
        today=int(datetime(2026,12,25,12).timestamp())
        self.assertEqual(agent.freshness("2026/12/24",today),"provider_stale_date")
    def test_schedule(self):
        self.assertEqual([agent.delay(n) for n in [10,30,100,101]],[300,900,900,1800])
    def test_stale_snapshot(self):
        row=agent.update_row({}, {"used_gb":90,"total_gb":100,"remaining_gb":10,"freshness":"provider_timestamp_not_exposed"},None,100)
        self.assertEqual(agent.safe_snapshot({"maya1":row},200)["servers"]["maya1"]["remaining_gb"],10)
        self.assertIsNone(agent.safe_snapshot({"maya1":row},10000)["servers"]["maya1"]["remaining_gb"])
        failed=agent.update_row(row,None,"LOGIN_UNCONFIRMED",200)
        self.assertIsNone(agent.safe_snapshot({"maya1":failed},200)["servers"]["maya1"]["remaining_gb"])
    def test_provider_stale(self):
        row=agent.update_row({},{"used_gb":90,"total_gb":100,"remaining_gb":10,"freshness":"provider_stale_date"},None,100)
        self.assertIsNone(agent.safe_snapshot({"maya1":row},100)["servers"]["maya1"]["remaining_gb"])

if __name__=="__main__":
    unittest.main()
