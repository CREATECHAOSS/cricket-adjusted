"""The repo is private from 1 January 2027, so nothing a visitor can open may link to it: python scripts/test_repo_links.py"""
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent.parent
HIDDEN = ('scripts/', 'docs/', 'blender/', '.github/')                      # .assetsignore: never published. src/ is checked, since pages are made from it
KINDS = ('.html', '.js', '.mjs', '.css', '.json', '.svg', '.webmanifest', '.xml')
OURS = re.compile(r'(github(usercontent)?\.com|github\.io)/+(CREATECHAOSS|\{\{?\w*REPO|\{repo|\$\{[\w.]*repo)|createchaoss\.github\.io', re.I)


class NoRepoLinks(unittest.TestCase):
    def files(self):
        out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True).stdout.split('\n')
        return [f for f in out if f == 'build.py' or f == 'scripts/front.py' or f.endswith(KINDS) and not f.startswith(HIDDEN)]

    def test_the_pattern_finds_them(self):
        for x in ('https://github.com/CREATECHAOSS/cricket-adjusted', 'https://github.com/{{LG_REPO}}/blob/main/x', 'https://github.com/{repo}', 'https://github.com/${F.repo}/commit', 'https://createchaoss.github.io/cricket-adjusted/'):
            self.assertRegex(x, OURS)
        self.assertNotRegex('https://github.com/outside-edge/ipl_auction', OURS)

    def test_no_page_links_to_the_repo(self):
        files = self.files()
        self.assertGreater(sum(f.endswith('index.html') for f in files), 40)
        bad = [f for f in files if (ROOT / f).exists() and OURS.search((ROOT / f).read_text(encoding='utf-8', errors='ignore'))]
        self.assertEqual(bad, [], 'Link to the copy the site serves (../data/...), or say it in words')

    def test_the_results_files_are_there(self):
        n = 0
        for page in (ROOT / 'src').glob('*.html'):
            for link in re.findall(r'href="\.\./(data/[^"?#{]+)"', page.read_text(encoding='utf-8')):
                self.assertTrue((ROOT / link).exists(), (page.name, link))
                n += 1
        self.assertGreater(n, 8)


if __name__ == '__main__':
    unittest.main()
