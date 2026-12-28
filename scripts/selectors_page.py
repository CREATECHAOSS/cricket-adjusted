"""The Selectors: the page's numbers, from the pool (selectors_picks.py) and the test (selectors_judge.py).

    python scripts/selectors_page.py        # writes data/selectors/page.json, players.json and one file for each country and format

A country's file: men [name, id], cups (the tournaments it played in), and a row for each match, [date, opponent, numbers], with the place of its
tournament in cups and its knock-out round added where it has them (tournaments.py). The numbers are a flat run of fours:
which man; code = role + 5 x state; projected x 10; did x 10 (0 for a man not picked).
States: 0 picked, 1 left out and playing somewhere within two months either side, 2 left out and not seen playing, 3 never capped in any format.
"""
import json

import numpy as np
import pandas as pd

from selectors_judge import REAL, countries
from selectors_model import DATA, FMTS, HELD, WORK
from selectors_picks import SPELL, against, spells
from tournaments import labeller

ROLES = ['batter', 'keeper', 'all-rounder', 'fast bowler', 'spinner']
SINCE = '1990'
NEAR = 60


def write(name, x):
    (DATA / f'{name}.json').write_text(json.dumps(x, separators=(',', ':'), ensure_ascii=False, allow_nan=False, default=lambda v: round(float(v), 1)), encoding='utf-8')


def files(P, names):
    """One file for each country and format, and the list of every man and where he appears."""
    index, label = {}, labeller(pd.read_parquet(WORK / 'events.parquet').astype(object).where(lambda d: d.notna(), None).itertuples(index=False, name=None))
    P['state'] = np.select([P.picked, ~P.capped & ~P.capped_any, P.free], [0, 3, 1], 2)
    P['code'] = P.role.map(ROLES.index).astype(int) + 5 * P.state
    best = P[P.state == 3].groupby(['fmt', 'team', 'date', 'role']).worth.rank(ascending=False, method='first')
    P = P.drop(index=best[best > 3].index)                      # of the never capped, the three best in each role
    for (fmt, team), g in P.groupby(['fmt', 'team']):
        g = g.sort_values(['date', 'opp', 'state', 'worth', 'pid'], ascending=[True, True, True, False, True], kind='stable')
        men = list(dict.fromkeys(g.pid))
        at = {p: i for i, p in enumerate(men)}
        g['k'] = g.pid.map(at)
        n = np.column_stack([g.k, g.code, (g.worth * 10).round().astype(int), (g.did * 10).round().astype(int)])
        rows = [[date, opp, n[i].ravel().tolist()] for (date, opp), i in g.assign(row=np.arange(len(g))).groupby(['date', 'opp'], sort=True).row.agg(list).items()]
        which = [label(fmt, r[0], team, r[1]) for r in rows]
        cups = list(dict.fromkeys(c for c, _ in which if c))
        rows = [r + ([cups.index(c)] if c else []) + ([s] if s else []) for r, (c, s) in zip(rows, which)]
        name = f"{fmt}-{team.replace(' ', '-')}"
        write(name, dict(format=fmt, team=team, men=[[names[p], p] for p in men], cups=cups, matches=rows))
        c = g[g.state == 0].groupby('pid').date.agg(['size', 'min', 'max'])
        for p in men:
            index.setdefault(p, []).append([name, *([int(c['size'][p]), int(c['min'][p][:4]), int(c['max'][p][:4])] if p in c.index else [0, 0, 0])])
    write('players', [[names[p], p, w] for p, w in sorted(index.items(), key=lambda kv: -sum(x[1] for x in kv[1]))])
    return len(index)


def cases(P, names):
    """The numbers' longest arguments with selectors: men left out, and men kept, each with how it turned out."""
    m = against(P)
    m['real'] = [max(REAL[f][0] + REAL[f][1] * d, 0) for f, d in zip(m.fmt, m.margin)]
    out = {f: dict(left=[], kept=[]) for f in FMTS}
    games = P[['fmt', 'team', 'date', 'opp']].drop_duplicates().sort_values(['fmt', 'team', 'date'])
    games['no'] = games.groupby(['fmt', 'team']).cumcount()
    m, k = m.merge(games), ['fmt', 'team', 'pid']
    s = spells(P)
    s = s[s.next.notna()]
    lost = m[['fmt', 'team', 'no', 'pid_out', 'pid', 'real', 'margin', 'date', 'role']].rename(columns=dict(pid_out='man', pid='kept'))
    j = s[k + ['no', 'next', 'missed', 'back', 'back_n', 'played', 'worth']].rename(columns=dict(no='start', pid='man')).merge(lost, on=['fmt', 'team', 'man'])
    j = j[(j.no >= j.start) & (j.no < j.next) & (j.margin > 0)]
    a = j.groupby(['fmt', 'team', 'man', 'start']).agg(total=('real', 'sum'), games=('no', 'size'), margin=('margin', 'mean'), missed=('missed', 'first'), since=('date', 'min'), role=('role', lambda v: v.value_counts().index[0]), back=('back', 'first'), n=('back_n', 'first'), worth=('worth', 'first'),
                                                       played=('played', 'first'), who=('kept', lambda v: v.value_counts().index[0])).reset_index()
    for f in FMTS:
        for r in a[(a.fmt == f) & (a.games >= SPELL[f])].nlargest(12, 'total').itertuples():
            out[f]['left'].append(dict(name=names[r.man], id=r.man, team=r.team, role=r.role, since=r.since, played=int(r.played), missed=int(r.missed), games=int(r.games), margin=round(r.margin, 1), kept=names[r.who], expected=round(r.worth, 1), back=round(r.back, 1), n=int(r.n)))
    x = P[P.picked].merge(games).merge(m[k + ['no', 'margin', 'real', 'pid_out']], how='left', on=k + ['no']).sort_values(k + ['no'], kind='stable')
    for (f, team, man), g in x.groupby(k, sort=False):
        good, best, i = (g.margin > 0).to_numpy(), None, 0
        while i < len(g):
            e = i
            while e < len(g) and good[e] == good[i]:
                e += 1
            if good[i] and e - i >= SPELL[f]:
                q = g.iloc[i:e]
                if best is None or q.real.sum() > best.real.sum():
                    best = q
            i = e
        if best is not None:
            out[f]['kept'].append(dict(total=float(best.real.sum()), name=names[man], id=man, team=team, role=best.role.mode()[0], since=best.date.min(), until=best.date.max(), games=len(best), margin=round(best.margin.mean(), 1), instead=names[best.pid_out.value_counts().index[0]],
                                       expected=round(best.worth.mean(), 1), did=round(best.did.mean(), 1)))
    for f in FMTS:
        out[f]['kept'] = [{a: b for a, b in d.items() if a != 'total'} for d in sorted(out[f]['kept'], key=lambda d: -d['total'])[:12]]
    return out


def follow(P):
    """How often each country picks the better-projected of two men in a role, since 2015, with a 90% range from redrawing its years."""
    g = countries(P[P.date >= str(HELD)])
    rng, out = np.random.default_rng(1), {}
    for f in FMTS:
        rows = []
        for team, q in g[g.fmt == f].groupby('team'):
            y = q.dropna(subset=['order']).groupby('year').order.agg(['sum', 'size']).to_numpy()
            if len(q) >= 30:
                d = np.stack([y[rng.integers(0, len(y), len(y))].sum(0) for _ in range(1000)])
                lo, hi = np.quantile(d[:, 0] / d[:, 1], [.05, .95])
                rows.append([team, *[round(100 * float(v), 1) for v in (y[:, 0].sum() / y[:, 1].sum(), lo, hi)], len(q)])
        out[f] = sorted(rows, key=lambda r: -r[1])
    return out


def unpicked(P):
    """The best average projection of a man never capped, and how many such men there were (25 T20Is or more in which he was playing and not picked)."""
    capped = set(P[P.picked].pid)
    u = P[(P.fmt == 'T20I') & ~P.capped & ~P.capped_any & P.free & ~P.pid.isin(capped)].groupby('pid').worth.agg(['size', 'mean'])
    u = u[u['size'] >= 25]
    return dict(men=len(u), best=float(u['mean'].max()), above=int((u['mean'] > 0).sum()))


def card(P, pid, team, fmt='T20I'):
    """The home page's picture: one man's career as the page draws it."""
    g = P[(P.pid == pid) & (P.team == team) & (P.fmt == fmt) & (P.picked | P.free)].sort_values('date')
    x, lo, hi = np.linspace(150, 900, len(g)), g.worth.min(), g.worth.max()
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#1d3a34"/><stop offset="1" stop-color="#0c1c1a"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>']
    y = lambda v: 420 - (v - lo) / (hi - lo) * 280
    out += [f'<path d="M110 {y(v):.0f}H920" stroke="#35564f" stroke-width="2"/><text x="96" y="{y(v) + 9:.0f}" font-size="26" fill="#b5cbc5" text-anchor="end">{"+" if v else ""}{v}</text>' for v in range(max(0, int(np.ceil(lo))), int(hi) + 1)]
    out += [f'<circle cx="{a:.0f}" cy="{y(w):.0f}" r="8" ' + ('fill="#f2b15c"/>' if p else 'fill="#0f2521" stroke="#f1ede2" stroke-width="3"/>') for a, w, p in zip(x, g.worth, g.picked)]
    out.append('<circle cx="122" cy="490" r="8" fill="#f2b15c"/><text x="142" y="499" font-size="26" fill="#f1ede2">picked</text><circle cx="262" cy="490" r="8" fill="none" stroke="#f1ede2" stroke-width="3"/><text x="282" y="499" font-size="26" fill="#f1ede2">left out</text><text x="920" y="499" font-size="26" fill="#b5cbc5" text-anchor="end">Kuldeep Yadav, T20Is</text></svg>')
    (DATA.parent / 'home/selectors.svg').write_text('\n'.join(out), encoding='utf8', newline='\n')


def main():
    P = pd.read_parquet(WORK / 'pool.parquet')
    P = P[P.worth.notna() & (P.date >= SINCE)].reset_index(drop=True)
    end = P.date.max()
    late = pd.to_datetime(P.date) > pd.Timestamp(end) - pd.Timedelta(days=NEAR)
    P.loc[late & P.until.gt(NEAR), 'until'] = NEAR              # the last two months: nobody's next match is known yet
    P['free'] = (P.since <= NEAR) & (P.until <= NEAR)
    q = P[P.picked].groupby(['fmt', 'role'])[['worth', 'did']].mean()          # everything on the page is against the usual man picked in that role
    usual = P[['fmt', 'role']].merge(q.reset_index(), how='left', on=['fmt', 'role'])
    P['worth'], P['did'] = P.worth - usual.worth.to_numpy(), (P.did - usual.did.to_numpy()).where(P.picked, 0)
    names = pd.read_parquet(WORK / 'people.parquet').set_index('pid').name.to_dict()
    check = json.loads((DATA / 'check.json').read_text(encoding='utf-8'))
    made = cases(P, names)
    page = dict(through=end, check=check, follow=follow(P), cases=made, unpicked=unpicked(P),
                total=dict(matches=len(P[['fmt', 'date', 'team', 'opp']].drop_duplicates()), first=P.date.min()[:4], choices=int((~P.picked).sum()), drops=sum(d['drops'] for d in check['drops'].values()), back=sum(d['returned'] for d in check['drops'].values())),
                teams=sorted(P.team.unique()))
    page['total']['men'] = files(P, names)
    page['start'] = dict(TEST='k:12894', ODI='k:60806', T20I='k:67609')           # who the page opens on: Ashwin, Samson, Kuldeep Yadav
    page['open'] = dict(TEST=['India', '2023-06-07'], ODI=['England', '2019-07-14'], T20I=['India', '2024-06-29'])     # and the match: two World Cup finals, and the Test final Ashwin missed
    write('page', page)
    card(P, 'k:67609', 'India')
    return page


if __name__ == '__main__':
    d = main()
    print(d['total'], d['through'])
    for f in FMTS:
        print(f, *d['follow'][f][:12], sep='\n  ')
        for k in ('left', 'kept'):
            print(k, pd.DataFrame(d['cases'][f][k]).drop(columns='id').to_string(), sep='\n')
    print(d['unpicked'])
