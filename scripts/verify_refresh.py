"""Safety checks on refreshed data, run before it is committed. Exits 1 if any check fails.

    python scripts/verify_refresh.py                # everything
    python scripts/verify_refresh.py --no-browser   # skip the Chromium pass (no Playwright needed)

1. Data    every file in data/ is strict JSON with no NaN or Infinity, and none of the committed files is missing or empty.
2. Counts  every format and league has at least as many matches as the last commit, and its latest match is no older.
           A partial download can't replace good data. --allow-fewer turns this into a warning.
3. Stamps  every page says "Data through <date>" with the date in data/refresh.json, and no {{token}} was left unfilled.
4. Tests   every scripts/test_*.py.
5. Browser each page in headless Chromium, every tab, format and league opened: no console errors, failed downloads or blank
           sections. One page at a time, to keep memory low.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed  # noqa: E402
from refresh_all import ROOT, published, read_disk  # noqa: E402

PAGES = {'': 'all', 'rivalry/': 'rivalry', 'ask/': 'ask', 'turning/': 'turning', 'unfinished/': 'unfinished', '150/': 'one_fifty', 'today/': 'today', 'belt/': 'belt', 'fortress/': 'fortress', 'race/': 'race', 'reach/': 'reach', 'against-all-odds/': 'odds', 'away/': 'away', 'grid/': 'grid', 'name-match/': 'name_match', 'greatest/': 'greatest_way', 'your-age/': 'your_age', 'unlucky/': 'unlucky', 'pairs/': 'pairs', 'tests/': 'tests', 'white-ball/': 'white_ball', 'leagues/': 'leagues', 'draft/': 'leagues', 'replay/': 'IPL', 'timeless/': 'tests', 'eternal/': 'eternal', 'mystery/': 'tests', 'higher/': 'higher', 'degrees/': 'degrees', 'last-over/': 'IPL', 'skyline/': 'IPL', 'galaxy/': 'tests', 'globe/': 'tests', 'museum/': 'tests', 'long-game/': 'long_game', 'collapse/': 'collapse', 'arms-race/': 'arms', 'selection/': 'selection', 'captains-call/': 'captains', 'ledger/': 'ledger', 'beat/': 'beat', 'wtc/': 'wtc', 'paper/': 'paper', 'records/': 'records', 'myths/': 'myths', 'wins/': 'wins', 'sides/': 'sides', 'twins/': 'twins', 'scout/': 'scout', 'player/': 'player', 'lost-years/': 'lost_years', 'greatest-matches/': 'greatest_matches', 'grounds/': 'grounds', 'world-cup/': 'world_cup', 'getting-in/': 'settle', 'one-cricket/': 'one_cricket', 'watch/': 'watch', 'echoes/': 'echoes', 'careers/': 'careers', 'rain/': 'rain', 'stat-machine/': 'stat_machine', 'selectors/': 'selectors', 'nerds/': 'all'}   # page -> its date in facts


def strict(text):
    """Parse JSON, refusing NaN, Infinity and numbers too big for a float (Python's parser lets all three through)."""
    def constant(name):
        raise ValueError(f'contains {name}')

    def number(s):
        x = float(s)
        if not math.isfinite(x):
            raise ValueError(f'contains {s}, which overflows to Infinity')
        return x
    return json.loads(text, parse_constant=constant, parse_float=number)


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True)


def check_data(base):
    bad, files = [], sorted((ROOT / 'data').rglob('*.json'))
    for p in files:
        name = p.relative_to(ROOT).as_posix()
        try:
            d = strict(p.read_text(encoding='utf-8'))
            if not d or (isinstance(d, dict) and any(k in d and not d[k] for k in ('rows', 'matches', 'players', 'bat', 'bowl'))):
                bad.append(f'{name} is empty')
        except ValueError as e:
            bad.append(f'{name}: {e}')
    committed = git('ls-tree', '-r', '--name-only', base, 'data/').stdout.decode().split()
    bad += [f'{f} is missing' for f in committed if not (ROOT / f).exists()]
    return bad, f'{len(files)} files'


def compare(before, now):
    bad = []
    for name, (n, last) in before.items():
        if name not in now:
            bad.append(f'{name}: no longer exported')
        elif now[name][0] < n:
            bad.append(f'{name}: {now[name][0]:,}, was {n:,}')
        elif last and now[name][1] < last:
            bad.append(f'{name}: latest match {now[name][1]}, was {last}')
    return bad


def check_counts(base):
    def committed(path):
        r = git('show', f'{base}:{path}')
        return packed.loads(r.stdout.decode('utf-8')) if r.returncode == 0 else None
    before, now = published(committed), published(read_disk)
    if not before:
        return [f'no published counts found in {base}'], ''
    gained = [f'{k} +{now[k][0] - v[0]}' for k, v in before.items() if k in now and now[k][0] > v[0]]
    return compare(before, now), f'{len(before)} counts; ' + (', '.join(gained) or 'none changed')


def check_stamps():
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    from build import facts
    known, bad = facts(), []
    for page, key in PAGES.items():
        html = (ROOT / page / 'index.html').read_text(encoding='utf-8')
        want = f'Data through {known[key]["through"]}'
        if want not in html:
            bad.append(f'{page or "home"}: "{want}" not found; run build.py')
        left = re.findall(r'\{\{[\w.-]+\}\}', html)
        if left:
            bad.append(f'{page or "home"}: unfilled {", ".join(sorted(set(left)))}')
    return bad, f'through {known["all"]["through"]}'


def check_tests(jobs):
    left = ROOT / '.refresh/left.json'                                    # a page refresh_all.py put back: its old figures may not match the new files they came from, and that mustn't stop the rest
    left = {Path(f).name for f in json.loads(left.read_text())} if left.exists() else set()
    files = [f for f in sorted((ROOT / 'scripts').glob('test_*.py')) if f.name not in left]
    env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='2')

    def one(f):
        r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'scripts', '-p', f.name], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        ran = re.search(r'Ran (\d+) test', r.stderr)
        n = int(ran[1]) if ran else 0
        skipped = re.search(r'skipped=(\d+)', r.stderr)
        fail = '' if r.returncode == 0 and n else f'{f.name}:\n' + '\n'.join(r.stderr.splitlines()[-25:])
        return n, int(skipped[1]) if skipped else 0, fail
    with ThreadPoolExecutor(jobs) as pool:
        out = list(pool.map(one, files))
    return [x[2] for x in out if x[2]], f'{sum(x[0] for x in out)} tests in {len(files)} files, {sum(x[1] for x in out)} skipped' + (f'; left out, as those pages were not rebuilt: {", ".join(sorted(left))}' if left else '')


# ---- browser --------------------------------------------------------------------------------------------------------

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


SCROLL = """async () => {
  for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * 0.9) {
    scrollTo(0, y); await new Promise((r) => setTimeout(r, 60));
  }
}"""
# Charts and table rows on show: none means the view is blank.
DRAWN = "() => [...document.querySelectorAll('#dash-root svg, #dash-root tbody tr')].filter((e) => e.getClientRects().length).length"


def walk(page, name):
    """Open every tab, format and league of a page, scrolling through each so lazy files load too. Returns blank views."""
    blank, views = [], 0

    def look(label):
        nonlocal views
        page.wait_for_load_state('networkidle')
        page.evaluate(SCROLL)
        page.wait_for_load_state('networkidle')
        views += 1
        if not page.evaluate(DRAWN):
            blank.append(f'{label}: no chart or table row drawn')

    if name in ('tests/', 'white-ball/'):
        formats = ['IPL', 'T20I', 'ODI'] if name == 'white-ball/' else ['']
        tabs = page.eval_on_selector_all('a.tc-tab[data-tab]', 'els => els.map((e) => e.dataset.tab)')
        if len(tabs) != 4:
            blank.append(f'{len(tabs)} tabs instead of 4')
        for fmt in formats:
            if fmt:
                page.locator(f'[data-fmt="{fmt}"]').first.click()
            for tab in tabs:
                page.locator(f'a.tc-tab[data-tab="{tab}"]').click()
                look(f'{fmt} {tab}'.strip())
    elif name == 'leagues/':
        look('ladder')
        pills = page.locator('#lg-pills button')
        if pills.count() < 10:
            blank.append(f'{pills.count()} league buttons instead of 10')
        for i in range(pills.count()):
            pills.nth(i).click()
            look(pills.nth(i).inner_text())
    else:
        page.wait_for_load_state('networkidle')
        page.evaluate(SCROLL)
        views = 1
        if len(page.inner_text('body')) < 300:
            blank.append('almost no text')
    return blank, views


def open_page(name, root):
    """Opens one page in a browser of its own and walks it. Returns what went wrong, and how many views it opened."""
    from playwright.sync_api import sync_playwright
    errors, views = [], 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport=dict(width=1280, height=900))
            page.on('console', lambda m: m.type == 'error' and errors.append(f'console: {m.text}'))
            page.on('pageerror', lambda x: errors.append(f'script error: {x}'))
            page.on('requestfailed', lambda r: errors.append(f'failed: {r.url} ({r.failure})'))
            page.on('response', lambda r: r.status >= 400 and errors.append(f'HTTP {r.status}: {r.url}'))
            page.goto(root + name, wait_until='load')
            blank, views = walk(page, name)
            errors += blank
            if page.locator('#dashboard-notice:not([hidden])').count():
                errors.append('the "data could not load" notice is showing')
        except Exception as e:             # a missing control or a timeout is a failure of this page, not of the script
            log = [x.strip(' -') for x in str(e).splitlines() if x.strip()]
            errors.append('; '.join(dict.fromkeys(log[:1] + log[1:][-6:]))[:700])      # the end of Playwright's log says what was in the way
        finally:
            browser.close()
    return list(dict.fromkeys(errors)), views


def in_time(command, limit, goes=2):
    """Runs a command that prints JSON. A page can freeze its browser, which Playwright waits on for ever, so a slow one is stopped and tried once more."""
    for go in range(goes):
        try:
            r = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=limit, cwd=ROOT)
        except subprocess.TimeoutExpired:
            continue
        try:
            return (*json.loads(r.stdout), go)
        except ValueError:
            return ['; '.join(r.stderr.splitlines()[-3:]) or 'no answer'], 0, go
    return [f'froze: nothing within {limit}s, {goes} times'], 0, goes


def check_browser(limit=150):
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root, bad, seen = f'http://127.0.0.1:{server.server_port}/', [], []
    try:
        for name in PAGES:                         # one process and one browser per page, so memory is handed back in between
            errors, views, again = in_time([sys.executable, __file__, '--page', name, root], limit)
            seen.append(f'{name.strip("/") or "home"} {views}' + (' (froze once)' if again == 1 else ''))
            bad += [f'{name or "home"} {e}' for e in errors]
    finally:
        server.shutdown()
        server.server_close()
    return bad, 'views opened: ' + ', '.join(seen)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--no-browser', action='store_true', help='skip the Chromium pass')
    ap.add_argument('--allow-fewer', action='store_true', help='warn, instead of failing, when a count went down')
    ap.add_argument('--base', default='HEAD', help='commit whose data the counts are compared with')
    ap.add_argument('--jobs', type=int, default=4, help='test files run at once')
    ap.add_argument('--page', nargs=2, metavar=('NAME', 'ROOT'), help=argparse.SUPPRESS)      # one page, for check_browser
    a = ap.parse_args(argv)
    if a.page:
        print(json.dumps(open_page(*a.page)))
        return 0
    checks = [('Data', lambda: check_data(a.base)), ('Counts', lambda: check_counts(a.base)), ('Stamps', check_stamps),
              ('Tests', lambda: check_tests(a.jobs))]
    if not a.no_browser:
        checks.append(('Browser', check_browser))
    failed, report = False, []
    for name, check in checks:
        t = time.perf_counter()
        try:
            bad, note = check()
        except Exception as e:
            bad, note = [f'{type(e).__name__}: {e}'], ''
        soft = name == 'Counts' and a.allow_fewer
        verdict = 'ok' if not bad else 'warning' if soft else 'FAILED'
        failed |= verdict == 'FAILED'
        report.append(f'{name:8} {verdict:8} {time.perf_counter() - t:5.0f}s  {note}')
        report += [f'    {line}' for b in bad for line in b.splitlines()]
        print('\n'.join(report[-1 - sum(len(b.splitlines()) for b in bad):]), flush=True)
    if a.no_browser:
        print('Browser  skipped (--no-browser)')
    print('Not safe to commit.' if failed else 'All checks passed.')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('## Checks\n\n```\n' + '\n'.join(report) + '\n```\n')
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
