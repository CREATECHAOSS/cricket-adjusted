"""The Eternal Cup: a World Cup of the 32 greatest one-day sides, by Greatest Sides' own ratings.

    python scripts/heavy.py --need 1.5 scripts/eternal.py        # by hand; writes data/eternal/cup.json, under a minute

The sides are picked by rating alone. Take every side after every ODI, strongest first, and let it in unless its country already has four, or has
one within five years of it, or it shares more than five of its usual eleven with a side already in from the same country. The cup is a fixed
edition: a code shared between friends must go on giving the same cup, so the weekly refresh leaves this file alone.

The cup is played from Greatest Sides' odds, on a neutral ground. The ball-by-ball engine built for it failed its test (eternal_check.py).
"""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eternal_fit as fit  # noqa: E402
import sides  # noqa: E402

ROOT, OUT = fit.ROOT, fit.OUT
SIDES, A_COUNTRY, APART, SHARED, TIMES, EDITION = 32, 4, 5, 5, 20000, 1
RISE = {'0': 0, '1': .1, '2': .2}                                                # what if the game got better: log odds every ten years (about 52.5 and 55 in 100)


def elevens(H):
    x = pd.read_parquet(ROOT / '.refresh' / 'sides' / 'ODI_xi.parquet').groupby(['mk', 'side']).pid.apply(list)
    xi = {}
    for i, mk in enumerate(H.m.mk):
        for s, t in ((0, H.a[i]), (1, H.b[i])):
            if (mk, s) in x.index and len(x[mk, s]) == 11:
                xi.setdefault(int(t), []).append((int(H.day[i]), x[mk, s]))
    return xi


def usual(games, day):
    """The eleven men who played most of the side's ODIs in the year around the day; level men by who played nearest to it."""
    near = [g for g in games if abs(g[0] - day) <= 183]
    n, gap = {}, {}
    for d, men in near:
        for p in men:
            n[p], gap[p] = n.get(p, 0) + 1, min(gap.get(p, 999), abs(d - day))
    return sorted(n, key=lambda p: (-n[p], gap[p], p))[:11]


def pick(H, keep):
    xi, got = elevens(H), []
    rows = sorted(((float(b), float(e), int(H.day[i]), int(a)) for i, k, v, d in keep for a, b, e in zip(k, v, d)), key=lambda r: (-r[0], r[2]))
    for v, e, day, t in rows:
        mine = [g for g in got if g['t'] == t]
        if len(mine) >= A_COUNTRY or any(abs(g['day'] - day) < APART * 365.25 for g in mine):
            continue
        men = usual(xi[t], day)
        if any(len(set(men) & set(g['men'])) > SHARED for g in mine):
            continue
        got.append(dict(t=t, v=v, e=e, day=day, men=men))
        if len(got) == SIDES:
            return got


def main():
    H, P, keep, c, _ = fit.tracked()
    names = json.loads((ROOT / '.refresh' / 'wins' / 'names_ODI.json').read_text(encoding='utf-8'))
    order = pd.read_parquet(ROOT / '.refresh' / 'sides' / 'ODI_bat.parquet').groupby('pid').pos.mean()
    out = []
    for g in pick(H, keep):
        near = [i for i in range(H.M) if g['t'] in (H.a[i], H.b[i]) and g['day'] - 731 < H.day[i] <= g['day'] and np.isfinite(H.res[i])]
        won = sum(H.res[i] == (1 if H.a[i] == g['t'] else 0) for i in near)
        team = H.teams[g['t']].split('|')[1]
        year = int(sides.day(g['day'])[:4])
        out.append(dict(id=f"{team.lower().replace(' ', '-')}-{year}", team=team, year=year, on=sides.day(g['day']), v=round(g['v'], 3), e=round(g['e'], 3), played=len(near), won=int(won),
                        xi=[names[p] for p in sorted(g['men'], key=lambda p: order.get(p, 11))]))
    file = dict(edition=EDITION, through=sides.day(H.day[-1]), first=str(H.m.date.min())[:10], unit=round(c, 3), rule=dict(country=A_COUNTRY, apart=APART, shared=SHARED), times=TIMES, sides=out)
    f = OUT / 'cup.json'
    write = lambda: f.write_text(json.dumps(file, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    write()
    r = subprocess.run(['node', str(ROOT / 'scripts' / 'eternal_cups.js'), str(f), str(TIMES)], input=json.dumps(RISE), capture_output=True, text=True, check=True)
    file['chances'] = json.loads(r.stdout)
    write()
    q = file['chances']
    for i in np.argsort([-w for w in q['0']['win']]):
        s = out[i]
        print(f"{s['id']:<22}{s['v']:>7}{s['e']:>7} {s['won']:>3}/{s['played']:<3}{100 * q['0']['win'][i]:>6.1f} {100 * q['0']['lo'][i]:>5.1f}-{100 * q['0']['hi'][i]:<5.1f} mean {100 * q['0']['mean'][i]:<5.1f} rise {100 * q['1']['win'][i]:.1f} {100 * q['2']['win'][i]:.1f}  {', '.join(s['xi'])}")
    picture()
    print({k: q['0'][k] for k in ('upsets', 'favourites', 'favPoints')})


def picture(f=ROOT / 'data' / 'home' / 'eternal.svg'):
    """The home page's picture: 32 sides narrowing to one from both ends, with the winner's way through picked out."""
    out, line, dots = [], [], []
    for side in (0, 1):
        x = lambda r: 70 + 88 * r if not side else 890 - 88 * r
        y = lambda r, i: 45 + 450 * (i + .5) / (16 >> r)
        for r in range(4):
            for i in range(16 >> r):
                on = not side and i == 5 >> r
                m = (x(r) + x(r + 1)) / 2
                path = f'M{x(r)} {y(r, i):.1f}H{m:.0f}V{y(r + 1, i >> 1):.1f}H{x(r + 1)}'
                (line if on else out).append(path)
        for i in range(16):
            dots.append(f'<circle cx="{x(0)}" cy="{y(0, i):.1f}" r="7" fill="{"#ffb27a" if not side and i == 5 else "#8fa6d8"}"/>')
        (line if not side else out).append(f'M{x(4)} 270H480')
    f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs>'
                 f'<rect width="960" height="540" fill="url(#g)"/>\n<path d="{"".join(out)}" fill="none" stroke="#4a5f92" stroke-width="3"/>\n<path d="{"".join(line)}" fill="none" stroke="#ffb27a" stroke-width="6"/>\n'
                 + ''.join(dots) + '\n<circle cx="480" cy="270" r="24" fill="#ffb27a"/></svg>\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
