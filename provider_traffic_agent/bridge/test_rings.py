"""Regression test against the repository's actual V10/V11 template fragments."""
import ast
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def fragments(path):
    tree=ast.parse(path.read_text())
    return {n.targets[0].id:ast.literal_eval(n.value)
            for n in tree.body if isinstance(n,ast.Assign)
            and isinstance(n.targets[0],ast.Name)
            and isinstance(n.value,ast.Constant)
            and isinstance(n.value.value,str)}

class RingTests(unittest.TestCase):
    def setUp(self):
        import os
        root=Path(os.environ.get("PROVIDER_TEMPLATE_ROOT",ROOT/'patches'))
        v10=fragments(root/'control_room_compact_v10.py')
        v11=fragments(root/'control_room_traffic_analytics_v11.py')
        self.original=(v10['_T10_CSS']+v10['_T10_JS']+v10['_T10_CARDS']).replace(
            v11['_TH11_CARD'],v11['_TH11_NEW_CARD'])
        class Parser:
            def parse(self,text):
                # Live preflight uses the real Jinja environment.
                self.text=text
        scope={'_th11_Request':object,'_th11_Jinja':Parser}
        exec((HERE/'provider_panel.py').read_text().split('_pp_base=TEMPLATES',1)[0],scope)
        self.apply=scope['_pp_apply']

    def test_existing_ring(self):
        result=self.apply(self.original)
        self.assertIn('const remaining=ppProviderBalances[id]??null;',result)
        self.assertIn('remaining===null?"—":t10Format(remaining)',result)
        self.assertIn('c4-ring t10-ring',result)
        self.assertIn('create("small","گیگ مانده",ringCore);',result)
        self.assertNotIn('const remaining=quotaUsable',result)
        self.assertNotIn('کمتر از ۱۰ گیگ · تخمینی',result)
        self.assertNotIn('pp-balances',result)
        self.assertEqual(result.count('setInterval(ppRefreshProvider,60000);'),1)
        self.assertIn('new Notification(',result)
        self.assertIn('X-Control-CSRF":t10CSRF',result)

    def test_drift_fails_closed(self):
        with self.assertRaises(RuntimeError):
            self.apply(self.original.replace('const quotaUsable=', 'const changed='))
        with self.assertRaises(RuntimeError):
            self.apply(self.apply(self.original))

if __name__=='__main__':
    unittest.main()
