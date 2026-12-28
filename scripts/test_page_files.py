"""The lighter copies the pages download say what the full files say, and no page grows heavy unseen:  python -m unittest discover -s scripts -p test_page_files.py"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import page_files, weigh  # noqa: E402

read = lambda p: json.loads((ROOT / 'data' / f'{p}.json').read_text(encoding='utf-8'))


class PageFiles(unittest.TestCase):
    def test_they_unpack_to_the_same_rows(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_page_files.js'), json.dumps(page_files.FILES)], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-900:])

    def test_each_page_gets_all_of_its_own_men(self):
        rows = read('players/links')
        for page, i in page_files.LINKS.items():
            got = [[*r[:12], r[2] if r[12] == 1 else r[12]] for r in read(f'page/links-{page}')]
            self.assertEqual(got, [r for r in rows if r[i]], page)

    def test_every_page_is_weighed_and_none_is_too_heavy(self):
        w = weigh.weigh()
        self.assertEqual(set(w) - set(weigh.FIRST), set(), 'say in scripts/weigh.py what it fetches first')
        for page, files in w.items():
            self.assertLess(sum(files.values()) / 1024, {'tests': 1400, 'white-ball': 1000}.get(page, 500), page)


if __name__ == '__main__':
    unittest.main()
