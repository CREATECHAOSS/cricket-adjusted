"""The Last Over: its data against data/replay, and its rules (scripts/test_last_over.js for the bat, test_last_over_bowl.js for the ball), a script's parts side by side."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import last_over  # noqa: E402

PARTS = ('rules', 'days', 'perfect', 'sharp', 'fair', 'slog', 'random', 'none')
BOWLING = ('rules', 'days', 'players', 'perfect', 'sharp', 'fair', 'poor', 'blind', 'random', 'crossed', 'same0', 'same1', 'same2', 'same3')


class LastOver(unittest.TestCase):
    def test_data_is_what_the_matches_say(self):
        self.assertEqual(json.loads(last_over.OUT.read_text(encoding='utf-8')), json.loads(json.dumps(last_over.build())))

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_rules(self):
        self.play('test_last_over.js', PARTS)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_bowling(self):
        self.play('test_last_over_bowl.js', BOWLING[:7])
        self.play('test_last_over_bowl.js', BOWLING[7:])

    def play(self, script, parts):
        js = str(Path(__file__).with_name(script))
        running = {p: subprocess.Popen([shutil.which('node'), js, p], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8') for p in parts}
        said = {p: r.communicate()[0] for p, r in running.items()}
        self.assertEqual({p: r.returncode for p, r in running.items()}, dict.fromkeys(parts, 0), '\n'.join(said[p] for p, r in running.items() if r.returncode))


if __name__ == '__main__':
    unittest.main()
