"""The batting order: the sum, the verdict on file, and that nothing was published."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import order_check  # noqa: E402

CHECK = json.loads((ROOT / 'data/order/check.json').read_text(encoding='utf-8'))


class Order(unittest.TestCase):
    def test_the_sum_is_the_innings_played_out(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_order.js')], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-800:])

    def test_verdict(self):
        self.assertEqual({k: bool(v) for k, v in order_check.judge(CHECK).items()}, CHECK['passed'])
        self.assertEqual(CHECK['passed'], dict(A=True, B=False))

    def test_no_page(self):
        """The rule: without B there is no page."""
        self.assertFalse((ROOT / 'order').exists())

    def test_write_up_quotes_the_file(self):
        t, a = (ROOT / 'README.md').read_text(encoding='utf-8'), json.loads((ROOT / 'data/order/after.json').read_text(encoding='utf-8'))
        for v in (f"{CHECK['falls']:,}", f"{CHECK['size']['est']:.2f}", f"{CHECK['change']['est']:.2f}", f"{CHECK['rmse']['told']:.2f}", f"{a['other_sent']['est']:.2f}", f"{a['usual_sent']['est']:.2f}"):
            self.assertIn(v, t.split('## The batting order')[1].split('\n## ')[0])


if __name__ == '__main__':
    unittest.main()
