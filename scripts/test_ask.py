"""Ask Cricket: the published test stands, both halves of the questions still read as well as they must, and every answer can be written."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask_test  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class Ask(unittest.TestCase):
    def test_the_published_result(self):
        t = json.loads((ROOT / 'data/ask/test.json').read_text(encoding='utf-8'))
        self.assertGreaterEqual(t['right'], .9 * t['questions'])
        self.assertEqual(t['hidden'], 0)
        self.assertEqual(t['questions'], sum(not seen for *_, seen in ask_test.questions()))

    def test_the_questions_are_still_read(self):              # new men can take over a surname, so not every last one is held to
        for half in ('seen', 'unseen'):
            done = ask_test.check(half)
            self.assertGreaterEqual(sum(d['got'] == d['want'] for d in done), .95 * len(done), half)
            self.assertTrue(all(d['shown'] for d in done), half)

    def test_every_answer(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_ask.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
