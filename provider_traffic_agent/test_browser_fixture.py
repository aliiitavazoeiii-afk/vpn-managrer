"""Locally rendered mock portal only, no network or real accounts."""
import os
import unittest
from playwright.sync_api import sync_playwright
import agent

@unittest.skipUnless(os.getenv("FIXTURE_CHROMIUM"), "set FIXTURE_CHROMIUM to local Chromium")
class BrowserFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        cls.browser=cls.pw.chromium.launch(executable_path=os.environ["FIXTURE_CHROMIUM"], headless=True)
    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
    def test_english(self):
        p=self.browser.new_page()
        try:
            p.set_content('<div><div><h3>Disk Usage</h3><p>5 / 40 GB</p></div><div><h3>Bandwidth</h3><p>490 / 500 GB</p></div></div>')
            self.assertEqual(agent.extract(p)[0]["remaining_gb"],10)
        finally:p.close()
    def test_persian(self):
        p=self.browser.new_page()
        try:
            p.set_content('<div><p>آخرین بروزرسانی: ۱۴۰۵/۱۰/۰۳</p><div><span>فضای دیسک</span><span>7 / 40 GB</span></div><div><span>۹۸٪ ۴۹۵ / ۵۰۰ GB</span><span>ترافیک</span></div></div>')
            data,date=agent.extract(p)
            self.assertEqual(data["remaining_gb"],5)
            self.assertEqual(date,"1405/10/03")
        finally:p.close()
if __name__=="__main__":unittest.main()
