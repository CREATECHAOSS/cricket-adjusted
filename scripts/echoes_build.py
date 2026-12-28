"""Echoes: the matches the page looks through, one file for each format, from raw/every_ball.

    python scripts/echoes_build.py        # data/echoes/T20.json, ODI.json and the home page's picture (Tests failed the likeness test)

Each innings is a string, one sign for an over: 35 + runs + 30 for each wicket. An over with 30 runs or three wickets is "!" and then its runs and its
wickets, each from 35 up. The digit in front says which of the match's two sides batted; innings are parted by "~". The matches are
those the test was run on (echoes_test.states): full length, with a result."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from echoes_test import FULL, WORK, paces, states  # noqa: E402

OUT = ROOT / 'data/echoes'


def sign(r, w):
    return chr(35 + r + 30 * w) if r < 30 and w < 3 else f'!{chr(35 + r)}{chr(35 + w)}'


def build(fmt):
    from every_ball import load
    states(fmt)
    d = load(fmt, ['comp', 'mid', 'date', 'inn', 'bat', 'bowl', 'over', 'runs', 'extras', 'kind', 'winner', 'target_overs', 'overs'])
    d['r'], d['w'] = d.runs + d.extras, (d.kind != '').astype(int)
    g = d.groupby(['comp', 'mid', 'inn', 'over'], sort=True).agg(date=('date', 'first'), bat=('bat', 'first'), bowl=('bowl', 'first'), r=('r', 'sum'), w=('w', 'sum'),
                                                              winner=('winner', 'first'), tov=('target_overs', 'first'), overs=('overs', 'first')).reset_index()
    shown = {r[1] for r in json.loads((ROOT / 'data/greatest-matches/index.json').read_text(encoding='utf-8'))['rows']}          # the rest get a 1, and no link
    comps, sides, rows, top = sorted(g.comp.unique()), {}, [], FULL.get(fmt)
    at = lambda s: sides.setdefault(s, len(sides))
    for (comp, mid), m in g.groupby(['comp', 'mid'], sort=False):
        won = m.winner.iloc[0]
        if top and (not won or m.overs.iloc[0] != top or (m.tov.dropna() != top).any() or m.inn.max() != 1):
            continue
        two, inns = [m.bat.iloc[0], m.bowl.iloc[0]], []
        for _, x in m.groupby('inn', sort=True):
            by = {o: (r, w) for o, r, w in zip(x.over, x.r, x.w)}
            inns.append(str(two.index(x.bat.iloc[0])) + ''.join(sign(*map(int, by.get(o, (0, 0)))) for o in range(int(x.over.max()) + 1)))
        rows.append(([comps.index(comp), str(mid), m.date.iloc[0], at(two[0]), at(two[1]), two.index(won), *([] if f'{comp}-{mid}' in shown else [1])], '~'.join(inns)))
    rows.sort(key=lambda r: (r[0][2], r[0][0], r[0][1]))
    own, now = paces(fmt)
    first, last = min(y for _, y in own), max(y for _, y in own)
    pace = {c: {'from': first, 'own': [round(float(own[c, y]), 3) for y in range(first, last + 1)], 'now': [round(float(now[c, y]), 3) for y in range(first, last + 1)]} for c in comps}
    out = dict(last=rows[-1][0][2], now=last, comps=comps, sides=list(sides), pace=pace, matches=[r[0] for r in rows], balls=[r[1] for r in rows])
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f'{fmt}.json'
    f.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    import gzip
    print(fmt, len(rows), 'matches to', out['last'], f.stat().st_size // 1024, 'KB,', len(gzip.compress(f.read_bytes())) // 1024, 'KB sent')


def picture():
    """data/home/echoes.svg: fifty chases that looked like 87/4 after 12 with 180 to get, by the page's own sums."""
    import subprocess
    js = """const C=require('./assets/echoes-core.js'),fs=require('fs'),r=(f)=>JSON.parse(fs.readFileSync('data/echoes/'+f+'.json'));
      const q=C.parse('India 87/4 after 12, chasing 180');console.log(JSON.stringify(C.nearest(C.open(r('T20')),q,r('weights').T20.w).map(b=>[C.ended(b).won,b.inn.r.slice(12).map(x=>b.g.inns[0].r[b.g.inns[0].n]+1-x)])));"""
    got = json.loads(subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    x, y = (lambda o: 90 + 97.5 * o), (lambda r: 430 - 3.4 * max(0, r))
    line = lambda p, how: f'<polyline points="{" ".join(f"{x(i):.0f},{y(v):.0f}" for i, v in enumerate(p))}" fill="none" {how}/>'
    won = sum(w for w, _ in got)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>'
           '<path d="M90 430H870" stroke="#5b6d9c"/>' + ''.join(line(p, 'stroke="#7f92c4" stroke-width="2" opacity=".45"') for w, p in got if not w) + ''.join(line(p, 'stroke="#ffb27a" stroke-width="4"') for w, p in got if w)
           + f'<circle cx="90" cy="{y(93):.0f}" r="9" fill="#fff"/><text x="90" y="52" font-size="28" fill="#b9c6e4">87/4 after 12, chasing 180. The 50 most like it:</text><text x="90" y="92" font-size="28" fill="#ffb27a">{won} won</text>'
           '<text x="90" y="480" font-size="28" fill="#b9c6e4">12 overs</text><text x="870" y="480" font-size="28" fill="#b9c6e4" text-anchor="end">20 overs</text></svg>\n')
    (ROOT / 'data/home/echoes.svg').write_text(svg, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    for fmt in ('T20', 'ODI'):
        build(fmt)
    picture()
