"""The Second Screen: a few whole matches, their figures worked out here from today's published numbers, played through the page's own code.

    python scripts/test_watch.py
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from watch_replay import expect  # noqa: E402


class Watch(unittest.TestCase):
    def test_replays(self):
        few = expect(json.loads((ROOT / 'data/watch/replays.json').read_text(encoding='utf8')))
        self.assertEqual({m['f'] for m in few}, {'T20', 'ODI', 'TEST'})
        self.assertGreater(sum(bool(w) for m in few for w in m['want']), 150)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'replays.json'
            f.write_text(json.dumps(few), encoding='utf8')
            r = subprocess.run(['node', str(ROOT / 'scripts/test_watch.js'), str(f)], capture_output=True, text=True, encoding='utf8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_shown(self):
        """A stretch is shown only if it passed all three parts of the rule (scripts/watch_check.py)."""
        for k, v in json.loads((ROOT / 'data/watch/check.json').read_text(encoding='utf8'))['parts'].items():
            ok = v['lead'][1] > 0 and v['miss'][1] <= 0 <= v['miss'][2] and abs(v['miss'][0]) < 5 and v['slope'][1] <= 1 <= v['slope'][2]
            self.assertEqual(v['shown'], ok, k)

    def test_words(self):
        """No betting words, and nothing that calls the look-alikes a forecast."""
        for f in ('src/watch_page.html', 'assets/watch.js', 'assets/watch-core.js'):
            t = (ROOT / f).read_text(encoding='utf8').lower()
            for w in (' bet ', 'betting', 'bookmaker', 'wager', 'stake', 'favourite', 'punt'):
                self.assertNotIn(w, t, f)


if __name__ == '__main__':
    unittest.main()
