"""Checks data/onthisday against the scorecards: python -m unittest discover -s scripts -p test_on_this_day.py"""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import on_this_day  # noqa: E402


class OnThisDay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = json.loads(on_this_day.BOX.read_text(encoding='utf-8'))
        cls.days = {f'{f.stem}-{d}': rows for f in on_this_day.OUT.glob('*.json') for d, rows in json.loads(f.read_text(encoding='utf-8')).items()}

    def test_published_from_these_scorecards(self):
        self.assertEqual(self.days, on_this_day.pick(self.box))

    def test_every_day_a_test_began(self):
        self.assertEqual(set(self.days), {m[0][5:] for m in self.box['matches']})
        for day, rows in self.days.items():
            self.assertTrue(1 <= len(rows) <= on_this_day.KEEP and all(r[6] > 0 for r in rows), day)

    def test_laker(self):
        self.assertEqual(self.days['07-26'][0][:6], [1956, 'Old Trafford, Manchester', 'England', 'Australia', 'Jim Laker', '9/37 & 10/53'])


if __name__ == '__main__':
    unittest.main()
