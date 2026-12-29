"""How much each page downloads on a first visit:  python scripts/weigh.py [how many]

Counts the page itself, every script, style and picture it names, and the files its scripts ask for before the reader does anything (FIRST, kept by
hand, because only the scripts know). Text is weighed gzipped, about as it is sent. Pictures marked loading="lazy" are left out, and
so are fonts, which the site doesn't send. Files shared by pages, such as site.css, count on each: a first visit starts with nothing saved."""
import gzip
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = {'.html', '.js', '.mjs', '.css', '.json', '.svg'}
THREE = 'assets/vendor/three.min.js'
FIRST = {                                               # page: what its scripts fetch as it opens, as a name or a pattern
    'ask': ['data/ask/who.json', 'data/ask/words.json', 'data/ask/balls-IPL.json'], 'beat': ['data/beat/mid-t20s.json', 'data/ledger/ledger.json', 'data/ledger/frozen/2027Q1-matches.json'],
    'today': ['data/today/03.json'], 'collapse': ['data/collapse/page.json', 'data/collapse/innings.json'], 'paper': [], 'selection': ['data/selection/men.json'],
    'eternal': ['data/eternal/cup.json'],
    'index': ['data/today/12.json'], 'arms-race': ['data/arms-race/seasons.json', 'data/arms-race/race.json', 'data/arms-race/check.json', 'data/ledger/frozen/t20-pace-2026.json'],
    'captains-call': ['data/captains-call/calls.json'], 'careers': ['data/careers/test.json', 'data/careers/records.json', 'data/careers/past.json'],
    'draft': ['data/draft/profiles.json', 'data/draft/ipl.json'], 'galaxy': ['data/galaxy/players.json', THREE, 'assets/galaxy-scene.js'], 'getting-in': ['data/settle/settle.json'],
    'globe': ['data/globe/globe.json', 'data/globe/land.json', THREE, 'assets/globe-scene.js'],
    'greatest-matches': ['data/greatest-matches/index.json', 'data/greatest-matches/nerve.json', 'data/greatest-matches/ODI-2019.json'],
    'grounds': ['data/grounds/grounds.json', 'data/grounds/men.json', 'data/grounds/check.json'], 'last-over': ['data/last-over/chases.json', 'data/last-over/days.json'],
    'leagues': ['data/leagues/t20_global.json'], 'ledger': ['data/ledger/ledger.json', 'data/ledger/frozen/2027Q1-matches.json', 'data/ledger/frozen/2027Q1-men.json'],
    'long-game': ['data/long-game/index.json', 'data/long-game/table.json', 'data/long-game/2019.json'], 'lost-years': ['data/lost-years/lost.json', 'data/lost-years/top.json'],
    'away': ['data/away/page.json', 'data/away/men.json'], '150': ['data/one-fifty/page.json'], 'belt': ['data/belt/page.json'], 'fortress': ['data/fortress/page.json', 'data/fortress/TEST.json'], 'reach': ['data/reach/page.json'], 'race': ['data/race/page.json', 'data/race/ODI-bat.json'], 'against-all-odds': ['data/odds/page.json', 'data/odds/men.json', 'data/odds/men/20.json'], 'museum': ['data/museum/museum.json', 'data/museum/walls.json', THREE, 'assets/museum-build.js', 'assets/museum-scene.js'],
    'name-match': ['data/name-match/matches.json', 'data/greatest-matches/ODI-2019.json'], 'grid': ['data/grid/men.json', 'data/grid/days.json'], 'degrees': ['data/degrees/web.bin'], 'higher': ['data/higher/days.json'], 'mystery': ['data/page/mystery.json', 'data/mystery/answers.json'], 'myths': ['data/myths/results.json'], 'one-cricket': ['data/one-cricket/bowlers.json'],
    'watch': ['data/echoes/T20.json', 'data/rain/rain.json', 'data/watch/check.json'], 'echoes': ['data/echoes/T20.json'], 'rivalry': ['data/rivalry/TEST.json', 'data/rivalry/met-TEST.json'], 'unlucky': ['data/unlucky/page.json'], 'pairs': ['data/stands/page.json', 'data/stands/men.json', 'data/stands/00.json', 'data/stands/01.json'], 'your-age': ['data/your-age/men.json', 'data/your-age/greats.json'], 'greatest': ['data/greatest/men.json', 'data/greatest/page.json'], 'unfinished': ['data/unfinished/page.json'], 'turning': ['data/turning/page.json', 'data/turning/balls.json'],
    'rain': ['data/rain/rain.json'], 'records': ['data/records/records.json'], 'replay': ['data/replay/matches.json'], 'scout': ['data/scout/scout.json'],
    'selectors': ['data/selectors/page.json', 'data/selectors/players.json', 'data/selectors/ODI-India.json'], 'sides': ['data/sides/odi.json', 'data/sides/leagues.json', 'data/sides/check.json'],
    'skyline': ['data/replay/matches.json', THREE, 'assets/skyline-scene.js', 'data/replay/2026.json'], 'stat-machine': ['data/stat-machine/page.json'],
    'tests': ['data/tests/alltime_batting.json', 'data/tests/era_par.json', 'data/tests/x_phases.json', 'data/tests/alltime_bowling.json', 'data/tests/tests_matchlevel.json', 'data/tests/tests_ridge.json'],
    'timeless': ['data/timeless/players.json', 'data/timeless/tables.json'], 'twins': ['data/twins/page.json'],
    'white-ball': ['data/white-ball/wb_exp_table.json', 'data/white-ball/wb_levels.json', 'data/white-ball/wb_ml_IPL.json'],
    'wins': ['data/wins/players.json', 'data/wins/years.json', 'data/wins/check.json'], 'world-cup': ['data/world-cup/cup.json', 'data/world-cup/past.json', 'data/world-cup/check.json'],
    'wtc': ['data/wtc/live.json'], 'player': [], 'nerds': [], '404': [],
}


def size(path):
    b = (ROOT / path).read_bytes()
    return len(gzip.compress(b.replace(b'\r\n', b'\n'), 6)) if Path(path).suffix in TEXT else len(b)


def named(page):
    """The page and what its HTML names, without pictures that wait until they are scrolled to."""
    text = re.sub(r'<img[^>]*loading="lazy"[^>]*>|<a [^>]*>|<link rel="(?:canonical|apple-touch-icon|manifest)"[^>]*>|<meta[^>]*>', '', (ROOT / page).read_text(encoding='utf-8'))
    out = {page}
    for u in re.findall(r'(?:src|href|data-links)="([^"#?]+)', text):
        if not u.startswith(('http', 'data:', 'mailto')):
            p = os.path.normpath(os.path.join(os.path.dirname(page), u)).replace('\\', '/')
            if (ROOT / p).is_file() and not p.endswith('.html'):
                out.add(p)
    return out


def pages():
    return {'index': 'index.html', '404': '404.html', **{p.parent.name: f'{p.parent.name}/index.html' for p in ROOT.glob('*/index.html')}}


def weigh():
    out = {}
    for name, page in pages().items():
        if (ROOT / page).exists():
            out[name] = {p: size(p) for p in named(page) | set(FIRST.get(name, []))}
    return out


if __name__ == '__main__':
    w = weigh()
    for name in sorted(w, key=lambda k: -sum(w[k].values()))[:int(sys.argv[1]) if len(sys.argv) > 1 else None]:
        top = sorted(w[name].items(), key=lambda x: -x[1])[:4]
        print(f'{sum(w[name].values()) / 1024:7.0f} KB  {name:18}' + ', '.join(f'{p} {v / 1024:.0f}' for p, v in top))
    print('not in FIRST:', sorted(set(w) - set(FIRST)))
