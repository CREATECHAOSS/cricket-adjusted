"""Every side's chance of the title before each match of a past tournament, and what winning or losing that match would make of it.

    python scripts/heavy.py --need 1.5 scripts/turning_model.py practice   # tournaments to 2016: picks NUDGE
    python scripts/heavy.py --need 1.5 scripts/turning_model.py final      # the one look, all of them -> .refresh/turning/title.json and data/turning/check.json

THE ODDS. Nothing new where something had passed.
  A match still to come: how strong each side was that morning (Greatest Sides' rating with the men it usually picked, as The Ledger freezes it),
  with home advantage at the ground where it was really played. How far to trust a lead is learnt from earlier quarters only, as in The Ledger.
  The rest of the tournament: played out 8,000 times, tables and net run rate and all, with a nudge to every side that lasts it all the way through,
  as in World Cup 2027 (.34 for one-day cups, that page's own figure for the past; for T20s chosen here on the tournaments to 2016).
  A ball: the match odds of The Greatest Matches before and after it. If a side's chance of the title is W with this match won and L with it lost,
  a ball that moves its chance of the match by 10 points moves its chance of the title by a tenth of W - L.
  THE TITLE MOVED by a ball is all that the sides gained by it, added up (the others lost the same). In a final it is the move in the match itself.

THE RULE, written on 29 December 2026 before any title odds were scored.
  Every past tournament is rewound to the morning of each of its matches. The odds are marked by the chance they gave the side that went on to win it
  (log-loss), each tournament counting the same however many matches it had.
  Against: EQUAL CHANCES for every side that could still win it. Shown beside it, but not part of the rule: the same tournament with every match to come
  a coin toss, which knows the table and the draw but nothing about the sides.
  Three stages: the first half of the group matches, the second half, the knock-outs. Four kinds: one-day cups (World Cup and Champions Trophy),
  T20 World Cups, the T20 leagues, and the T20 Blast (quarter-finals and one Finals Day).
  A stage or a kind passes if
    (1) it beats equal chances, with the 90% range of its lead above 0 (tournaments dealt again), and
    (2) its odds are honest: the stretch that would have been best is between .8 and 1.25. A kind with fewer than 30 tournaments can't settle that by
        itself, so there the 90% range of the stretch must hold 1.
  Stages, the leagues and the Blast are judged on 2017 to 2026, which no choice here has seen (the ratings behind them were chosen on matches up to 2020,
  and 2022 in T20Is, for single matches). One-day and T20 World Cups are too few for that and are judged on all their years.
  What fails is left out of every list on the page.
Not fresh in one way: I know who won all of these, though no choice was made by looking at it.
Practice, 29 December, tournaments to 2016: .7 did best for the T20 World Cups (6 of them, 1.965 against 2.094 for equal chances). For the leagues (19) wider was
better still, to 1.4, but one side in three being that far off its rating all season isn't believable, so they take .7 as well. At that they were behind equal chances
in practice (1.995 to 1.959), so they may well fail. A trust in ratings that comes out below 0 is set to 0.
Said in advance: the league odds beat coin tosses by little match by match, so the coin-toss tournament may well come close.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from turning_data import OUT, carry03, points, table  # noqa: E402

DATA = HERE.parent / 'data' / 'turning'
N, SPLIT = 8000, 2017
NUDGE = {'ODI': .34, 'T20I': .7, 'LEAGUES': .7}
PAR = {'ODI': (260., 50., 28.), 'T20I': (150., 20., 15.), 'LEAGUES': (160., 20., 15.)}          # runs and overs an innings, and runs to a unit of log odds
STAGES = ['Groups, first half', 'Groups, second half', 'Knock-outs']
KINDS = ['One-day cups', 'T20 World Cups', 'T20 leagues', 'T20 Blast']


def family(cup):
    return cup['comp'] if cup['comp'] in ('ODI', 'T20I') else 'LEAGUES'


def kind(cup):
    return {'ODI': 0, 'T20I': 1, 'NTB': 3}.get(cup['comp'], 2)


# ---------------------------------------------------------------- strengths on the morning of every match
def strengths(cups):
    """Adds to each fixture `s`: what each side of the cup brings to it (log odds, this ground's home edge in it), as known that morning, for this and every later match."""
    from ledger_model import quarter, replay, scales, snapshots
    from sides import SAME
    for name in ('ODI', 'T20I', 'LEAGUES'):
        mine = [c for c in cups.values() if family(c) == name]
        days = sorted({f['date'] for c in mine for f in c['fixtures']})
        H, date, site, cut, states, _ = snapshots(name, days)
        X, _ = replay(name)
        code, land = {t: i for i, t in enumerate(H.teams)}, dict(zip(H.m.venue, [H.lands[j] for j in H.land]))
        S, L, C = len(H.teams), len(H.lands), {c: j for j, c in enumerate(H.comps)}
        scale, enough = {}, sorted(X.q.unique())
        enough = next(q for q in enough if (X.q < q).sum() >= 150)
        for c in mine:
            who = [code[f"{c['comp']}|{SAME.get(t, t)}"] for t in c['teams']]
            c['s'], known = [], [f['venue'] for f in c['fixtures']]
            for f in c['fixtures']:
                st = states.get(cut[days.index(f['date'])]) or dict(m=np.zeros(S + L + len(C) + 1), u=np.zeros(S), g=[[]] * S)         # the IPL's first match: nobody known
                q = max(quarter(f['date']), enough)
                if q not in scale:
                    scale[q] = max(float(np.ravel(scales(name, X, q)[0])[0]), 0.)               # with little to learn from it can come out below 0, which would back the weaker side
                m = st['m']
                base = np.array([m[t] + m[-1] * st['u'][t] for t in who])
                edge, at = m[S + L + C[c['comp']]], []
                for v in known:
                    here = land.get(v, '')
                    e = edge + (m[S + H.lands.index(here)] if here in H.lands else 0.)
                    if name == 'LEAGUES':
                        g = [st['g'][t] for t in who]
                        at.append([e * h.count(v.split(',')[0]) / (len(h) + 3) for h in g])
                    else:
                        at.append([e * (here == t) for t in c['teams']])
                c['s'].append(scale[q] * (base + np.array(at)))
        print(name, len(mine), 'tournaments; trust', {q: round(v, 2) for q, v in sorted(scale.items())[::8]}, flush=True)


# ---------------------------------------------------------------- the rest of a tournament
class Play:
    """One tournament, ready to be played on from any of its matches."""

    def __init__(self, cup, n=N, seed=7):
        self.c, self.n, self.fam = cup, n, family(cup)
        self.T = {t: i for i, t in enumerate(cup['teams'])}
        self.fx = cup['fixtures']
        r = np.random.default_rng(seed)
        self.luck = r.logistic(size=(len(self.fx), n)).astype('float32')                    # the same luck for every point and both results, so they can be set side by side
        self.ten = r.random((len(self.fx), n)).astype('float32')
        self.nudge = r.normal(size=(len(self.T), n)).astype('float32')
        self.real = {s: table(cup, s) for s in (1, 2) if cup['one' if s == 1 else 'two']}
        self.at = np.arange(n)
        self.ko = [i for i, f in enumerate(self.fx) if f['stage'] == 3]

    def rows(self, stage):
        return [i for i, f in enumerate(self.fx) if f['stage'] == stage]

    def tally(self, stage, now, size):
        """Points, wins and run rates before match `now`, for the sides of a stage (or its places, while they are still open)."""
        P, W, R = np.zeros(size), np.zeros(size), np.zeros((4, size)) + np.array([0, 1e-9, 0, 1e-9])[:, None]
        rules, T = self.c['rules'], self.T
        for i in self.rows(stage):
            f = self.fx[i]
            if i >= now:
                break
            for t, p in points(f, rules).items():
                P[T[t]] += p
            if f['won']:
                W[T[f['won']]] += 1
            if f['rates']:
                t, *r = f['rates']
                a, b = T[t], T[f['b'] if t == f['a'] else f['a']]
                R[:, a] += r
                R[:, b] += [r[2], r[3], r[0], r[1]]
        half = rules.get('half') or rules['win'] / 2
        for t, k in self.real[stage][3].items():
            P[T[t]] += k * half
        if stage == 1:
            from turning_data import BUMP
            for t, k in BUMP.get(self.c['name'], {}).items():
                P[T[t]] += k
        return P, W, R

    def meet(self, P, W, R, i, a, b, x, ia=None):
        """Adds match i, won by the first side where x > 0, to tables of shape (sides, n). a and b: rows, the same in every run."""
        rules, (par, overs, unit) = self.c['rules'], PAR[self.fam]
        up = x > 0
        m = x * unit
        win = np.full(self.n, rules['win'], 'float32')
        if rules.get('bonus') == 'rate':
            win += np.abs(m) > 32
        P[a] += win * up
        P[b] += win * ~up
        if rules.get('bonus') == 'ten':
            ahead = (self.ten[i] < .72) == up
            P[a] += ahead
            P[b] += ~ahead
        W[a] += up
        W[b] += ~up
        for k, v in ((a, m / 2), (b, -m / 2)):
            R[0, k] += par + v
            R[1, k] += overs
            R[2, k] += par - v
            R[3, k] += overs

    def order(self, rows, P, W, R):
        key = P[rows] * 1e4 + W[rows] * self.c['rules']['wins'] * 1e2 + R[0][rows] / R[1][rows] - R[2][rows] / R[3][rows]
        return np.argsort(-key, 0, kind='stable')                                       # places in `rows`, best first

    def title(self, now, coin=False, spread=0.):
        """[chances of the title if the first side wins match `now`, and if the second does], and the first side's chance of winning it."""
        c, T, n = self.c, self.T, self.n
        s = np.zeros((len(self.fx), len(T))) if coin else self.c['s'][now]
        k = 1. if coin else np.sqrt(1 + 2 * spread ** 2 * .346)                          # as in World Cup 2027: the nudge widens results by itself
        nudge = 0. * self.nudge if coin else spread * self.nudge
        L = lambda i, t: k * s[i][t][:, None] + nudge[t] if np.ndim(t) == 1 and len(t) < n else (k * s[i][t] + nudge[t, self.at])
        f = self.fx[now]
        first = float(1 / (1 + np.exp(-(s[now][T[f['a']]] - s[now][T[f['b']]]))))
        out = []
        for won in (1, -1):
            place, one = {}, {}
            for stage in (1, 2):
                groups = c['one' if stage == 1 else 'two']
                if not groups:
                    continue
                todo = [i for i in self.rows(stage) if i >= now]
                if not todo:                                                             # over: its real table
                    place = {f'{g}{j + 1}': np.full(n, T[t]) for g, v in self.real[stage][0].items() for j, t in enumerate(v)}
                    continue
                if stage == 2 and self.fx[now]['stage'] == 1:
                    place = self.second(place, one, L, todo)
                    continue
                P, W, R = (np.repeat(np.asarray(v, 'float32')[..., None], n, -1) for v in self.tally(stage, now, len(T)))
                for i in todo:
                    a, b = T[self.fx[i]['a']], T[self.fx[i]['b']]
                    x = L(i, np.array([a]))[0] - L(i, np.array([b]))[0] + self.luck[i]
                    if i == now:
                        x = won * np.abs(x)
                    self.meet(P, W, R, i, a, b, x)
                    one[i] = x > 0
                if stage == 2 and c['name'] in ('World Cup 2003', 'World Cup 2007'):
                    self.carried(P)
                if stage == 1:
                    for i in self.rows(1):
                        if i < now:
                            one[i] = np.full(n, self.fx[i]['won'] == self.fx[i]['a']) if self.fx[i]['won'] else None
                place = {}
                for g, v in groups.items():
                    rows = np.array([T[t] for t in v])
                    o = self.order(rows, P, W, R)
                    for j in range(len(v)):
                        place[f'{g}{j + 1}'] = rows[o[j]]
            for j, i in enumerate(self.ko):
                g = self.fx[i]
                a, b = (place[p] for p in g['from'])
                if i < now:
                    a, b = np.full(n, T[g['a']]), np.full(n, T[g['b']])
                    up = np.full(n, g['won'] == g['a'])
                else:
                    x = L(i, a) - L(i, b) + self.luck[i]
                    up = np.full(n, won > 0) if i == now else x > 0
                place[f'W{j}'], place[f'L{j}'] = np.where(up, a, b), np.where(up, b, a)
            out.append(np.bincount(place[f'W{len(self.ko) - 1}'], minlength=len(T)) / n)
        return out[0], out[1], first

    def carried(self, P):
        """What the real qualifiers took with them into the Super Six of 2003 and the Super Eight of 2007."""
        if self.c['name'].endswith('2003'):
            from collections import Counter
            more = Counter()
            carry03(self.c, more)
            for t, p in more.items():
                P[self.T[t]] += p
        else:
            for f in self.fx:
                if f['stage'] == 1 and f['won'] and {f['a'], f['b']} <= set(self.c['two']['sA']):
                    P[self.T[f['won']]] += 2

    def second(self, place, one, L, todo):
        """The second round while the first is still on: its places are filled by whoever comes through."""
        c, T, n = self.c, self.T, self.n
        spots = [(g, t, frm) for g, v in c['into'].items() for t, frm in v]
        at = {t: j for j, (_, t, _) in enumerate(spots)}
        who = np.empty((len(spots), n), int)
        for j, (_, t, frm) in enumerate(spots):
            who[j] = T[t] if frm is None else place[frm]
        if c['seeded']:
            for g in c['one']:
                q = [(j, T[t]) for j, (_, t, frm) in enumerate(spots) if frm and frm[:-1] == g]
                (j1, q1), (j2, q2) = q
                r1, r2 = place[f'{g}1'], place[f'{g}2']
                in1, in2 = (r1 == q1) | (r2 == q1), (r1 == q2) | (r2 == q2)
                who[j1] = np.where(in1, q1, np.where(in2, np.where(r1 == q2, r2, r1), r1))
                who[j2] = np.where(in2, q2, np.where(in1, np.where(r1 == q1, r2, r1), r2))
        P, W = np.zeros((len(spots), n), 'float32'), np.zeros((len(spots), n), 'float32')
        R = np.zeros((4, len(spots), n), 'float32')
        half = c['rules'].get('half') or c['rules']['win'] / 2
        for t, k in self.real[2][3].items():
            P[at[t]] += k * half
        if c['name'] in ('World Cup 2003', 'World Cup 2007'):
            six = c['name'].endswith('2003')
            for i, up in one.items():
                f = self.fx[i]
                ia, ib = (who == T[f['a']]), (who == T[f['b']])
                ha, hb = ia.any(0), ib.any(0)
                for mine, me, other, won in ((ia, ha, hb, up), (ib, hb, ha, None if up is None else ~up)):
                    w = np.where(other, 4, 1) if six else np.where(other, 2, 0)
                    P += mine * me * w * (.5 if won is None else won)
        for i in todo:
            a, b = at[self.fx[i]['a']], at[self.fx[i]['b']]
            self.meet(P, W, R, i, a, b, L(i, who[a]) - L(i, who[b]) + self.luck[i])
        out = {}
        for g in c['into']:
            rows = np.array([j for j, x in enumerate(spots) if x[0] == g])
            o = self.order(rows, P, W, R)
            for j in range(len(rows)):
                out[f'{g}{j + 1}'] = who[rows[o[j]], self.at]
        return out


# ---------------------------------------------------------------- marking them
def rewind(cup, spread, n=N, coin=False):
    """Before each match: the title odds of every side with it won and lost by the first side, and the first side's chance."""
    p = Play(cup, n)
    A, B, F = [], [], []
    for i in range(len(p.fx)):
        a, b, f = p.title(i, coin, spread)
        A.append(a), B.append(b), F.append(f)
    return np.array(A), np.array(B), np.array(F)


def stage_of(cup):
    g = [i for i, f in enumerate(cup['fixtures']) if f['stage'] < 3]
    return np.array([2 if f['stage'] == 3 else int(i >= len(g) / 2) for i, f in enumerate(cup['fixtures'])])


def score(T, C, champion):
    """Log-loss before each match of the odds T, of equal chances for the sides still in it, and of the coin-toss tournament C."""
    floor = lambda x: np.clip(x, .5 / N, 1)
    return -np.log(floor(T[:, champion])), np.log((C > 0).sum(1)), -np.log(floor(C[:, champion]))


def stretched(T, champion, k):
    x = np.clip(T, .5 / N, 1) ** k
    return -np.log(x[:, champion] / x.sum(1))


def judge(rows, few=False):
    """rows: one list a tournament, (odds, coin odds, champion), only the matches that count."""
    v = np.array([[x.mean() for x in score(T, C, w)] for T, C, w in rows])
    ks = np.linspace(.4, 2.5, 106)
    K = np.array([[stretched(T, w, k).mean() for k in ks] for T, _, w in rows])
    i = np.random.default_rng(5).integers(0, len(v), (4000, len(v)))
    lead, coin = v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]
    r = lambda x: [round(float(y), 3) for y in (x.mean(), *np.quantile(x[i].mean(1), (.05, .95)))]
    st = ks[K.mean(0).argmin()]
    sr = np.quantile(ks[K[i].mean(1).argmin(1)], (.05, .95))
    out = dict(cups=len(v), points=int(sum(len(T) for T, _, _ in rows)), loss=round(float(v[:, 0].mean()), 3), equal=round(float(v[:, 1].mean()), 3), coin=round(float(v[:, 2].mean()), 3),
               lead=r(lead), over_coin=r(coin), stretch=[round(float(x), 2) for x in (st, *sr)])
    out['passed'] = bool(out['lead'][1] > 0 and (sr[0] <= 1 <= sr[1] if few else .8 <= st <= 1.25))
    p, y = np.concatenate([T.ravel() for T, _, _ in rows]), np.concatenate([(np.arange(T.shape[1]) == w)[None].repeat(len(T), 0).ravel() for T, _, w in rows])
    cut = [0, .02, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.01]
    out['bins'] = [[round(float(p[k].mean()), 3), round(float(y[k].mean()), 3), int(k.sum())] for a, b in zip(cut, cut[1:]) if (k := (p >= a) & (p < b) & (p > 0)).sum() >= 20]
    return out


def main(what):
    cups = json.loads((OUT / 'cups.json').read_text(encoding='utf-8'))
    year = lambda c: int(c['fixtures'][-1]['date'][:4])
    if what == 'practice':
        cups = {k: c for k, c in cups.items() if year(c) < SPLIT}
    strengths(cups)
    if what == 'practice':
        for fam in ('T20I', 'LEAGUES'):
            mine = [c for c in cups.values() if family(c) == fam]
            C = [rewind(c, 0., 500, True) for c in mine]
            for sp in (.34, .5, .7, 1., 1.4):
                rows = []
                for c, (Ca, Cb, _) in zip(mine, C):
                    A, B, F = rewind(c, sp, 1500)
                    rows.append((F[:, None] * A + (1 - F)[:, None] * B, (Ca + Cb) / 2, c['teams'].index(c['champion'])))
                v = judge(rows)
                print(fam, sp, {k: v[k] for k in ('cups', 'loss', 'equal', 'coin', 'stretch')}, flush=True)
        return
    keep, rows = {}, {}
    for k, c in cups.items():
        A, B, F = rewind(c, NUDGE[family(c)])
        Ca, Cb, _ = rewind(c, 0., 2000, True)
        T = F[:, None] * A + (1 - F)[:, None] * B
        rows[k] = (T, (Ca + Cb) / 2, c['teams'].index(c['champion']), stage_of(c))
        keep[k] = dict(a=A.round(5).tolist(), b=B.round(5).tolist(), first=F.round(4).tolist())
        print(k, c['champion'], (T[[0, len(T) // 2, -1], rows[k][2]] * 100).round(1), flush=True)
    (OUT / 'title.json').write_text(json.dumps(keep), encoding='utf-8')
    late = [k for k, c in cups.items() if year(c) >= SPLIT]
    part = lambda ks, s=None: [(T[on], C[on], w) for T, C, w, st in (rows[k] for k in ks) if (on := (st == s) if s is not None else st >= 0).any()]
    check = dict(stages={n: judge(part(late, s)) for s, n in enumerate(STAGES)}, kinds={}, all=judge(part(late)), every=judge(part(cups)), before=judge(part([k for k in cups if k not in late])))
    for j, n in enumerate(KINDS):
        ks = [k for k in cups if kind(cups[k]) == j and (j < 2 or k in late)]
        check['kinds'][n] = judge(part(ks), few=len(ks) < 30)
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'check.json').write_text(json.dumps(check, indent=1), encoding='utf-8')
    for g in ('stages', 'kinds'):
        for n, v in check[g].items():
            print(n, {k: x for k, x in v.items() if k != 'bins'})
    print({k: x for k, x in check['all'].items()})


if __name__ == '__main__':
    main(sys.argv[1])
