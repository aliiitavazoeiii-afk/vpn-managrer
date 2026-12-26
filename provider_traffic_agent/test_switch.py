import unittest, tempfile, types, sys
from unittest.mock import patch, MagicMock
from pathlib import Path
import agent as a

class Switch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = patch.object(a, "ROOT", Path(tmp.name))
        p.start()
        self.addCleanup(p.stop)
        self.urls = {sid:"https://"+a.HOSTS[provider]+("/client/" if provider=="pouyanit" else "/")+"clientarea.php?action=productdetails&id="+str(i) for i,(sid,provider) in enumerate(a.IDS.items(),1)}
        a.save(a.ROOT/"config.json",dict(urls=self.urls,credentials={"mizban":{}}))
        a.save(a.ROOT/"state.json",{"maya1":{"history":[{"old":1}]},"maya-s3":{"keep":3},"maya4":{"keep":4}})
        fake=MagicMock()
        mod=types.ModuleType("playwright.sync_api")
        mod.sync_playwright=fake
        modules=patch.dict(sys.modules,{"playwright":MagicMock(),"playwright.sync_api":mod})
        modules.start()
        self.addCleanup(modules.stop)
        self.obs=dict(used_gb=2,total_gb=10,remaining_gb=8,fetched_at=int(a.time.time()),freshness="ok")

    def test_move(self):
        self.assertEqual(a.routes(self.urls),a.IDS)
        with patch.object(a,"launch_browser",return_value=MagicMock()),patch.object(a,"observe",return_value=self.obs) as obs,patch("builtins.print"):
            a.switch_maya1("7")
            self.assertEqual(obs.call_args.args[2],"mizban")
            self.assertEqual(a.read(a.ROOT/"state.json")["maya1"]["history"],[self.obs])
            self.assertEqual(a.poll(only="maya1")["servers"]["maya1"]["remaining_gb"],8)
            self.assertEqual(obs.call_args.args[2],"mizban")
            self.assertTrue(obs.call_args.args[1].endswith("id=7"))
            a.switch_maya1("7")
            state=a.read(a.ROOT/"state.json")
            self.assertEqual(len(state["maya1"]["history"]),3)
            self.assertEqual(state["maya-s3"],{"keep":3})
            self.assertEqual(state["maya4"],{"keep":4})

    def test_refuse(self):
        before={p:p.read_bytes() for p in a.ROOT.iterdir()}
        with self.assertRaises(a.AgentError):
            a.switch_maya1("2")
        for result in [a.AgentError("LOGIN_UNCONFIRMED"),dict(self.obs,freshness="provider_stale_date")]:
            with patch.object(a,"launch_browser",return_value=MagicMock()),patch.object(a,"observe",side_effect=[result]),self.assertRaises(a.AgentError):
                a.switch_maya1("7")
        self.assertEqual(before,{p:p.read_bytes() for p in a.ROOT.iterdir()})
