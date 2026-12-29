import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/'skills/rtlguard/scripts/check.py'
sys.path.insert(0, str(SCRIPT.parent))
import check


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)

    def file(self, name, value):
        f = self.tmp/name
        f.write_text(value, encoding='utf-8')
        return f

    def cli(self, code, *args):
        r = subprocess.run([sys.executable, '-I', str(SCRIPT), *args], capture_output=True,
                           encoding='utf-8', cwd=self.tmp)
        self.assertEqual(r.returncode, code, r.stderr + r.stdout)
        return r.stdout

    def demo(self, name, code):
        e = ROOT/'examples'
        v = e/name
        return json.loads(self.cli(code, e/'en.json', v/'ar.json','--html', v/'cart.html',
                                   '--css', v/'cart.css','--strict','--json'))

    def pair(self, en, ar):
        return [i['code'] for i in check.audit({'k':en},{'k':ar})['findings']]

    def test_before(self):
        r = self.demo('before', 1)
        self.assertEqual((r['errors'],r['reviews']), (3,3))

    def test_after(self):
        self.assertFalse(self.demo('after', 0)['findings'])

    def test_order(self):
        self.assertEqual(self.pair('Hi {{x}} {a}','{a} أهلا {{ x }}'), [])

    def test_count(self):
        self.assertEqual(self.pair('{x} {x}', '{x}'), ['placeholder'])

    def test_format(self):
        self.assertEqual(self.pair('${x}', '{x}'), ['placeholder'])

    def test_printf(self):
        self.assertEqual(self.pair('%s %d','%d %s'), ['argument-order'])
        self.assertEqual(self.pair('%1$s %2$d','%2$d %1$s'), [])

    def test_icu(self):
        self.assertEqual(self.pair('{n, plural, other {many}}','عدة'), ['complex-message'])

    def test_empty(self):
        self.assertEqual(self.pair('Pay','  '), ['empty'])

    def test_controls(self):
        self.assertEqual(self.pair('Hi','\u202eأهلا'), ['direction-control'])

    def test_mixed(self):
        r = check.audit({'x':'x'},{'y':'y'})
        self.assertEqual([i['code'] for i in r['findings']], ['missing','extra'])

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            check.catalog(self.file('x.json','{"x":"1","x":"2"}'))

    def test_nested(self):
        self.assertEqual(check.catalog(self.file('x.json','{"a/b":{"k":"v"}}')),{'/a~1b/k':'v'})

    def test_invalid(self):
        p = self.file('x.json','{"a":[]}')
        self.cli(2,p,p)

    def test_css(self):
        p = self.file('x.css','/* margin-left: 0 */\na { content:";left: 2px";\n right: 1px; text-align: start }')
        r = check.audit({}, {}, styles=[p])
        self.assertEqual([i['where'] for i in r['findings']],['x.css:3'])

    def test_arabic_tag(self):
        p = self.file('x.html','<html lang="ar-JO" dir="RTL">')
        self.assertFalse(check.audit({}, {}, [p])['findings'])

    def test_report(self):
        p = self.file('x.json','{"a":"<script>alert(1)</script>"}')
        out = self.tmp/'report.html'
        self.cli(0,p,p,'--report',out)
        self.assertNotIn('<script>',out.read_text())
        self.cli(2,p,p,'--report',out)
        self.cli(1,p,p,'--strict')

    def test_manifest(self):
        meta = json.loads((ROOT/'.cursor-plugin/plugin.json').read_text())
        self.assertEqual(meta['license'],'MIT')
        self.assertTrue((ROOT/meta['logo']).is_file())
        paths = list((ROOT/'commands').glob('*.md'))+list((ROOT/'skills').glob('*/SKILL.md'))
        self.assertEqual(len(paths), 4)
        for p in paths:
            self.assertTrue(p.read_text().startswith('---\nname: '))
            self.assertIn('\ndescription: ',p.read_text().split('---')[1])


if __name__=='__main__':
    unittest.main()
