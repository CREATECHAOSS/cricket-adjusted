"""One row a match for scripts/deserved.py: what each side's balls were worth, by kind of ball. Needs raw/every_ball.

    python scripts/heavy.py --need 1.5 scripts/deserved_data.py          # .refresh/deserved/<format>.parquet, git-ignored

A ball is worth its runs, plus what it did to the runs a side could still expect. That expectation (`Expect`) comes from first innings of the seasons
before BUILD only. The worth of an innings then adds up to its total against par. For each match: a and b are the sides, a batting first;
every column in KINDS is a's worth less b's, batting; margin is the runs a won by, a chase being played out to its last ball at the usual rate.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import BOWLERS, root  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / '.refresh' / 'deserved'
FORMATS = {'TEST': ['TEST'], 'ODI': ['ODI'], 'T20I': ['T20I'], 'IPL': ['IPL'], 'LEAGUES': 'BBL PSL CPL NTB SMA SAT ILT MLC BPL LPL'.split()}
BUILD = {'TEST': '2014', 'ODI': '2014', 'T20I': '2017', 'IPL': '2017', 'LEAGUES': '2019'}          # verdict seasons begin here
KINDS = 'dot one two four six bowled caught stumped runout extras timing tail'.split()
SAME = {'Royal Challengers Bengaluru': 'Royal Challengers Bangalore', 'Kings XI Punjab': 'Punjab Kings', 'Delhi Daredevils': 'Delhi Capitals',
        'Rising Pune Supergiants': 'Rising Pune Supergiant', 'Birmingham Bears': 'Warwickshire', 'Barbados Tridents': 'Barbados Royals',
        'St Lucia Zouks': 'St Lucia Kings', 'St Lucia Stars': 'St Lucia Kings', 'Trinidad & Tobago Red Steel': 'Trinbago Knight Riders',
        'Sharjah Warriors': 'Sharjah Warriorz', 'Barisal Burners': 'Barisal', 'Barisal Bulls': 'Barisal', 'Fortune Barishal': 'Barisal',
        'Chittagong Kings': 'Chittagong', 'Chittagong Vikings': 'Chittagong', 'Chattogram Challengers': 'Chittagong', 'Chattogram Royals': 'Chittagong',
        'Comilla Victorians': 'Comilla', 'Cumilla Warriors': 'Comilla', 'Khulna Royal Bengals': 'Khulna', 'Khulna Titans': 'Khulna', 'Khulna Tigers': 'Khulna',
        'Rangpur Rangers': 'Rangpur', 'Rangpur Riders': 'Rangpur'}
SAME |= {f'Dhaka {x}': 'Dhaka' for x in 'Capitals Dominators Dynamites Gladiators Platoon'.split()} | {'Minister Group Dhaka': 'Dhaka', 'Durdanto Dhaka': 'Dhaka'}
SAME |= {x: 'Rajshahi' for x in ('Durbar Rajshahi', 'Duronto Rajshahi', 'Rajshahi Kings', 'Rajshahi Royals', 'Rajshahi Warriors')}
SAME |= {f'Sylhet {x}': 'Sylhet' for x in ('Royals', 'Sixers', 'Strikers', 'Sunrisers', 'Super Stars', 'Thunder', 'Titans')}
SAME |= {f'{c} {x}': c for c, xs in {'Colombo': 'Kaps Kings Stars Strikers', 'Dambulla': 'Aura Giants Sixers Viiking', 'Galle': 'Gallants Gladiators Marvels Titans',
                                     'Jaffna': 'Kings Stallions', 'Kandy': 'Falcons Royals Tuskers Warriors'}.items() for x in xs.split()} | {'B-Love Kandy': 'Kandy'}


class Expect:
    """Runs still to come with b balls left and w wickets down, working backwards from the last ball."""

    def __init__(self, d, balls):
        n = balls // 6
        o, w = np.minimum(d.over, n - 1).to_numpy(), d.wkts.to_numpy()
        ok = w < 10
        c = lambda v: np.bincount(o[ok] * 10 + w[ok], v[ok], n * 10).reshape(n, 10)
        legal, runs, outs = c(d.isleg.to_numpy() * 1.), c(d.total.to_numpy() * 1.), c(d.isout.to_numpy() * 1.)
        smooth = lambda x: sum(np.roll(np.pad(x, ((2, 2), (0, 0)), 'edge'), s, 0)[2:-2] * k for s, k in ((-2, .5), (-1, .8), (0, 1), (1, .8), (2, .5))) if n > 25 else x
        legal, runs, outs = map(smooth, (legal, runs, outs))
        self.rates = []
        for v in (runs, outs):
            base = v.sum(1, keepdims=True) / legal.sum(1, keepdims=True)                      # by over, then what the wickets down do to it
            tilt = v.sum(0) / (base * legal).sum(0)
            self.rates.append((v + 150 * base * tilt) / (legal + 150))
        r, q = self.rates
        self.table = np.zeros((balls + 1, 11))
        for b in range(1, balls + 1):
            i = n - 1 - (b - 1) // 6
            self.table[b, :10] = r[i] + q[i] * self.table[b - 1, 1:] + (1 - q[i]) * self.table[b - 1, :10]


def balls(comps):
    d = pd.concat([pd.read_parquet(root() / 'every_ball' / f'{c}.parquet',
                                   columns='comp mid date venue inn bat bowl over legal runs extras byes wide nb kind winner target_runs target_overs overs'.split()) for c in comps], ignore_index=True)
    d['bat'], d['bowl'], d['winner'] = (d[c].replace(SAME) for c in ('bat', 'bowl', 'winner'))
    d['total'] = d.runs + d.extras
    d['isleg'], d['isout'] = ~(d.wide | d.nb), d.kind != ''
    g = d.groupby(['mid', 'inn'], sort=False)
    d['wkts'] = g.isout.cumsum() - d.isout
    return d


def kind(d):
    k = np.select([d.kind.isin(['bowled', 'lbw', 'hit wicket']), d.kind.isin(['caught', 'caught and bowled']), d.kind == 'stumped', d.kind != '', d.wide | d.nb | (d.byes > 0),
                   d.runs == 0, d.runs == 1, d.runs.isin([2, 3]), d.runs == 6, d.runs >= 4],
                  ['bowled', 'caught', 'stumped', 'runout', 'extras', 'dot', 'one', 'two', 'six', 'four'], 'dot')
    return k


def limited(name):
    full = 300 if name == 'ODI' else 120
    d = balls(FORMATS[name])
    d = d[d.inn < 2].copy()
    first = d.date.str[:4] < BUILD[name]
    E = Expect(d[first & (d.inn == 0) & (d.overs * 6 == full)], full)
    top = d.groupby(['mid', 'inn']).legal.transform('max') + 1
    sched = np.where(d.inn == 1, (d.target_overs.fillna(d.overs) * 6).round(), d.overs * 6)
    d['sched'] = np.clip(np.maximum(sched, top), 6, full).astype(int)
    left = np.clip(d.sched - d.legal, 0, full).to_numpy()
    w = np.minimum(d.wkts.to_numpy(), 10)
    before = E.table[left, w]
    after = E.table[np.maximum(left - d.isleg, 0), np.minimum(w + d.isout, 10)]
    d['u'] = d.total + after - before
    d['kind2'] = kind(d)
    d['phase'] = np.minimum(d.over * 10 // (full // 6), 9)
    use = d[first & (d.inn == 0)]
    avg = use.groupby(['kind2', 'phase']).u.agg(['sum', 'size'])
    all_ = use.groupby('kind2').u.mean()
    avg = ((avg['sum'] + 30 * all_.reindex(avg.index.get_level_values(0)).to_numpy()) / (avg['size'] + 30))
    usual = avg.reindex(pd.MultiIndex.from_arrays([d.kind2, d.phase])).to_numpy()
    d['v'] = np.where(np.isnan(usual), d.kind2.map(all_), usual)
    d['t'] = d.u - d.v
    late = d.wkts >= 7
    rows = d.assign(k=np.where(late, 'tail', d.kind2)).pivot_table(index=['mid', 'inn'], columns='k', values='v', aggfunc='sum').reindex(columns=[k for k in KINDS if k != 'timing']).fillna(0)
    rows['timing'] = d.groupby(['mid', 'inn']).t.sum()
    rows['n'] = d.groupby(['mid', 'inn']).size()
    g = d.groupby(['mid', 'inn'])
    end = pd.DataFrame(dict(runs=g.total.sum(), wkts=g.isout.sum(), legal=g.isleg.sum(), sched=g.sched.first(), target=g.target_runs.first()))
    end['proj'] = end.runs + E.table[np.clip(end.sched - end.legal, 0, full), np.minimum(end.wkts, 10)]
    m = d.drop_duplicates('mid')[['mid', 'comp', 'date', 'venue', 'winner']].set_index('mid')
    a, b = (rows.xs(i, level='inn') for i in (0, 1))
    ea, eb = (end.xs(i, level='inn') for i in (0, 1))
    who = d[d.inn == 0].drop_duplicates('mid').set_index('mid')[['bat', 'bowl']]
    m = m.join(who.rename(columns=dict(bat='a', bowl='b')), how='inner').join((a[KINDS] - b[KINDS]).dropna(), how='inner')
    need = eb.target.fillna(ea.runs + 1)
    m['cut'] = (eb.sched < full) | (ea.sched < full)
    m['margin'] = need - 1 - eb.proj
    par = E.table[full, 0]
    m['scale'] = par / np.maximum(E.table[np.clip(eb.sched, 0, full), 0], 1)
    for i, (r, e) in enumerate(((a, ea), (b, eb))):                                             # runs an over, all out counting every over
        m[f'rpo{i}'] = e.runs / (np.where(e.wkts >= 10, e.sched, e.legal) / 6)
    m['nrr'] = (m.rpo0 - m.rpo1) * full / 6
    m['full'] = m[KINDS].sum(axis=1)
    return m.reset_index(), E


def tests():
    d = balls(['TEST'])
    first = d.date.str[:4] < BUILD['TEST']
    g = d.groupby(['mid', 'inn'])
    end = pd.DataFrame(dict(runs=g.total.sum(), wkts=g.isout.sum(), bat=g.bat.first(), bowl=g.bowl.first()))
    done = end.wkts.reindex(pd.MultiIndex.from_frame(d[['mid', 'inn']])).to_numpy() >= 10
    tot = end.runs.reindex(pd.MultiIndex.from_frame(d[['mid', 'inn']])).to_numpy()
    d['so'] = g.total.cumsum() - d.total
    x = d[first & done]
    more = pd.Series(tot[first & done] - x.so.to_numpy()).groupby(x.wkts.to_numpy()).mean().reindex(range(11)).fillna(0).to_numpy()
    start = d[first & done].drop_duplicates(['mid', 'inn', 'wkts'])                             # once a wicket, not once a ball
    more = pd.Series(tot[start.index] - start.so.to_numpy()).groupby(start.wkts.to_numpy()).mean().reindex(range(11)).fillna(0).to_numpy()
    w = np.minimum(d.wkts.to_numpy(), 10)
    d['kind2'] = kind(d)
    # a run is a run; a wicket costs what the rest of the innings was worth, less what it still is; every ball survived costs nothing here
    d['u'] = d.total + np.where(d.isout, more[np.minimum(w + 1, 10)] - more[w], 0)
    per = d[first].total.sum() / d[first].isout.sum()
    d['v'] = d.total - np.where(d.isout, per, 0)
    d['k'] = np.where(d.wkts >= 7, 'tail', d.kind2)
    rows = d.pivot_table(index=['mid', 'inn'], columns='k', values='v', aggfunc='sum').reindex(columns=[k for k in KINDS if k != 'timing']).fillna(0)
    rows['timing'] = (d.u - d.v).groupby([d.mid, d.inn]).sum()
    end['proj'] = end.runs + more[np.minimum(end.wkts, 10)]
    a = d.drop_duplicates('mid').set_index('mid')[['comp', 'date', 'venue', 'winner', 'bat', 'bowl']].rename(columns=dict(bat='a', bowl='b'))
    s = np.where(end.bat.to_numpy() == a.a.reindex(end.index.get_level_values(0)).to_numpy(), 1., -1.)
    m = a.join(rows.mul(s, axis=0).groupby(level=0).sum()[KINDS])
    m['margin'] = (end.proj * s).groupby(level=0).sum()
    m['nrr'] = (end.runs * s).groupby(level=0).sum()
    m['cut'], m['scale'], m['full'] = False, 1., m[KINDS].sum(axis=1)
    return m.reset_index(), more


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or FORMATS:
        m, E = tests() if name == 'TEST' else limited(name)
        m = m.sort_values(['date', 'mid']).reset_index(drop=True)
        m.to_parquet(OUT / f'{name}.parquet')
        b = m[m.date.str[:4] < BUILD[name]]
        won = np.where(b.winner == b.a, 1., np.where(b.winner == b.b, 0., np.nan))
        ok = ~np.isnan(won)
        print(name, len(m), 'before', len(b), 'par', round(float(E.table[-1, 0] if name != 'TEST' else E[0]), 1), 'margin sd', round(b.margin.std(), 1),
              'corr with the worth of the balls', round(b.margin.corr(b.full), 3), 'side ahead won', round(float(((b.margin > 0) == won)[ok].mean()), 3), 'odd', int((~ok).sum()))
