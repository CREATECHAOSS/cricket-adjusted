"""The Greatest Matches' files for the page, from the chances after every ball. After great_model.py states and around, and great_tests.py:

    python scripts/heavy.py --need 2 scripts/great_build.py       # data/greatest-matches/*.json and data/home/greatest-matches.svg
    python scripts/heavy.py --need 2 scripts/great_build.py new   # what the refresh runs: only matches that aren't on the page yet, and the year's Tests. The rest keep
                                                                  # the chances they were published with, which would all move a hair every week
    python scripts/heavy.py --need 2 scripts/great_build.py tests # by hand, if The Long Game's odds change (last: 29 December 2026): Tests anew, the rest untouched

index.json   one row a match: who, when, which tournament, how much it swung, how lost the winner was, how alive the loser was at the end
<set>.json   a year of a format or a season of a league, loaded when one of its matches is opened: the chances after every ball
Swing is every move of the chances added up, over the average match of its format. Tests are added up over by over, because a
river of 2,000 balls would mostly add up the model's own flicker.
"""
import base64
import json
import sys
import zipfile

import numpy as np
import pandas as pd

import long_game as L
from every_ball import BOWLERS, FILES, FULL_MEMBERS, GROUPS, load, root
from great_model import HERE, OUT, read, steps
from great_nerve import NOT_HIS
from long_page import moves
from tournaments import labeller

DEST = HERE.parent / 'data/greatest-matches'
LEAGUE = dict(IPL='IPL', BBL='Big Bash', PSL='Pakistan Super League', CPL='Caribbean Premier League', NTB='T20 Blast', SMA='Syed Mushtaq Ali Trophy', SAT='SA20', ILT='ILT20',
              MLC='Major League Cricket', BPL='Bangladesh Premier League', LPL='Lanka Premier League')
ROUND = {'final': 'final', 'semi final': 'semi-final', 'quarter final': 'quarter-final'}
pack = lambda *c: base64.b64encode(np.stack([np.clip(np.round(x), 0, 255) for x in c], 1).astype('uint8').tobytes()).decode()


def cards():
    """{(comp, mid): event, stage, season, Super Over winner} from the scorecards."""
    f = OUT / 'cards.json'
    if f.exists():
        return {tuple(k.split('/')): v for k, v in json.loads(f.read_text(encoding='utf-8')).items()}
    out = {}
    for c in ['TEST', 'ODI', *GROUPS['T20']]:
        with zipfile.ZipFile(root() / FILES.get(c, f'leagues/{c.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                if n.endswith('.json'):
                    i = json.loads(z.read(n))['info']
                    if i.get('gender') == 'male' and (c in LEAGUE or set(i['teams']) <= FULL_MEMBERS):
                        e, o = i.get('event', {}), i.get('outcome', {})
                        out[f'{c}/{n[:-5]}'] = dict(date=i['dates'][0], teams=i['teams'], event=e.get('name'), stage=e.get('stage'), season=str(i.get('season', i['dates'][0][:4])),
                                                    over=o.get('eliminator') or o.get('bowl_out'))
    f.write_text(json.dumps(out), encoding='utf-8')
    return cards()


def three(b, gain):
    """The balls that moved it most, biggest first: place in the match, batter, bowler, runs, extras, how out, who was out, the winner's chance before and after."""
    j = np.argsort(-gain, kind='stable')[:3]
    return [[int(b['at'].iloc[i]), b.striker.iloc[i], b.bowler.iloc[i], int(b.runs.iloc[i]), int(b.extras.iloc[i]), b.kind.iloc[i], b.out.iloc[i], round(float(b.was.iloc[i]), 1), round(float(b.now.iloc[i]), 1)] for i in j if gain[i] > 0]


def white(g, C, add, tops, kept=()):
    d, m = read(g)
    d['p'] = pd.read_parquet(OUT / f'{g}_p.parquet').p
    d['up'] = steps(d)
    d['mid'], d['comp'] = m.mid.to_numpy()[d.m], m.comp.to_numpy()[d.m]
    k = ['comp', 'mid', 'inn']
    e = load(g, [*k, 'striker', 'bowler', 'runs', 'extras', 'byes', 'kind', 'out', 'over'])
    d['n'], e['n'] = d.groupby(k).cumcount(), e.groupby(k).cumcount()
    d = d.merge(e, on=[*k, 'n']).sort_values(['m', 'inn', 'n'], kind='stable').reset_index(drop=True)
    assert (d.tot == d.runs + d.extras).all() and len(d) == len(read(g)[0])
    d = d[~d.m.isin(np.flatnonzero((m.comp + '-' + m.mid).isin(list(kept))))]              # those stay as published, and have no chances after great_model.py new
    assert d.p.notna().all()
    d['at'] = d.groupby('m').cumcount()
    code = d.tot.clip(upper=15) | d.wkt * 16 | d.fair * 32
    base = d.up.abs().groupby(d.m).sum()
    for i, x in d.groupby('m', sort=False):
        r = m.loc[i]
        c = C[r.comp, r.mid]
        won = {1.: 1, 0.: 0}.get(r.won2, 2)
        if won == 2:
            text = 'Tied' + (f"; {c['over']} won the tie-break" if c['over'] else '')
        elif won:
            text = f'{r.bat2} won by {10 - r.w2} wicket{"s" * int(r.w2 != 9)}'
        else:
            text = f'{r.bat} won by {r.s - r.s2} run{"s" * int(r.s - r.s2 != 1)}'
        p, up = 100 * x.p.to_numpy(float), x.up.to_numpy()
        side = 1 if won else -1                                              # a tie is told from the chasers' end
        mine = p if won else 100 - p
        x = x.assign(was=mine, now=mine + side * up)
        gain = np.abs(up) if won == 2 else side * up
        last = p[-1] if won == 0 else 100 - p[-1] if won == 1 else 50.
        rec = dict(n=[int((x.inn == 0).sum()), int((x.inn == 1).sum())], o=pack(250 - 2.5 * p, code.loc[x.index]), big=three(x, gain))
        add(g, r.comp, r.mid, r.date, r.bat, r.bat2, won, text, r.venue, c, base[i], min(mine) if won != 2 else min(p.min(), 100 - p.max()), last, np.abs(up).max(), rec)
        bat = (x.byes == 0) & ~((x.kind == 'run out') & (x.out != x.striker))
        ball = (x.byes == 0) & ~x.kind.isin(NOT_HIS)
        s = np.where(x.inn == 1, 1, -1) * up
        for who, v, ok in (('bat', s, bat), ('bowl', -s, ball)):
            v = np.where(ok, v, 0)
            j = int(v.argmax())
            o = x.iloc[j]
            c0 = o.p * 100 if (o.inn == 1) == (who == 'bat') else 100 - o.p * 100
            tops[who].append([float(v[j]), g, f'{r.comp}-{r.mid}', o.striker if who == 'bat' else o.bowler, o.bowler if who == 'bat' else o.striker, int(o.runs), o.kind, round(float(c0), 1), round(float(c0 + v[j]), 1), int(o['at'])])


def tests(C, add, tops):
    t = pd.read_parquet(OUT / 'TEST_p.parquet')
    t['up'], bats, bowls = moves(t)
    said = {(a, frozenset((b, c))): r for a, b, c, r in L.results()[['date', 't1', 't2', 'result']].itertuples(index=False)}
    m = pd.read_parquet(L.OUT / 'matches.parquet').set_index('mid')
    need = 1 - t['lead']
    t['point'] = (t.n == 0) | ((t.inn == 3) & (need <= 100))                # every over, and every ball once 100 or fewer are wanted
    t['tot'], t['wk'] = t.runs + t.extras, t.kind.ne('').astype(int)
    for mid, x in t.groupby('mid', sort=False):
        f = m.loc[mid]
        x = x.reset_index(drop=True)
        i = x.point.cumsum() - 1
        v = x[x.point]
        won = {0: 0, 2: 1}.get(int(x.end.iloc[0]), 2)
        worth = 100 * (x.a + x.d / 2).to_numpy()
        over = 100 * (x.a + x.d / 2)[x.n == 0].to_numpy()
        swing = np.abs(np.diff(np.r_[over, (100, 50, 0)[int(x.end.iloc[0])]])).sum()
        up = np.where(x.side == 0, 1, -1) * x.up.to_numpy()                 # towards the side batting first
        a, b, d = (100 * x[c].to_numpy() for c in 'abd')
        side = -1 if won == 1 else 1
        mine = worth if side == 1 else 100 - worth
        x = x.assign(at=i, was=mine, now=mine + side * up)
        text = said[f.date, frozenset((f['first'], f.other))].replace('Match drawn', 'Drawn')
        tied = 'tie' in text.lower()
        low = min(a) if won == 0 else min(b) if won == 1 else 100 - max(a.max(), b.max())
        last = b[-1] + d[-1] if won == 0 else a[-1] + d[-1] if won == 1 else max(a[-1], b[-1])
        inns = [[int(q.side.iloc[0]), int(q.point.sum())] for _, q in x.groupby('inn')]
        rec = dict(n=[k for _, k in inns], s=[k for k, _ in inns], o=pack(250 * v.a, 250 * v.d, x.tot.groupby(i).sum(), x.wk.groupby(i).sum() | (v.n == 0).astype(int).to_numpy() * 16),
                   big=three(x, np.abs(up) if won == 2 else side * up))
        add('TEST', 'TEST', mid, f.date, f['first'], f.other, won, 'Tied' if tied else text, f.venue, C.get(('TEST', mid), {}), swing, low, last, np.abs(up).max(), rec)
        s = x.up.to_numpy()
        for who, z, ok in (('bat', s, bats.loc[t.mid == mid].to_numpy()), ('bowl', -s, bowls.loc[t.mid == mid].to_numpy())):
            z = np.where(ok, z, 0)
            j = int(z.argmax())
            o = x.iloc[j]
            me = worth[j] if (o.side == 0) == (who == 'bat') else 100 - worth[j]
            tops[who].append([float(z[j]), 'TEST', f'TEST-{mid}', o.striker if who == 'bat' else o.bowler, o.bowler if who == 'bat' else o.striker, int(o.runs), o.kind, round(float(me), 1), round(float(me + z[j]), 1), int(o['at'])])


def old():
    """Tests with a scorecard only: the closest finishes, by the result alone."""
    r = L.results()
    have = set(pd.read_parquet(L.OUT / 'matches.parquet')[['date', 'first', 'other']].apply(lambda x: (x.iloc[0], frozenset(x.iloc[1:])), axis=1))
    out = []
    for d, a, b, ground, text, tie in r[['date', 't1', 't2', 'ground', 'result', 'tie']].itertuples(index=False):
        if (d, frozenset((a, b))) in have:
            continue
        w = str(text).split()
        by = (0, 0) if tie else (int(w[-2]), 1) if w[-1].startswith('run') and 'innings' not in w and int(w[-2]) <= 12 else (int(w[-2]) * 6, 2) if w[-1].startswith('wicket') and int(w[-2]) == 1 else None
        if by:
            out.append([by, d, a, b, ground, 'Tied' if tie else text])
    return [x[1:] for x in sorted(out, key=lambda x: (x[0], x[1]))]


def picture(rec):
    """data/home/greatest-matches.svg: the 2019 World Cup final, England's chance after every ball."""
    q = np.frombuffer(base64.b64decode(rec['o']), 'uint8').reshape(-1, 2)[:, 0] / 2.5
    y = np.r_[100 - q, 50.]
    X, Y = 90 + 780 * np.arange(len(y)) / (len(y) - 1), 450 - 3.9 * y
    line = ' '.join(f'{a:.0f},{b:.0f}' for a, b in zip(X, Y))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>'
           f'<polygon points="90,450 {line} 870,450" fill="#ffc24b" opacity=".2"/><path d="M90 255H870" stroke="#33446e" stroke-width="2" stroke-dasharray="6 8"/><path d="M{X[rec["n"][0]]:.0f} 60V450" stroke="#33446e" stroke-width="2"/>'
           f'<polyline points="{line}" fill="none" stroke="#ffc24b" stroke-width="5" stroke-linejoin="round"/><circle cx="870" cy="255" r="11" fill="#fff"/>'
           '<text x="90" y="44" font-size="28" fill="#b9c6e4">England’s chance, World Cup final 2019</text><text x="90" y="500" font-size="28" fill="#b9c6e4">New Zealand bat</text><text x="870" y="500" font-size="28" fill="#b9c6e4" text-anchor="end">England bat</text></svg>\n')
    (HERE.parent / 'data/home/greatest-matches.svg').write_text(svg, encoding='utf-8', newline='\n')


def published():
    """What the page has now: its index, {match: row} and {set: {match: chances}}."""
    old = json.loads((DEST / 'index.json').read_text(encoding='utf-8'))
    return old, {r[1]: r for r in old['rows']}, {f.stem: json.loads(f.read_text(encoding='utf-8')) for f in DEST.glob('*-*.json')}


def main(only=''):
    DEST.mkdir(exist_ok=True)
    was, kept, had = published() if only else ({}, {}, {})
    if only == 'tests':
        kept = {k: r for k, r in kept.items() if r[0] != 'TEST'}
    elif only:                                    # The Long Game makes the year's Tests again when a new one is in, so take its odds for them
        redone = set('TEST-' + pd.read_parquet(OUT / 'TEST_p.parquet', columns=['mid']).mid.astype(str))
        kept = {k: r for k, r in kept.items() if k not in redone}
    seen = set(kept) if only == 'tests' else set()
    for f in DEST.glob('*.json'):
        f.stem in ('nerve', 'test') or f.unlink()
    C, sets, rows, tops = cards(), {}, [], dict(bat=[], bowl=[])
    seen |= {k for k in kept if tuple(k.split('-', 1)) in C}
    label = labeller([('T20I' if k[0] == 'T20I' else k[0], v['date'], *v['teams'], v['event'], v['stage']) for k, v in C.items() if k[0] in ('TEST', 'ODI', 'T20I')])
    names = was.get('names') or dict(team=[], ground=[], event=[], round=['', 'final', 'semi-final', 'quarter-final'])
    where = {k: {n: i for i, n in enumerate(v)} for k, v in names.items()}

    def code(k, n):
        if n not in where[k]:
            where[k][n] = len(names[k])
            names[k].append(n)
        return where[k][n]

    def add(g, comp, mid, date, a, b, won, text, venue, c, swing, low, last, big, rec):
        if f'{comp}-{mid}' in kept:
            seen.add(f'{comp}-{mid}')
            return
        if comp in LEAGUE:
            event, stage = f"{LEAGUE[comp]} {c['season'].replace('/', '–')}", ROUND.get((c.get('stage') or '').lower(), '')
        else:
            event, stage = label(comp, date, a, b)
        sets.setdefault(f'{comp}-{date[:4]}', {})[mid] = rec
        rows.append([g, f'{comp}-{mid}', date, code('team', a), code('team', b), won, text, code('ground', venue.split(',')[0]), code('event', event) if event else -1,
                     code('round', stage or ''), float(swing), round(10 * float(low)), round(10 * float(last)), round(float(big))])

    tests(C, add, tops)
    for g in ('ODI', 'T20') if only != 'tests' else ():
        white(g, C, add, tops, kept)
        print(g, len(rows), flush=True)
    usual = {**{g: float(np.mean([r[10] for r in rows if r[0] == g])) for g in GROUPS if any(r[0] == g for r in rows)}, **{g: v for g, v in was.get('usual', {}).items() if only != 'tests' or g != 'TEST'}}
    print(len(rows), 'new matches,', len(seen), 'kept,', len(kept) - len(seen), 'gone from the files', flush=True)
    for r in rows:
        r[10] = round(100 * r[10] / usual[r[0]])
        for i, side in ((0, names['team'][r[3]]), (1, names['team'][r[4]])):                # results are told without the name: it's a side of the row
            r[6] = r[6].replace(f'{side} won', f'{i} won', 1) if r[6].startswith(side + ' won') else r[6]
    rows += [r for k, r in kept.items() if k in seen]
    for k, v in had.items():
        stay = {m: x for m, x in v.items() if f'{k.rsplit("-", 1)[0]}-{m}' in seen}
        if stay:
            sets[k] = {**stay, **sets.get(k, {})}
    rows.sort(key=lambda r: (-r[10], r[1]))
    tops = {k: [x for x in v if x[2] not in kept] + [x for x in was.get('balls', {}).get(k, []) if x[2] in kept and x[2] in seen] for k, v in tops.items()}
    top = {k: [[round(x[0], 1), *x[1:]] for g in GROUPS for x in sorted((x for x in v if x[1] == g), key=lambda x: -x[0])[:25]] for k, v in tops.items()}
    dump = lambda f, d: (DEST / f'{f}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    if not only and (OUT / 'test_second.json').exists():                                  # after the tests. Any other run leaves what they found as published
        test = dict(second=json.loads((OUT / 'test_second.json').read_text()), first=json.loads((OUT / 'test_final.json').read_text()), practice=json.loads((OUT / 'test_practice.json').read_text()))
        dump('test', test)
    dump('index', dict(last=max(r[2] for r in rows), usual={k: round(v) for k, v in usual.items()}, names=names, rows=rows, balls=top, old=old(), rain=was['rain'] if only == 'tests' else {k: int((OUT / f'{k}_on_file.txt').read_text()) for k in ('ODI', 'T20')}))
    for k, v in sets.items():
        dump(k, v)
    picture(sets['ODI-2019']['1144530'])
    size = sum(f.stat().st_size for f in DEST.glob('*.json'))
    print(len(rows), 'matches;', len(sets), 'files;', round(size / 1e6, 1), 'MB; largest', max((f.stat().st_size // 1024, f.name) for f in DEST.glob('*.json')))


if __name__ == '__main__':
    main(*sys.argv[1:])
