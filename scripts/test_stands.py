"""The Pairs: both programs on a made-up match (not out, off hurt and back, timed out, two men of one name), the lists, and the words."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import stands as S  # noqa: E402
import stands_check as C  # noqa: E402

P = json.loads((ROOT / 'data/stands/page.json').read_text(encoding='utf-8'))
MEN = json.loads((ROOT / 'data/stands/men.json').read_text(encoding='utf-8'))


def match():
    ball = lambda a, b, runs, *out: dict(batter=a, bowler='z', non_striker=b, runs=dict(batter=runs, extras=0, total=runs), **({'wickets': [dict(player_out=p, kind=k) for p, k in out]} if out else {}))
    balls = [ball('Khan', 'b', 4), ball('Khan', 'b', 1, ('Khan', 'retired hurt')),      # 5, and he goes off
             ball('b', 'Khan (2)', 6), ball('b', 'Khan (2)', 0, ('b', 'bowled')),       # 6: the other Khan, another man
             ball('d', 'Khan (2)', 2, ('Khan (2)', 'run out'), ('e', 'timed out')),     # 2, then e never gets there
             ball('d', 'Khan', 3), ball('Khan', 'd', 1)]                                # Khan is back: 4, not out
    return dict(info=dict(gender='male', teams=['X', 'Y'], match_type='Test', dates=['2020-01-01'], city='Town', registry=dict(people=dict(zip(['Khan', 'Khan (2)', 'b', 'd', 'e', 'z'], '123456')))),
                innings=[dict(team='X', penalty_runs=dict(pre=5), overs=[dict(over=0, deliveries=balls)])])


class Counting(unittest.TestCase):
    want = [(1, 5, 5, 0, '1', '3'), (1, 10, 6, 1, '2', '3'), (2, 16, 2, 1, '2', '4'), (3, 18, 0, 1, '4', '5'), (4, 18, 4, 0, '1', '4')]      # wicket, from, runs, out, the two

    def test_first(self):
        d = match()
        got = S.innings(d['innings'][0], d['info']['registry']['people'])
        self.assertEqual([(w + 1, start, runs, out, a, b) for w, start, runs, out, a, b in got], self.want)

    def test_second(self):
        with tempfile.TemporaryDirectory() as t:
            with zipfile.ZipFile(Path(t) / 'tests_json.zip', 'w') as z:
                z.writestr('1.json', json.dumps(match()))
            (_, day, _, city, rows), = C.by_ball('TEST', Path(t))
        self.assertEqual((day, city), ('2020-01-01', 'Town'))
        self.assertEqual([(w, start, runs, out, *two) for _, _, two, w, start, runs, out in rows], self.want)


class Page(unittest.TestCase):
    def test_same_name_men_have_their_own_address(self):
        self.assertEqual(len({m[1] for m in MEN}), len(MEN))
        self.assertGreater(len(MEN) - len({m[0] for m in MEN}), 10)
        self.assertGreater(len({(m[2], m[3]) for m in MEN if m[0] == 'Imran Khan'}), 1)

    def test_known_records(self):
        """Figures anybody can look up."""
        at = {m[1]: i for i, m in enumerate(MEN)}
        two = lambda a, b: sorted((at[a], at[b]))
        T, O = (P['formats'][f]['best'] for f in (0, 1))
        self.assertIn([*two('jack-hobbs', 'herbert-sutcliffe'), 38, 37, 3249, 566], T['1']['avg'])
        self.assertEqual(T['3']['high'][0][:4], [*two('mahela-jayawardene', 'kumar-sangakkara'), 624, 1])
        self.assertEqual(T['0']['runs'][0][4], 6920)
        self.assertEqual(O['0']['high'][0][:4], [*two('chris-gayle', 'marlon-samuels'), 372, 1])

    def test_rescues(self):
        for F in P['formats']:
            for r in F['rescues']['runs'] + F['rescues']['times']:
                self.assertGreaterEqual(r[4], 5)
                self.assertLess(r[5], (r[10] + .5) / 2)

    def test_words(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_stands.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-800:])
        page = re.sub('<[^>]+>', '', (ROOT / 'pairs/index.html').read_text(encoding='utf-8'))
        for w in ('brought out the best', 'made each other', 'chemistry between'):
            self.assertNotIn(w, page)
        for w in ('It only counts', 'March 1877', 'January 1971', 'February 2005', 'are missing', 'Afghanistan', 'no sign that some pairs just click'):
            self.assertIn(w, page)
        old = json.loads((ROOT / 'data/stands/old.json').read_text(encoding='utf-8'))
        self.assertTrue(all(old[f]['falls'] == old[f]['falls that fit'] for f in ('TEST', 'ODI')))


if __name__ == '__main__':
    unittest.main()
