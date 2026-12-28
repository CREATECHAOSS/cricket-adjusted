"""Echoes: the page's look-alikes are the tested ones, its reader of scores reads them, and nothing on it says more than the test allows."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import echoes_test as e  # noqa: E402

read = lambda f: json.loads((ROOT / f'data/echoes/{f}.json').read_text(encoding='utf-8'))
HEAD = """const C=require('./assets/echoes-core.js'),fs=require('fs'),r=(f)=>JSON.parse(fs.readFileSync('data/echoes/'+f+'.json')),W=r('weights');
const F={T20:C.open(r('T20')),ODI:C.open(r('ODI'))};const out=(x)=>console.log(JSON.stringify(x));"""


def node(js):
    r = subprocess.run(['node', '-e', HEAD + js], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def unpack(s):
    r, w, i = [0], [0], 0
    while i < len(s):
        if s[i] == '!':
            a, b, i = ord(s[i + 1]) - 35, ord(s[i + 2]) - 35, i + 3
        else:
            b, a = divmod(ord(s[i]) - 35, 30)
            i += 1
        r.append(r[-1] + a); w.append(w[-1] + b)
    return r, w


class Echoes(unittest.TestCase):
    def test_the_page_finds_what_the_test_found(self):
        """The same 50 matches, picked by echoes_test.py's own sums from the page's file, for matches as they stood on 1 January."""
        for fmt, spots in {'T20': [(0, 6, 62, 0, 0, 'IPL', 2024), (1, 12, 87, 4, 180, 'T20I', 2026), (1, 18, 150, 7, 171, 'BBL', 2022)], 'ODI': [(0, 35, 180, 3, 0, 'ODI', 2025), (1, 10, 24, 4, 240, 'ODI', 2023)]}.items():
            d, wt = read(fmt), read('weights')[fmt]
            pace = {k: {(c, p['from'] + i): v for c, p in d['pace'].items() for i, v in enumerate(p[k])} for k in ('own', 'now')}
            games = [(d['comps'][m[0]], m[1], int(m[2][:4]), [unpack(x[1:]) for x in b.split('~')]) for m, b in zip(d['matches'], d['balls'])]
            for inn, over, runs, down, target, comp, year in spots:
                rows = []
                for c, mid, y, x in games:
                    (r, w), first = x[inn], x[0][0][-1]
                    if y < year and over < len(r) and w[over] < 10 and not (inn and r[over] > first):
                        rows.append((c, mid, y, inn, over, r[over], w[over], 0, 0, r[over] - inn * first, 0))
                cols = ['comp', 'mid', 'year', 'inn', 'over', 'r', 'w', 'rh', 'wh', 'lead', 'left']
                p = pd.DataFrame(rows, columns=cols)
                q = pd.DataFrame([(comp, '', year, inn, over, runs, down, 0, 0, runs - target + 1 if inn else runs, 0)], columns=cols)
                a, b = e.shape(q, pace['now'], fmt, wt), e.shape(p, pace['own'], fmt, wt)
                far = np.sqrt(((b.astype(float) - a) ** 2).sum(1))
                got = node(f"out(C.nearest(F.{fmt},{json.dumps(dict(fmt=fmt, comp=comp, inn=inn, over=over, runs=runs, down=down, target=target))},W.{fmt}.w,{{year:{year}}}).map(b=>[b.g.comp+b.g.id,Math.sqrt(b.d)]))")
                self.assertEqual(len(got), 50)
                np.testing.assert_allclose([g[1] for g in got], np.sort(far)[:50], atol=2e-3)
                mine = set((p.comp + p.mid)[far <= np.sort(far)[49] + 2e-3])
                self.assertTrue({g[0] for g in got} <= mine)

    def test_scores_are_read(self):
        for text, want in {
            'India 87/4 after 15, chasing 180': dict(fmt='T20', side='India', runs=87, down=4, over=15, target=180, inn=1),
            '87-4 (15 ov) target 180': dict(runs=87, down=4, over=15, target=180), 'Aus 200 for 3 in 32 overs, odi': dict(fmt='ODI', side='Australia', runs=200, over=32, inn=0),
            'IPL, 62/0 after 6': dict(comp='IPL', down=0, over=6, inn=0), 'Pakistan 110/5, need 60 from 30 balls': dict(over=15, target=170, inn=1),
            'need 45 off 24, 130/5': dict(over=16, target=175), 'England 45/3 in 10 chasing 290': dict(fmt='ODI', over=10, target=290), 'west indies 140 all out': dict(down=10, over=20, inn=0),
            'India 24/4 after 10, chasing 240 in an ODI': dict(fmt='ODI', runs=24, down=4, over=10, target=240), 'England 180/3 after 35 overs, ODI': dict(fmt='ODI', over=35),
            'India 187/6 after 20': dict(over=20, inn=0), 'NZ 30/0 after 3.4 overs': dict(over=4, rounded=True), '62/3 at 10 and 87/4 after 15 chasing 180': dict(runs=87, over=15)}.items():
            got = node(f'out(C.parse({json.dumps(text)}))')
            self.assertEqual({k: got.get(k) for k in want}, want, text)
        for text in ('hello', '87/4', '87/4 after 15 chasing 80', '300/12 after 40', 'Test, 200/3 after 50', '187/6 after 20 chasing 190', '200/4 after 25 overs in a T20'):
            self.assertIn('error', node(f'out(C.parse({json.dumps(text)}))'), text)

    def test_every_match_adds_up(self):
        for fmt, top in (('T20', 20), ('ODI', 50)):
            d = read(fmt)
            self.assertEqual(len(d['matches']), len(d['balls']))
            bad = 0
            for m, b in zip(d['matches'], d['balls']):
                (a, x), (c, y) = (unpack(s[1:]) for s in b.split('~'))
                first, second = (int(s[0]) for s in b.split('~'))
                self.assertTrue({first, second} == {0, 1} and m[5] in (0, 1) and len(a) <= top + 1 and len(c) <= top + 1 and max(x[-1], y[-1]) <= 10, m)
                bad += (c[-1] > a[-1]) != (m[5] == second)
            self.assertLessEqual(bad, len(d['matches']) // 500, fmt)          # a side docked runs, or a tie settled some other way

    def test_nothing_claimed_that_failed(self):
        t = read('result')
        self.assertFalse(any(x['forecast'] for x in t.values()))
        text = re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', (ROOT / 'echoes/index.html').read_text(encoding='utf-8')))
        for need in ('This isn’t a forecast', 'Not well enough to forecast with', *(f"{t[f][k]:.3f}" for f in t for k in ('near', 'plain'))):
            self.assertIn(need, text)
        code = (ROOT / 'assets/echoes.js').read_text(encoding='utf-8').split('*/', 1)[1]
        self.assertNotRegex(code, r'(?i)chance|probab|forecast|odds')


if __name__ == '__main__':
    unittest.main()
