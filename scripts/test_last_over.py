"""The Last Over: its data against data/replay, and its rules (scripts/test_last_over.js), every part side by side."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import last_over  # noqa: E402

PARTS = ('rules', 'days', 'perfect', 'sharp', 'fair', 'slog', 'random', 'none')


class LastOver(unittest.TestCase):
    def test_data_is_what_the_matches_say(self):
        self.assertEqual(json.loads(last_over.OUT.read_text(encoding='utf-8')), json.loads(json.dumps(last_over.build())))

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_rules(self):
        js = str(Path(__file__).with_name('test_last_over.js'))
        running = {p: subprocess.Popen([shutil.which('node'), js, p], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8') for p in PARTS}
        said = {p: r.communicate()[0] for p, r in running.items()}
        self.assertEqual({p: r.returncode for p, r in running.items()}, dict.fromkeys(PARTS, 0), '\n'.join(said[p] for p, r in running.items() if r.returncode))


if __name__ == '__main__':
    unittest.main()
