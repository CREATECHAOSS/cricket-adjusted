"""Ask Cricket's tables: every ball on file, packed to about a character each, so the page can count anything in the reader's browser.

    python scripts/heavy.py --need 2 scripts/ask_data.py            # data/ask/*.json; about three minutes. Needs .refresh/selectors (selectors_data.py)
    python scripts/heavy.py --need 2 scripts/ask_data.py IPL BBL    # just these

balls-<COMP>.json  Tests since December 2001, ODIs since 2002, T20Is since 2005 (every national side, not only the full members) and 11 leagues.
cards-TEST.json    the scorecards: who made what in each innings since 1877; cards-ODI.json since 1971.
who.json           every man: name, short name, address in The Player File, side, kind of bowling, matches.

HOW A BALL IS PACKED. `b` holds one character a ball, a row of the file's own `codes` table: [runs off the bat, wides, no-balls, byes and leg-byes,
how out, who (1 the other batter)]. Nothing says who faced it: the reader follows the runs, the wickets and the ends of overs, and `fix` lists the
balls where that would go wrong (batters who crossed on a catch, a miscounted over). pack() reads its own work back and stops if one ball differs.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hist_odi  # noqa: E402
import hist_tests  # noqa: E402
from cricsheet_io import FULL_MEMBERS, link_by_name, matches, who_is_who  # noqa: E402
from every_ball import FILES, LEAGUES, root  # noqa: E402
from grounds_data import names as ground_names, place  # noqa: E402
from tournaments import labeller  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'ask'
COMPS = ['TEST', 'ODI', 'T20I', 'IPL', *LEAGUES]
HOW = ['', 'bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'run out', 'other', 'left']      # 1-5 are the bowler's; 8: retired hurt, off the field but not out
KIND = {'caught and bowled': 'caught', 'retired hurt': 'left', 'retired not out': 'left'}
STAGE = ['', 'final', 'semi-final', 'quarter-final', 'play-off']
WORLD_CUPS = {'World Cup 1975': ('1975-06-07', '1975-06-21', []), 'World Cup 1979': ('1979-06-09', '1979-06-23', []), 'World Cup 1983': ('1983-06-09', '1983-06-25', []), 'World Cup 1987': ('1987-10-08', '1987-11-08', [])}
CHARS = [chr(c) for c in [*range(35, 92), *range(93, 127), *range(161, 173), *range(174, 700)]]                # all but " and backslash
RENAMED = {'Royal Challengers Bangalore': 'Royal Challengers Bengaluru', 'Delhi Daredevils': 'Delhi Capitals', 'Kings XI Punjab': 'Punjab Kings', 'Rising Pune Supergiants': 'Rising Pune Supergiant'}
write = lambda name, d: (OUT / f'{name}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8', newline='\n')


def kind_of(style):
    """1 right-arm pace, 2 left-arm pace, 3 off spin, 4 leg spin, 5 left-arm orthodox, 6 left-arm wrist spin, 0 not on file or two kinds."""
    s = str(style).lower().replace('-', ' ')
    if ',' in s or s == 'nan' or 'bowler' in s:
        return 4 if 'legbreak' in s and 'offbreak' not in s and 'arm m' not in s and 'arm f' not in s and ',' not in s else 0
    if 'legbreak' in s:
        return 4
    if 'offbreak' in s or s == 'right arm slow':
        return 3
    left = 'left' in s
    if left and 'wrist' in s:
        return 6
    if left and ('orthodox' in s or 'slow' in s):
        return 5
    return (2 if left else 1) if 'medium' in s or 'fast' in s else 0


def every_match(path, supplemental=True):
    """Cricsheet's matches, then the Afghanistan ones it withholds, from the frozen copies, unless the archive now has them (a day's slip allowed)."""
    have = set()
    for stem, d in matches(path, supplemental=False):
        t = frozenset(d['info']['teams'])
        have |= {(t, str(np.datetime64(d['info']['dates'][0]) + k)) for k in (-1, 0, 1)}
        yield stem, d
    twin = ROOT / 'data/baselines/supplemental' / Path(path).name
    if twin.exists():
        for stem, d in matches(twin, supplemental=False):
            if (frozenset(d['info']['teams']), d['info']['dates'][0]) not in have:
                yield stem, d


hist_odi.cricsheet_matches = hist_tests.cricsheet_matches = every_match


def joined():
    """{Cricsheet id: ours}, joined as hist_odi.py does. The Selectors' tables lack the men in every_match()'s Afghanistan matches."""
    out = {}
    for H, old, new in ((hist_tests, 'kaggle_tests.zip', 'tests_json.zip'), (hist_odi, 'kaggle_odis.zip', 'odis_json.zip')):
        k, c = H.load_kaggle(ROOT / 'data/baselines' / old), H.load_cricsheet(root() / new)
        pairs = H.pair_matches(k[0], c[0])
        pairs = pairs[0] if isinstance(pairs, tuple) else pairs
        link = H.link_ids(pairs, *k[1:3], *c[1:3])[0]
        days = {key: day for x in (k[0], c[0]) for key, day in zip(x.key, x.date)}
        out.update({**link, **link_by_name(link, k[1:3], c[1:3], *(x[4 if H is hist_tests else 3] for x in (k, c)), pairs, days)})
    return {c.removeprefix('c:'): k for c, k in out.items()}


class Who:
    """Everybody, by the site's own ids."""
    def __init__(self):
        P = pd.read_parquet(ROOT / '.refresh/selectors/people.parquet')
        self.tie = {c: p for c, p in zip(P.cs, P.pid) if isinstance(c, str)}
        self.tie = {**joined(), **self.tie, **who_is_who()['scorecards']}
        self.name = dict(zip(P.pid, P.name))
        cs = dict(zip(P.pid, P.cs))
        P = P.set_index('pid')
        S = pd.read_csv(ROOT / 'data/bowler_styles.csv')
        style = dict(zip(S.cricsheet_id, S.source_style))
        self.kind = {p: kind_of(style.get(c)) for p, c in cs.items()}
        for c, p in who_is_who()['scorecards'].items():                  # joined by hand, so The Selectors has no style for them
            self.kind[p] = self.kind.get(p) or kind_of(style.get(c)) or kind_of(P.bowls.get(p))
        self.style, self.also = style, {}
        self.at, self.n, self.side, self.balls = {}, Counter(), defaultdict(Counter), defaultdict(lambda: [0, 0])      # balls: faced, bowled

    def of(self, cid, name):
        """Our id for a Cricsheet man."""
        p = self.tie.get(cid, 'c:' + cid)
        if cid in who_is_who()['scorecards']:
            self.also[p] = name
        if p not in self.name or not isinstance(self.name[p], str):
            self.name[p] = name
        if p not in self.kind:
            self.kind[p] = kind_of(self.style.get(cid))
        return p

    def index(self, p):
        return self.at.setdefault(p, len(self.at))


def follow(codes, a, b, nxt, code, legal_end):
    """Who faces the next ball. a facing, b the other, nxt the next man to come in."""
    runs, wd, nb, byes, how, who = codes[code]
    ran = (runs if runs in (1, 3, 5) else 0) + byes + max(wd - 1, 0)
    if how:
        if who:
            b = nxt
        else:
            a = nxt
        nxt += 1
    if ran % 2:
        a, b = b, a
    if legal_end:
        a, b = b, a
    return a, b, nxt


def pack(comp, who):
    look, about = ground_names()
    codes, at, men, teams, grounds, events = [], {}, {}, {}, {}, {}
    meta, inns, text, fix, ends, overs, arrive, ids, seen, notes = [], [], [], [], [], [], [], [], set(), Counter()
    src = root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')
    ix = lambda d, k: d.setdefault(k, len(d))
    total = 0
    games = []
    for stem, d in every_match(src):
        i = d['info']
        if i.get('gender') != 'male' or len(i['teams']) != 2 or comp == 'TEST' and i.get('match_type') != 'Test' or comp == 'ODI' and i.get('match_type') != 'ODI' or stem in seen:
            continue
        seen.add(stem)
        games.append((i['dates'][0], stem, d))
    games.sort(key=lambda g: g[:2])
    label = labeller([(comp, g[0], *g[2]['info']['teams'], (g[2]['info'].get('event') or {}).get('name'), (g[2]['info'].get('event') or {}).get('stage')) for g in games]) if comp in ('TEST', 'ODI', 'T20I') else None
    for g, (date, stem, d) in enumerate(games):
        games[g] = None
        i = d['info']
        t = i['teams']
        reg = i.get('registry', {}).get('people', {})
        known = {}

        def man(n):
            if n not in known:
                known[n] = who.index(who.of(reg.get(n, n), n))
            return ix(men, known[n])
        o = i.get('outcome', {})
        won = t.index(o['winner']) if o.get('winner') in t else t.index(o['eliminator']) if o.get('eliminator') in t else 2 if o.get('result') == 'tie' or o.get('eliminator') else 3 if o.get('result') == 'draw' else 4
        if 'eliminator' in o:
            won = 2                                                      # a tie, whoever won the super over
        ev, st = label(comp, date, *t) if label else (None, None)
        stage = (i.get('event') or {}).get('stage')
        if not label:
            st = {'final': 'final'}.get(str(stage).lower(), 'play-off' if stage and any(w in str(stage).lower() for w in ('qualif', 'elimin', 'semi', 'quarter', 'play', 'knock', 'challenger')) else None)
        ev = ev and ev.rsplit(' ', 1)[0]
        gid = place(i.get('venue') or '', i.get('city') or '', comp, look, about)
        for p in {p for x in t for p in i.get('players', {}).get(x, [])}:
            q = who.of(reg.get(p, p), p)
            who.n[q] += 1
        for x in t:
            for p in i.get('players', {}).get(x, []):
                who.side[who.of(reg.get(p, p), p)][x if comp in ('TEST', 'ODI', 'T20I') else ''] += 1
        num = len(meta)
        meta.append([date.replace('-', ''), *(ix(teams, RENAMED.get(x, x)) for x in t), ix(grounds, gid), won, 0 if not ev else 1 + ix(events, ev), STAGE.index({'third-place play-off': 'play-off'}.get(st or '', st or '')),
                     int('method' in o or any((x.get('target') or {}).get('overs', 999) < (i.get('overs') or 0) for x in d.get('innings', []))), stem])
        n_inn = -1
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            n_inn += 1
            order, out_wk, balls, bowl = {}, 0, 0, []
            state = None
            prev_over_end = False
            nxt = 2
            pen = sum((inn.get('penalty_runs') or {}).values())
            for v in inn.get('overs', []):
                legal = 0
                bowler = man(v['deliveries'][0]['bowler'])
                overs_at = len(overs)
                overs.append(bowler)
                L = v['deliveries']
                for q, x in enumerate(L):
                    s, ns = order.setdefault(man(x['batter']), len(order)), order.setdefault(man(x['non_striker']), len(order))
                    bw = man(x['bowler'])
                    who.balls[known[x['batter']]][0] += 1
                    who.balls[known[x['bowler']]][1] += 1
                    if state is None:
                        state = (0, 1)
                    if (s, ns) != tuple(state[:2]):
                        fix.append([total, s, ns])
                        notes['fixed'] += 1
                    e, r = x.get('extras', {}), x['runs']
                    pen += e.get('penalty', 0)
                    W = x.get('wickets', [])
                    W = sorted(W, key=lambda w: w['kind'] in ('retired hurt', 'retired not out'))
                    how = who_out = 0
                    if W:
                        w = W[0]
                        k = KIND.get(w['kind'], w['kind'])
                        how = HOW.index(k) if k in HOW else 7
                        o_man = man(w['player_out'])
                        who_out = int(o_man != man(x['batter']))
                        if who_out and o_man != man(x['non_striker']):
                            notes['somebody else out'] += 1
                        out_wk += how != 8
                        notes['two out'] += len(W) > 1
                    key = (r['batter'], e.get('wides', 0), e.get('noballs', 0), e.get('byes', 0) + e.get('legbyes', 0), how, who_out)
                    if r['batter'] == 4 and r.get('non_boundary'):
                        key = (4.5, *key[1:])                            # all run
                    if key not in at:
                        at[key] = len(codes)
                        codes.append(key)
                    text.append(at[key])
                    if bw != bowler:
                        ends.append([total, bw])                         # another man finished the over
                        bowler = bw
                    legal += not ('wides' in e or 'noballs' in e)
                    last = q == len(L) - 1
                    if last != (legal == 6 and not ('wides' in e or 'noballs' in e)):
                        ends.append([total, -1])                         # the over ends here though it isn't six balls, or goes on though it is
                    nxt = max(len(order), 2)
                    a, b, _ = follow(codes, s, ns, nxt, at[key], last)
                    state = (a, b)
                    total += 1
                    balls += 1
            arrive.append(list(order))
            tgt = inn.get('target', {})
            size = i.get('overs') or 0
            cut = tgt.get('overs') or size
            done = int(out_wk >= 10 or bool(inn.get('declared')) * 2 or bool(size and len(inn.get('overs', [])) >= cut) * 3 or bool(inn.get('forfeited')) * 4)
            if out_wk < 10:
                done = 2 if inn.get('declared') else 3 if size and len(inn.get('overs', [])) >= cut else 4 if inn.get('forfeited') else 1 if inn.get('absent_hurt') and out_wk + len(inn['absent_hurt']) >= 10 else 0
            inns.append([num, n_inn, t.index(inn['team']), balls, done, pen])
    # most used codes first, so they get the plainest characters
    rank = [c for c, _ in Counter(text).most_common()]
    new = {c: k for k, c in enumerate(rank)}
    assert len(codes) <= len(CHARS), len(codes)
    gap = lambda L: [[x[0] - (L[k - 1][0] if k else 0), *x[1:]] for k, x in enumerate(L)]
    flat = lambda L: [v for x in gap(L) for v in x]
    order = sorted(men, key=men.get)
    D = dict(comp=comp, first=meta[0][0], last=meta[-1][0], men=order, teams=list(teams), grounds=[[g, *about[g]] for g in grounds], events=list(events), stages=STAGE, how=HOW,
             codes=[codes[c] for c in rank], chars=''.join(CHARS[:len(codes)]), b=''.join(CHARS[new[c]] for c in text), fix=flat(fix), ends=flat(ends), overs=overs,
             games={k: [m[j] for m in meta] for j, k in enumerate(('day', 'a', 'b', 'ground', 'won', 'event', 'stage', 'cut', 'id'))},
             inns={k: [r[j] for r in inns] for j, k in enumerate(('game', 'n', 'side', 'balls', 'done', 'extra'))}, came=arrive)
    print(f'{comp:5} {len(meta):5} matches {total:8} balls {len(men):5} men {len(codes)} codes {dict(notes)}', flush=True)
    return D


def cards(fmt, who):
    """Every innings on a scorecard: the old archive, then Cricsheet's matches after it ends."""
    H, file, zipped = (hist_tests, 'kaggle_tests.zip', 'tests_json.zip') if fmt == 'TEST' else (hist_odi, 'kaggle_odis.zip', 'odis_json.zip')
    k, c = H.load_kaggle(ROOT / 'data/baselines' / file), H.load_cricsheet(root() / zipped)
    km, kb, kw, kn = k[0], k[1], k[2], k[4] if fmt == 'TEST' else k[3]
    cm, cb, cw, cn = c[0], c[1], c[2], c[4] if fmt == 'TEST' else c[3]
    pairs = H.pair_matches(km, cm)
    pairs = pairs[0] if isinstance(pairs, tuple) else pairs
    new = cm[((cm.test_no > km.test_no.max()) if fmt == 'TEST' else (cm.date > km.date.max())) & ~cm.key.isin(pairs)]
    keep = set(new.key)
    own = lambda d: d[d.mk.isin(keep)].assign(pid=lambda x: x.pid.map(lambda p: who.of(p.removeprefix('c:'), cn.get(p, p)) if p.startswith('c:') else p))
    look, about = ground_names()
    import zipfile
    with zipfile.ZipFile(ROOT / 'data/baselines' / file) as z:
        M = pd.read_csv(z.open(next(n for n in z.namelist() if 'Matches' in n)))
    alias = hist_odi.TEAM_ALIAS
    M['key'] = 'k:' + M['Match ID'].astype(int).astype(str)
    tot = {}
    for r in M.to_dict('records'):
        for s in (1, 2):
            for n in (1, 2):
                v = r.get(f'Innings{n} Team{s} Runs Scored') if fmt == 'TEST' else r.get(f'Team{s} Runs Scored') if n == 1 else None
                if v == v and v is not None:
                    tot[r['key'], alias.get(r[f'Team{s} Name'], r[f'Team{s} Name']), n] = int(v)
    ev = pd.read_parquet(ROOT / '.refresh/selectors/events.parquet')
    ev = ev[ev.fmt == fmt]
    label = labeller([tuple(None if v != v else v for v in r) for r in ev.itertuples(index=False, name=None)])
    m = pd.concat([km, new], ignore_index=True).sort_values(['date', 'key'], kind='stable').reset_index(drop=True)
    teams, grounds, events, men = {}, {}, {}, {}
    ix = lambda d, k: d.setdefault(k, len(d))
    at, rows, first = {}, [], {}
    for r in m.itertuples():
        at[r.key] = len(rows)
        old = next((w for w, (a, b, _) in WORLD_CUPS.items() if fmt == 'ODI' and a <= r.date <= b), None)
        e, st = (old, 'final' if r.date == WORLD_CUPS[old][1] else None) if old else label(fmt, r.date, r.t1, r.t2)
        text = r.result or ''
        if text.startswith('{'):
            o = json.loads(text)
            text = f"{o['winner']} won by " + ' '.join(f'{v} {k}' for k, v in o.get('by', {}).items()) if 'winner' in o else o.get('result', '')
        low = text.lower()
        won = next((s for s, t in enumerate((r.t1, r.t2)) if low.startswith((t.lower() + ' won', next((a for a, b in alias.items() if b == t), t).lower() + ' won'))), 2 if 'tie' in low else 3 if 'draw' in low else 4)
        gid = place(r.ground, getattr(r, 'city', '') or '', fmt, look, about)
        if not about[gid][2] and r.country:
            about[gid] = (*about[gid][:2], r.country)
        rows.append([r.date.replace('-', ''), ix(teams, r.t1), ix(teams, r.t2), ix(grounds, gid), won, 0 if not e else 1 + ix(events, e.rsplit(' ', 1)[0]), STAGE.index({'third-place play-off': 'play-off'}.get(st or '', st or ''))])
        # who batted first, in a one-day match: the winner if by runs, the other if by wickets
        first[r.key] = (won if 'run' in low else 1 - won if 'wicket' in low else -1) if fmt == 'ODI' and won < 2 else -1
    bat, bowl = pd.concat([kb, own(cb)], ignore_index=True), pd.concat([kw, own(cw)], ignore_index=True)
    for p in {*bat.pid, *bowl.pid}:
        if p not in who.name or not isinstance(who.name[p], str):
            who.name[p] = kn.get(p, p)
    side = {(r.key, t): s for r in m.itertuples() for s, t in enumerate((r.t1, r.t2))}

    def table(d, cols, batting):
        d = d[d.mk.isin(at) & ~d.pid.str.contains('Unknown')].copy()
        d['g'], d['s'] = d.mk.map(at), [side[k, t] for k, t in zip(d.mk, d.team)]
        if fmt == 'ODI':
            f = d.mk.map(first)
            d['inn'] = np.where(f < 0, 0, np.where((d.s == f) == batting, 1, 2))
        d['w'] = d.pid.map(lambda p: ix(men, who.index(p)))
        d['row'] = np.arange(len(d))
        d = d.sort_values(['g', 'inn', 's', 'row'] if fmt == 'TEST' else ['g', 's', 'row'])
        return {k: d[c].fillna(-1).astype(int).tolist() for k, c in dict(g='g', n='inn', s='s', w='w', **cols).items()}
    B = table(bat, dict(r='runs', f='balls', o='outs', **({} if fmt == 'TEST' else dict(four='f4', six='f6'))), True)
    W = table(bowl, dict(l='balls', c='conc', k='wkts'), False)
    who_played = pd.concat([bat[['mk', 'pid', 'team']], bowl[['mk', 'pid', 'team']]]).drop_duplicates(['mk', 'pid'])
    old = who_played[who_played.mk.str.startswith('k:') & (who_played.mk.map(dict(zip(m.key, m.date))) < ('2001-12-19' if fmt == 'TEST' else '2002-06-27'))]
    for p, t in zip(old.pid, old.team):
        who.n[p] += 1
        who.side[p][t] += 1
    for d, k, c in ((bat, 0, 'balls'), (bowl, 1, 'balls')):
        for p, n in d[d.mk.isin(set(m.key[m.date < ('2001-12-19' if fmt == 'TEST' else '2002-06-27')]))].groupby('pid')[c].sum().items():
            who.balls[who.index(p)][k] += int(n)
    # what each side made: [match, side, innings of the match (0 if not known), runs, wickets, 1 if it was finished]
    outs = bat.groupby(['mk', 'team'] + (['inn'] if fmt == 'TEST' else [])).outs.sum().to_dict()
    totals = []
    for (k, t), g in (bat.groupby(['mk', 'team']) if fmt == 'TEST' else []):
        for n, inn in enumerate(sorted(g.inn.unique()), 1):
            if (k, t, n) in tot:
                totals.append([at[k], side[k, t], int(inn), tot[k, t, n], int(outs[k, t, inn])])
    if fmt == 'ODI':
        for (k, t, _), v in tot.items():
            if k in at and (k, t) in side:
                f = first.get(k, -1)
                totals.append([at[k], side[k, t], 0 if f < 0 else 1 if side[k, t] == f else 2, v, int(outs.get((k, t), 0))])
    for stem, d in every_match(root() / zipped):
        k = 'c:' + stem
        if k in keep and k in at:
            for n, x in enumerate([x for x in d.get('innings', []) if not x.get('super_over')], 1):
                made = sum(b['runs']['total'] for v in x.get('overs', []) for b in v['deliveries']) + sum((x.get('penalty_runs') or {}).values())
                down = sum(w['kind'] not in ('retired hurt', 'retired not out') for v in x.get('overs', []) for b in v['deliveries'] for w in b.get('wickets', []))
                totals.append([at[k], side[k, x['team']], n, made, down])
                if n == 1:
                    first[k] = side[k, x['team']]
    order = sorted(men, key=men.get)
    top = dict(comp=fmt, first=rows[0][0], last=rows[-1][0], teams=list(teams), grounds=[[g, *about[g]] for g in grounds], events=list(events), stages=STAGE,
               games={k: [x[j] for x in rows] for j, k in enumerate(('day', 'a', 'b', 'ground', 'won', 'event', 'stage'))}, totals=[v for t in sorted(totals) for v in t])
    top['games']['first'] = [first.get(k, -1) for k in m.key]
    print(fmt, 'cards', len(rows), 'matches', len(B['g']), 'innings with the bat', len(W['g']), 'with the ball', len(totals), 'totals', dict(Counter(x[4] for x in rows)), flush=True)
    return top, dict(men=order, rows=B), dict(men=order, rows=W)


def everyone(who):
    """who.json: [name, short name or 0, address in The Player File or 0, side, kind of bowling, matches on file, 1 if he bats more than he bowls, 2 if he bowls more, 3 much of both]"""
    files = {}
    for f in (ROOT / 'data/player').glob('??.json'):
        for slug, r in json.loads(f.read_text(encoding='utf-8')).items():
            files[r['id']] = (r['n'], slug)
    files = {**{k: files[f'c:{c}'] for c, k in who_is_who()['scorecards'].items() if f'c:{c}' in files}, **files}
    rows = []
    for p in sorted(who.at, key=who.at.get):
        side = next((s for s, _ in who.side[p].most_common() if s), '')
        short = who.name[p].removesuffix(f' ({side})')
        full, slug = files.get(p, (short, 0))
        short = who.also.get(p, short) if short == full else short
        a, b = who.balls[who.at[p]]
        rows.append([full, short if short != full else 0, slug, side, who.kind.get(p, 0), who.n[p], 3 if min(a, b) > .5 * max(a, b) else 1 if a > b else 2])
    return rows


def words(seen):
    """words.json: the grounds and sides the reader of questions knows, the busiest first, and where each kind of data starts and ends."""
    grounds, sides = {}, defaultdict(Counter)
    for f, d in seen:
        for g in d['games']['ground']:
            i = d['grounds'][g]
            grounds.setdefault(i[0], [i[0], *i[1:4], 0])[4] += 1
        for t in (*d['games']['a'], *d['games']['b']):
            sides[f][d['teams'][t]] += 1
    span = {}
    for f, d in seen:
        span['balls' if 'b' in d else 'cards'] = {**span.get('balls' if 'b' in d else 'cards', {}), f: [d['first'], d['last'], len(d['games']['day'])]}
    return dict(grounds=sorted(grounds.values(), key=lambda g: (-g[4], g[0])), sides={f: [t for t, _ in c.most_common()] for f, c in sides.items()}, span=span, balls=sum(len(d['b']) for _, d in seen if 'b' in d))


def main():
    OUT.mkdir(exist_ok=True)
    who = Who()
    seen = []
    pick = [c for c in sys.argv[1:] if c in COMPS] or COMPS
    for c in pick:
        D = pack(c, who)
        write(f'balls-{c}', D)
        seen.append((c, D))
    for f in ('TEST', 'ODI'):
        if f in pick:
            top, bat, bowl = cards(f, who)
            write(f'cards-{f}', top), write(f'cards-{f}-bat', bat), write(f'cards-{f}-bowl', bowl)
            seen.append((f, top))
    write('who' if pick == COMPS else 'who_some', everyone(who))
    import gzip
    if pick == COMPS:                                                     # with what each file weighs on its way to a phone, in KB
        sizes = {f.stem: round(len(gzip.compress(f.read_bytes(), 6)) / 1024) for f in sorted(OUT.glob('*-*.json'))}
        write('words', {**words(seen), 'size': sizes})
    for f in sorted(OUT.glob('*.json')):
        raw = f.read_bytes()
        print(f'{f.name:18} {len(raw) // 1024:6} KB, {len(gzip.compress(raw, 6)) // 1024:5} KB sent')


if __name__ == '__main__':
    main()
