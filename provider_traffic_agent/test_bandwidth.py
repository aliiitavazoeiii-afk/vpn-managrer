import unittest
from agent import bandwidth_values

class TestBandwidth(unittest.TestCase):
    def test_inline(self):
        for text in ["Disk Usage 4 / 50 GB\nBandwidth 4400.26 / 4600 GB\n95.66%",
                     "BANDWIDTH:\n۴٬۴۰۰٫۲۶ GB / ۴٬۶۰۰ GB",
                     "Bandwidth\u200e 4400.26/4600GB"]:
            self.assertEqual([x["remaining_gb"] for x in bandwidth_values(text)], [199.74])

    def test_unrelated(self):
        for text in ["Bandwidth\nDisk Usage 8 / 40 GB","Bandwidth 2/4 TB","Bandwidth 99% IN 5 / 10 GB","Disk Usage 4/40 GB"]:
            self.assertFalse(list(bandwidth_values(text)))
