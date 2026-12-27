"""Do Myth Lab's words match its numbers? Everything here is read from data/myths/results.json, as the page does. Needs neither the ball-by-ball
files nor numpy: python -m unittest discover -s scripts -p test_myths_words.py"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from myth_claims import CHANGES, CLAIMS, UNTESTABLE
from myth_verdicts import POWER, chance, costly, cutoff, judge, num, picture, root, sentence
from myth_words import GAPS, NO_DRAWING, PAIR, READING, VALUE, WORDS

OPEN = "can't tell"
ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / 'data' / 'myths' / 'results.json').read_text(encoding='utf-8'), parse_constant=lambda x: 1 / 0)
TRIALS = [(c, t) for c in R['claims'] for t in c['trials']]


def clear(t):
    est, se = t.get('square') or (t['est'], t['se'])
    return est / se


class WordsMatchNumbers(unittest.TestCase):
    def test_every_charge_was_tried_and_none_was_added(self):
        self.assertEqual([c['id'] for c in R['claims']], [c['id'] for c in CLAIMS])
        for c, was in zip(R['claims'], CLAIMS):
            self.assertEqual({t['fmt'] for t in c['trials']}, set(was['par']), c['id'])
            self.assertEqual((c['say'], c['how']), (was['say'], was['how']))
        self.assertEqual(R['changes'], CHANGES)
        self.assertEqual([(x['say'], x['why']) for x in R['untestable']], [tuple(x) for x in UNTESTABLE])

    def test_every_verdict_follows_from_its_numbers(self):
        cut = cutoff([chance(clear(t)) for c, t in TRIALS if not t['used']])
        self.assertAlmostEqual(cut, R['cut'], 3)
        for c, t in TRIALS:
            with self.subTest(c['id'], fmt=t['fmt']):
                est, se, tiny = t['est'], t['se'], t['tiny']
                if t['unit'] == 'pair':                            # judged as a variance, shown as its square root
                    (est, se), tiny = t['square'], tiny ** 2
                    self.assertAlmostEqual(root(est), t['est'], delta=.01 + .001 * abs(t['est']))
                want = "can't tell" if t['used'] else judge(est, se, tiny, R['cut'] * 1.001, t['look'] and t['look'][0], t.get('equal', False))
                self.assertEqual(t['verdict'], want)
                show = root if t['unit'] == 'pair' else float
                self.assertAlmostEqual(t['range'][0], show(est - 1.96 * se), delta=.01 * abs(t['range'][0]) + .01 * t['missed'])
                self.assertAlmostEqual(t['missed'], show(POWER * se), delta=.01 * t['missed'])

    def test_true_and_backwards_held_on_both_halves(self):
        for c, t in TRIALS:
            if t['verdict'] in ('true', 'true but tiny', 'backwards'):
                self.assertTrue(t['est'] > 0 if t['verdict'] != 'backwards' else t['est'] < 0, c['id'])
                if t['look']:                                      # the personal quirks are named on one half and tried on the other, so they have no look
                    self.assertGreater(t['look'][0] * t['est'], 0, c['id'])
                else:
                    self.assertEqual(t['unit'], 'repeat', c['id'])

    def test_every_sentence_says_the_number_and_the_right_way_round(self):
        for c, t in TRIALS:
            with self.subTest(c['id'], fmt=t['fmt']):
                self.assertEqual(t['says'], sentence(c, t['est']))
                self.assertIn(num(t['est']), t['says'])
                self.assertNotIn('{', t['says'])
        # the two sentences for a claim say opposite things: swapping one of these words for its partner turns one into the other
        turn = [('more', 'less'), ('more', 'fewer'), ('better', 'worse'), ('bigger', 'smaller'), ('longer', 'shorter'), ('slower', 'faster'), ('higher', 'lower'), ('shrunk', 'grown'), ('above', 'below'),
                ('was worth', 'cost'), ('further from', 'closer to'), ('worth', 'worse'), ('worth', 'cost'), ('saved', 'cost'), ('gained', 'lost'), ('above', 'short of'), ('gain', 'other way'), ('save', 'other way'), ('ran', 'other way')]
        for k, (yes, no) in WORDS.items():
            self.assertNotEqual(yes, no, k)
            self.assertEqual((yes.count('{x}'), no.count('{x}')), (1, 1), k)
            has = lambda s, w: re.search(rf'\b{w}\b', s)
            flips = [1 for a, b in turn if (has(yes, a) and has(no, b)) or (has(yes, b) and has(no, a))]
            self.assertTrue(flips, f'{k}: {yes} / {no}')

    def test_the_counts_and_the_costliest(self):
        for v, n in R['counts'].items():
            self.assertEqual(n, sum(t['verdict'] == v for _, t in TRIALS))
        self.assertEqual(R['costly'], costly(R['claims']))
        size = {(c['id'], t['fmt']): t for c, t in TRIALS}
        wins = [abs(size[tuple(x)]['win']) for x in R['costly']]
        self.assertEqual(wins, sorted(wins, reverse=True))
        self.assertTrue(all(size[tuple(x)]['verdict'] == 'backwards' for x in R['costly']))
        by = {c['id']: c for c in R['claims']}
        self.assertTrue(all(by[i]['act'] for i, _ in R['costly']))

    def test_the_drawings_show_what_the_sentences_say(self):
        """Where a drawing is just the two things compared, the gap between them is the result. This is how two broken trials were caught."""
        for c, t in TRIALS:
            self.assertTrue(t['measure'], c['id'])
            b = {x[0]: x[1] for x in t['bars']}
            for on, off in (('batted first', 'bowled first'), ('part-timers', 'regulars'), ('knockouts', 'other games'), ('fewer dots', 'more boundaries'), ('batters', 'fielding side'), ('spinners', 'seamers')):
                if set(b) == {on, off} and c['id'] not in ('bowl-first', 'bowl-england', 'chokers', 'spin-late'):
                    self.assertAlmostEqual(b[on] - b[off], t['est'], delta=.1 + .01 * abs(t['est']), msg=c['id'])
            if c['id'] == 'set-wicket':                            # sides did not lose more after a set man than their drawing shows
                self.assertLess(abs(t['est']), 3 * t['tiny'])

    def test_the_famous_pairs(self):
        for t in next(c for c in R['claims'] if c['id'] == 'chemistry')['trials']:
            self.assertEqual(len(t['pairs']), 8)
            self.assertGreaterEqual(sum(abs(did - due) <= luck for _, _, did, due, luck in t['pairs']), 7)       # what the reading says: together they make what two such players should
            self.assertLess(t['spread'], 1.1)

    def test_our_reading_has_no_numbers_of_its_own(self):
        ids = {c['id'] for c in CLAIMS}
        self.assertLessEqual(set(READING) | set(PAIR) | GAPS | NO_DRAWING, ids)
        self.assertLessEqual(set(VALUE) - {'wkt', 'r100', 'win', 'avg', 'runs', 'repeat', 'pts', 'pair'}, ids)
        for k, v in READING.items():
            self.assertNotRegex(v.replace('T20', ''), r'\d', k)

    def test_the_page_and_its_card(self):
        html = (ROOT / 'myths' / 'index.html').read_text(encoding='utf-8')
        self.assertNotIn('{{', html)
        n = R['counts']
        for x in (f"<b>{n['true'] + n['true but tiny']} held up</b>", f"<b>{n['backwards']} came out backwards</b>", f"{n['false']} came to nothing", f"For the other {n[OPEN]}"):
            self.assertIn(x, html)
        self.assertEqual((ROOT / 'data' / 'home' / 'myths.svg').read_text(encoding='utf-8'), picture(R))

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_the_page_rules(self):
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'test_myths.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
