"""Offline regression tests for the customer survey bundle.

Run: python3 -m unittest discover -s survey -p 'test_*.py' -v
No Docker, production DB or network is used.
"""
import ast
import base64
import gzip
import html
import pathlib
import subprocess
import unittest
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent


class _Choices(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current = None
        self.values = {}
        self.level = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'div' and 'data-field' in values:
            self.current = values['data-field']
            self.values.setdefault(self.current, set())
            self.level = 1
        elif self.current is not None and tag == 'div':
            self.level += 1
        if tag == 'button' and self.current is not None and 'data-value' in values:
            self.values[self.current].add(values['data-value'])

    def handle_endtag(self, tag):
        if tag == 'div' and self.current is not None:
            self.level -= 1
            if self.level == 0:
                self.current = None


class SurveyContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.portal = (ROOT / 'portal_survey.py').read_text(encoding='utf8')
        cls.ui = (ROOT / 'survey.html').read_text(encoding='utf8')
        cls.tree = ast.parse(cls.portal)
        cls.env = {}
        targets = {'_SURV_SINGLE', '_SURV_MULTI', '_SURV_TEXT'}
        source_nodes = [n for n in cls.tree.body if isinstance(n, ast.Assign) and
                        any(isinstance(t, ast.Name) and t.id in targets for t in n.targets)]
        func = next(n for n in cls.tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == '_surv_validate')
        mod = ast.Module(body=source_nodes + [func], type_ignores=[])
        exec(compile(ast.fix_missing_locations(mod), '<survey-validation>', 'exec'), cls.env)

    def test_python_and_shell_syntax(self):
        ast.parse((ROOT/'admin_survey.py').read_text(encoding='utf8'))
        for name in ('install.sh','rollback.sh'):
            subprocess.run(['bash','-n',str(ROOT/name)],check=True)

    def test_embedded_ui_equal_to_editable_file(self):
        blob=next(ast.literal_eval(n.value) for n in self.tree.body
                  if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name)
                      and t.id=='_SURV_HTML_GZIP64' for t in n.targets))
        decoded=gzip.decompress(base64.b64decode(blob)).decode('utf8')
        self.assertEqual(decoded,self.ui)

    def test_exact_visual_contract(self):
        self.assertIn('data:image/jpeg;base64,',self.ui)
        self.assertIn('Noto Sans Arabic',self.ui)
        self.assertIn('بزن بریم',self.ui)
        self.assertIn('در کل نظرت رو برامون بنویس',self.ui)
        self.assertIn('از همراهی و اعتمادتون سپاسگذاریم',self.ui)
        self.assertIn('#e9ba3e',self.ui.lower())
        self.assertIn('__SURVEY_CSRF__',self.ui)
        self.assertIn("fetch('/survey/submit'",self.ui)
        for i in range(1,8):
            self.assertIn(f'id="q{i}"',self.ui)

    def test_choices_match_backend_validation(self):
        parser=_Choices()
        parser.feed(self.ui)
        expected={**self.env['_SURV_SINGLE'],**self.env['_SURV_MULTI']}
        self.assertEqual(parser.values,expected)

    def test_opinion_required_and_one_time_submission(self):
        example={
            'speed':'عالی','support':'عالی','uses':['اینستاگرام'],
            'operator':['ایرانسل'],'hours':['شب (۲۰ تا ۲۴)'],
            'priority':'پایداری اتصال و قطع نشدن','opinion':'پشتیبانی عالی',
        }
        validate=self.env['_surv_validate']
        self.assertIsNotNone(validate(example))
        self.assertIsNone(validate({**example,'opinion':'    '}))
        self.assertIsNone(validate({**example,'uses':[]}))
        self.assertIsNone(validate({**example,'uses':['اینستاگرام','اینستاگرام']}))
        self.assertIsNone(validate({**example,'support':'نامعتبر'}))
        self.assertIn('ON CONFLICT(phone) DO NOTHING',self.portal)
        self.assertIn("'/jafari/'",self.portal)
        self.assertIn('customer_survey_eligible',self.portal)

    def test_install_safety(self):
        script=(ROOT/'install.sh').read_text(encoding='utf8')
        self.assertIn('pg_dump -Fc',script)
        self.assertIn('FROZEN_ELIGIBLE_USERS',script)
        self.assertIn('MODIFIED=1  # Enable rollback before the first live file mutation.',script)
        self.assertIn('SURVEY_INSTALL=SUCCESS',script)


if __name__=='__main__':
    unittest.main()
