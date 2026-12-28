"""Checks the home page's charts against the data: python -m unittest discover -s scripts -p test_number_pictures.py"""

from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import number_pictures as n  # noqa: E402


class NumberPictures(unittest.TestCase):
    def test_published_from_todays_numbers(self):
        for name, draw in (('tests', n.tests), ('white-ball', n.white_ball), ('leagues', n.leagues), ('wins', n.wins), ('grounds', n.grounds), ('world-cup', n.world_cup), ('twins', n.twins), ('sides', n.sides), ('long-game', n.long_game), ('records', n.records)):
            with self.subTest(name):
                made = draw()
                self.assertEqual((n.OUT / f'{name}.svg').read_text(encoding='utf-8'), made)
                root = ET.fromstring(made)
                spots = [(float(e.get('cx')), float(e.get('cy'))) for e in root.iter('{http://www.w3.org/2000/svg}circle')]
                self.assertTrue(all(20 < x < n.W - 20 and 20 < y < n.H - 20 for x, y in spots))

    def test_who_is_named(self):
        self.assertIn('>Bradman<', n.tests())
        self.assertEqual(len(re.findall(r'<circle', n.leagues())), len(n.read('data/leagues/t20_global.json')['ladder']))


if __name__ == '__main__':
    unittest.main()
