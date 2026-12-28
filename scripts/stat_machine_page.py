"""What the Stat Machine page shows: data/stat-machine/page.json (the ladders, the known stats, the famous sayings, the pairs), map.json (every
stat that repeats) and men-<format>-<role>.json (every man on every confirmed rung).

    python scripts/stat_machine_page.py --out DIR        # DIR is where scripts/stat_machine.py put its tables
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from stat_machine import DATA, KEY

FORMATS, ROLES = ('TEST', 'ODI', 'T20'), ('bat', 'bowl')
FOR_LEADERS = dict(TEST=dict(bat=2000, bowl=3000), ODI=dict(bat=1200, bowl=1800), T20=dict(bat=1000, bowl=1000))
C = 'against the rest'
log = lambda x: float(np.log1p(x))
# (what, when, within, how) -> name, what it says, unit, times, which end is which, and whether the site already shows it somewhere.
# A slope is turned into "so much more at one end than at the other": the last pair says which ends.
NAMES = {
    ('two', 'all', '', 'rate'): ('Running twos', 'Twos and threes from every 100 balls faced.', 'per 100 balls', 100, 'Runs most', 'Runs fewest', 0),
    ('hard', 'all', '', 'rate'): ('Turning ones into twos', 'When he does run, how often it is two or three.', '%', 100, 'Most often', 'Least often', 0),
    ('running', 'all', '', 'rate'): ('Runs without boundaries', 'Runs from every 100 balls that neither reach the rope nor take his wicket.', 'per 100 balls', 100, 'Busiest', 'Least busy', 0),
    ('running', 'v_la', '', C): ('Working left-arm spin', 'What he runs off left-arm spinners, against what he runs off everyone else. Boundaries don’t count.', 'runs per 100 balls', 100, 'Works them best', 'Stuck', 0),
    ('runs', 'v_spin', '', 'rate'): ('Scoring off spin', 'Runs from every 100 balls of spin.', 'per 100 balls', 100, 'Quickest', 'Slowest', 1),
    ('six', 'all', '', 'rate'): ('Hitting sixes', 'Sixes from every 100 balls.', 'per 100 balls', 100, 'Most', 'Fewest', 1),
    ('one', 'v_spin', '', C): ('Singles off spin', 'Singles off spin, against his singles off seam.', 'per 100 balls', 100, 'More off spin', 'More off seam', 0),
    ('running', 'v_spin', 'aft_dot', C): ('Getting off strike after a dot', 'Straight after a dot ball: what he runs off spin, against what he runs off seam.', 'runs per 100 balls', 100, 'Better against spin', 'Better against seam', 0),
    ('bound', 'bf', 'slope', 'slope'): ('Opening up', 'How many more boundaries he hits once he has faced 100 balls than when he has faced 10, against the usual climb.', 'per 100 balls', 100, 'Opens up most', 'Slows down', 0, ('bf', log(10), log(100))),
    ('sixshare', 'all', '', 'rate'): ('Six or four?', 'Of his boundaries, how many go all the way.', '%', 100, 'Goes for six', 'Along the ground', 1),
    ('dot', 'v_spin', '', C): ('Stuck against spin', 'Dot balls against spin, over and above his dots against seam.', 'per 100 balls', 100, 'Most stuck', 'Least stuck', 0),
    ('one', 'v_os', '', 'rate'): ('Singles off off-spin', 'Singles from every 100 balls of off-spin.', 'per 100 balls', 100, 'Most', 'Fewest', 0),
    ('six', 'v_spin', '', 'rate'): ('Sixes off spin', 'Sixes from every 100 balls of spin.', 'per 100 balls', 100, 'Most', 'Fewest', 1),
    ('sixshare', 'v_spin', '', C): ('In the air against spin', 'How much more often his boundaries are sixes against spin than against seam.', 'points', 100, 'Goes aerial', 'Keeps it down', 0),
    ('dot', 'all', '', 'rate'): ('Dot balls', 'Balls he doesn’t score from, in every 100.', 'per 100 balls', 100, 'Most dots', 'Fewest dots', 1),
    ('bound', 'v_spin', '', C): ('Boundaries: spin or seam?', 'How many more boundaries he hits off spin than off seam, against the usual gap.', 'per 100 balls', 100, 'Prefers spin', 'Prefers seam', 1),
    ('runs', 'v_os', '', C): ('Taking on off-spin', 'How much faster he scores off off-spinners than off everyone else, against the usual gap.', 'runs per 100 balls', 100, 'Loves it', 'Hates it', 1),
    ('six', 'over', 'slope', 'slope'): ('Late hitting', 'How many more sixes he hits in the 19th over than in the 3rd, against the usual climb.', 'per 100 balls', 100, 'Hits latest', 'Hits earliest', 0, ('over', 2, 18)),
    ('bowled', 'all', '', 'rate'): ('Getting bowled', 'Of his wickets that go to the bowler, how many are bowled.', '%', 100, 'Most often', 'Least often', 0),
    ('four', 'middle', '', 'rate'): ('Fours with the field out', 'Fours from every 100 balls in overs 7 to 15.', 'per 100 balls', 100, 'Most', 'Fewest', 0),
    ('four', 'middle', '', C): ('Finding gaps in the middle', 'Fours in overs 7 to 15 against his fours in the other overs, and against the usual gap.', 'per 100 balls', 100, 'Better in the middle', 'Better either side', 0),
    ('six', 'since_wkt', 'slope', 'slope'): ('Hitting once the dust settles', 'How many more sixes he hits 40 balls after a wicket than one ball after, against the usual climb.', 'per 100 balls', 100, 'Waits, then hits', 'Hits straight away', 0, ('since_wkt', log(1), log(40))),
    ('not out', 'innings', 'innings', 'innings'): ('Still there at the end', 'How much more often he is not out than others in his place in the order.', 'points', 100, 'Most often', 'Least often', 0),
    ('runs', 'powerplay', '', C): ('Powerplay or later?', 'How much faster he scores in the first six overs than afterwards, against the usual gap.', 'runs per 100 balls', 100, 'Powerplay man', 'Better later', 1),
    ('dot', 'over', 'slope', 'slope'): ('Dots late on', 'How many more dots he faces in the 19th over than in the 3rd, against the usual change.', 'per 100 balls', 100, 'Slower at the death', 'Quicker at the death', 0, ('over', 2, 18)),
    ('noball', 'all', '', 'rate'): ('No-balls', 'No-balls in every 100 balls bowled.', 'per 100 balls', 100, 'Most', 'Fewest', 0),
    ('wide', 'all', '', 'rate'): ('Wides', 'Wides in every 100 balls bowled.', 'per 100 balls', 100, 'Most', 'Fewest', 0),
    ('wide', 'to_middle', '', 'rate'): ('Wides to the middle order', 'Wides in every 100 balls to numbers four to seven.', 'per 100 balls', 100, 'Most', 'Fewest', 0),
    ('wide', 'middle', '', 'rate'): ('Wides in the middle overs', 'Wides in every 100 balls in overs 7 to 15.', 'per 100 balls', 100, 'Most', 'Fewest', 0),
    ('wide', 'over', 'slope', 'slope'): ('Wides as the pressure builds', 'How many more wides he bowls in the 19th over than in the 3rd, against the usual climb.', 'per 100 balls', 100, 'Loses his line', 'Keeps his line', 0, ('over', 2, 18)),
}
# The stats people quote, in the order the page lists them if nothing separates them.
KNOWN = {
    'bat': [('strike rate', 'Strike rate'), ('boundaries per ball', 'Boundaries'), ('dots', 'Dot balls'), ('sixshare', 'Sixes per boundary'), ('two', 'Twos and threes'), ('average', 'Average'),
            ('not out', 'Not-outs'), ('strike share', 'Share of the strike'), ('out under 10', 'Out under 10'), ('duck', 'Ducks'), ('30 to 50', 'Thirties into fifties'), ('50 to 100', 'Fifties into hundreds'),
            ('run out', 'Getting run out'), ('partner run out', 'Running partners out'), ('form', 'Form: one innings to the next')],
    'bowl': [('dots', 'Dot balls'), ('economy', 'Economy rate'), ('wide', 'Wides'), ('noball', 'No-balls'), ('maidens', 'Maidens'), ('big overs', 'Expensive overs'), ('wicketless', 'Going wicketless'),
             ('balls per wicket', 'Strike rate (balls a wicket)'), ('bowling average', 'Average'), ('three-fors', 'Three or more wickets'), ('five-fors', 'Five or more wickets'),
             ('bowled', 'Hitting the stumps'), ('lbw', 'Leg before'), ('form', 'Form: one innings to the next')],
}
# Sayings: words, role, (what, when) against the rest of the same man's balls, or a stat of whole innings.
FAMOUS = [
    ('He’s better in a chase', 'bat', 'net', 'chasing'), ('He’s the man for a crisis (three down early)', 'bat', 'net', 'collapse'), ('He finishes tight chases', 'bat', 'net', 'tight_finish'),
    ('He’s a fourth-innings player', 'bat', 'net', 'inn4'), ('He gets nervous in the nineties', 'bat', 'wkt', 'nineties'), ('He turns fifties into hundreds', 'bat', '50 to 100', 'innings'),
    ('He’s in form', 'bat', 'form', 'innings'), ('He bounces back from a duck', 'bat', 'net', 'after_duck'), ('He only scores at home', 'bat', 'net', 'home'), ('He’s rusty after a break', 'bat', 'net', 'rusty'),
    ('He gives it away just after fifty', 'bat', 'wkt', 'after50'), ('He gets out early', 'bat', 'wkt', 'bf0'), ('He gets out to spin', 'bat', 'wkt', 'v_spin'), ('He gets out to left-arm quicks', 'bat', 'wkt', 'v_lf'),
    ('He scores slowly off spin', 'bat', 'runs', 'v_spin'), ('He starts slowly', 'bat', 'runs', 'bf0'), ('He follows one boundary with another', 'bat', 'bound', 'aft_bound'), ('Three dots in a row and he’s stuck', 'bat', 'runs', 'aft_dot3'),
    ('He strikes in his first over', 'bowl', 'wkt', 'bw_first'), ('He breaks partnerships', 'bowl', 'wkt', 'stand_long'), ('He gets one, then another straight away', 'bowl', 'wkt', 'bw_struck'),
    ('He gets good batters out', 'bowl', 'wkt', 'to_top'), ('He cleans up the tail', 'bowl', 'wkt', 'to_tail'), ('He takes wickets with the new ball', 'bowl', 'wkt', 'new_ball'), ('He takes wickets in the powerplay', 'bowl', 'wkt', 'powerplay'),
    ('He’s a fourth-innings bowler', 'bowl', 'wkt', 'inn4'), ('Hit him for four and he strikes back', 'bowl', 'wkt', 'bw_hit'), ('He only takes wickets at home', 'bowl', 'wkt', 'home'), ('He’s hard to hit at the death', 'bowl', 'runs', 'death'),
    ('He bowls better on Tuesdays (a joke, as a check)', 'bowl', 'net', 'z_tuesday'),
]

WHATS = dict(runs='Runs', bound='Boundaries', four='Fours', six='Sixes', dot='Dot balls', one='Singles', two='Twos and threes', hard='Ones turned into twos', running='Runs without boundaries',
             sixshare='Sixes per boundary', net='Runs less the cost of wickets', caught='Caught', bowled='Bowled', lbw='Leg before', stumped='Stumped', wide='Wides', noball='No-balls')
SIDES = dict(v_rf='right-arm seam', v_lf='left-arm seam', v_os='off-spin', v_ls='leg-spin', v_la='left-arm spin', v_pace='seam', v_spin='spin', v_leftarm='left-armers')
WHENS = dict(
    all='all balls', new_ball='first 15 overs', overs_15_40='overs 16 to 40', old_ball='overs 41 to 80', second_new='second new ball', late='after 95 overs', inn1='first innings', inn2='second innings',
    inn3='third innings', inn4='fourth innings', second_dig='second time round', behind='over 100 behind', level='sides within 100', ahead='over 100 ahead', trail_big='over 250 behind',
    powerplay='powerplay', middle='middle overs', death='death overs', first2='first two overs', last2='last overs', chasing='chasing', ask_low='chasing at an easy rate', ask_fair='chasing at a fair rate',
    ask_high='chasing at a steep rate', ask_huge='chasing at a huge rate', tight_finish='tight finishes', down0='none down', down1_3='one to three down', down4_6='four to six down', down7='seven or more down',
    collapse='three down early', ball1='first ball of the over', ball6='last ball of the over', ball1_2='first two balls of the over', ball5_6='last two balls of the over', bf_first='batter’s first ball',
    set_='batter well set', off_mark='batter yet to score', thirties='batter in his thirties', forties='batter in his forties', after50='batter just past fifty', past50='batter past fifty', eighties='batter in his eighties',
    nineties='batter in his nineties', after100='batter just past a hundred', aft_dot='after a dot ball', aft_dot2='after two dots', aft_dot3='after three dots', aft_four='after a four', aft_six='after a six',
    aft_bound='after a boundary', aft_one='after a single', dry='long after a boundary', aft_wkt1='just after a wicket', aft_wkt6='in the over after a wicket', aft_wkt12='in the two overs after a wicket',
    stand_long='long after a wicket', aft_big='after an expensive over', aft_quiet='after a quiet over', p_new='new partner', p_set='partner well set', p_tail='batting with the tail', p_top='partner from the top three',
    p_ahead='partner well ahead of him', p_behind='partner well behind him', bw_first='bowler’s first over', bw_new_spell='first over of a spell', bw_tired='long spells', bw_late='late in a bowler’s day',
    bw_got1='bowler has a wicket', bw_got2='bowler has two wickets', bw_hit='bowler just hit for a boundary', bw_dotted='after the bowler’s dot ball', bw_struck='bowler has just struck', bw_extra='after a wide or no-ball',
    bw_costly='bowler being hit', toss='won the toss', home='at home', away='away', asia='in Asia', to_top='to the top three', to_middle='to numbers four to seven', to_tail='to the tail', to_new='to new batters',
    busy='three days’ rest or fewer', rusty='after two months off', after_duck='after a duck', after_fail='after a failure', after_fifty='after a fifty')
RISES = dict(bf='the longer the batter is in', over='as the overs go by', down='as wickets fall', partner_bf='the longer his partner is in', bowler_balls='the more the bowler has bowled', spell='as the spell goes on',
             year='as the years go by', pos='down the order', since_wkt='the longer since a wicket', since_bound='the longer since a boundary', lead='as the lead grows', ask='as the asking rate climbs',
             opp_runs='against freer scorers and dearer bowlers', opp_wkt='against easier wickets and better bowlers', pitch_runs='on quicker-scoring days', pitch_wkt='on days when wickets fall')
CUTS = dict(TEST=(0, 10, 30, 60, 100, 150), ODI=(0, 10, 20, 40, 60, 100), T20=(0, 5, 10, 20, 30, 45))
BANDS = [('Fours and sixes', 'bound four six sixshare'), ('Singles, twos and threes', 'one two hard running'), ('Runs', 'runs'), ('Dot balls', 'dot'), ('Runs less the cost of wickets', 'net'), ('Wides and no-balls', 'wide noball'),
         ('Getting out, or getting him out', 'wkt'), ('How he’s out, or how he gets them', 'caught bowled lbw stumped')]


def label(g, r, what, when, within, how):
    """A stat in plain words, for the chart."""
    def at(w):
        if w in SIDES:
            return f'v {SIDES[w]}'
        if w[:2] == 'bf' and w[2:].isdigit():
            i, cut = int(w[2:]), CUTS[g]
            return f'batter’s first {cut[1]} balls' if i == 0 else f'batter’s balls {cut[i] + 1} to {cut[i + 1]}' if i < 5 else f'batter past {cut[5]} balls'
        return WHENS[w]
    name = WHATS.get(what) or ('Getting out' if r == 'bat' else 'Wickets') if what in WHATS or what == 'wkt' else dict(KNOWN[r]).get(what, what[0].upper() + what[1:])
    if how == 'innings':
        return name
    if how == 'slope':
        return f'{name}, {RISES[when]}'
    if how == 'streak':
        return f'{name}: one straight after another'
    if how == 'spread':
        return f'{name}: how much his matches differ'
    return f'{name}: {at(when)}' + (f', {at(within)}' if within else '') + (', against the rest' if how == C else '')


def tables(out):
    """Every candidate, with the discovery men (D_), the held-out men (C_) and everybody (A_) side by side."""
    t = {}
    for g in FORMATS:
        for r in ROLES:
            a, d, c = (pd.read_parquet(out / f'{g}_{r}{s}.parquet') for s in ('_all', '', '_held_out'))
            assert (a[KEY].values == d[KEY].values).all() and (a[KEY].values == c[KEY].values).all()
            a = pd.concat([a, d[['D_t', 'D_next', 'balls_a_match']], c[['C_t', 'C_next']]], axis=1)
            a['ok'] = (a.D_t > 3) & (a.C_t > 2) & (a.D_next > 1.64) & (a.C_next > 1.64)      # repeats in both sets of men, and next year
            worth = a.per_ball * a.A_tau2 / a.A_sig2
            a['half'] = 1 / worth.where(worth > 0)
            a['least'] = a.A_sig2 / (a.A_tau2.clip(0) + 1.645 * a.A_se) / a.per_ball         # if the spread were as big as the data allow
            a['left'] = (a.A_avsr_tau2 / a.A_tau2).clip(0, 1)
            t[g, r] = a
    return t


def two(x):
    """Two figures are all this deserves."""
    if not np.isfinite(x):
        return None
    n = 10 ** max(int(np.floor(np.log10(abs(x)))) - 1, 0)
    return int(round(x / n) * n)


def rungs(out, t, ladders):
    pages = {}
    for g in FORMATS:
        for r in ROLES:
            lad = next(x for x in ladders['groups'] if (x['group'], x['who']) == (g, r))['rungs']
            m = json.loads((out / f'{g}_{r}_men.json').read_text())
            z = np.load(out / f'{g}_{r}_men.npz')
            balls = np.array(m['men']['balls'])
            a = t[g, r].set_index(KEY)
            shown, est, spread = [], [], []
            for j, x in enumerate(lad):
                if x['verdict'] != 'confirmed':
                    continue
                k = tuple(x[q] for q in KEY)
                row, name = a.loc[k], NAMES[k[1:]]
                d, i = z['d'][:, j], z['i'][:, j]
                tau2, noise = row.A_tau2, row.A_sig2 / np.maximum(i, 1e-9)
                keep = tau2 / (tau2 + noise)                         # how much of what was seen to believe
                e, s = keep * (d - row.A_mean), np.sqrt(tau2 * (1 - keep))
                times = name[3]
                if len(name) > 7:                                    # a slope, made into a difference between two moments
                    q, lo, hi = name[7]
                    times *= (hi - lo) / m['x'][q][1]
                usual = m['usual'][j] * times
                big = np.flatnonzero(balls >= FOR_LEADERS[g][r])
                rate = bool(k[4] == 'rate' and usual + e[big].min() * times > 0)     # rare things are shown as so many more or fewer than usual
                usual = usual if rate else 0
                order = big[np.argsort(-e[big])]

                def man(p):
                    v, w = usual + e[p] * times, 1.645 * s[p] * times
                    return dict(p=int(p), v=round(float(v), 2), lo=round(float(max(v - w, 0) if rate else v - w), 2), hi=round(float(v + w), 2))
                shown.append(dict(name=name[0], says=name[1], unit=name[2], often=k[4] == 'rate', top=name[4], bottom=name[5], site=name[6], rate=rate, usual=round(usual, 2), sd=round(float(np.sqrt(tau2) * times), 3),
                                  half=two(row.half), games=two(row.half / row.balls_a_match), held=x['C']['t'], next=round(float(row.C_next), 1), left=round(float(row.left), 2),
                                  most=[man(p) for p in order[:5]], least=[man(p) for p in order[::-1][:5]]))
                est.append(e / np.sqrt(tau2))
                spread.append(s / np.sqrt(tau2))
            men = m['men']
            body = dict(rungs=[dict(name=s['name']) for s in shown], names=men['name'], ids=men['id'], first=men['first'], last=men['last'], balls=men['balls'], least=FOR_LEADERS[g][r],
                        e=[[int(round(100 * v)) for v in x] for x in est], s=[[int(round(100 * v)) for v in x] for x in spread])
            (DATA / f'men-{g}-{r}.json').write_text(json.dumps(body, separators=(',', ':'), ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
            for s in shown:
                for q in s['most'] + s['least']:
                    q['name'], q['years'] = men['name'][q['p']], f"{men['first'][q['p']]}–{str(men['last'][q['p']])[2:]}"
            pages[f'{g}-{r}'] = dict(rungs=shown, tried=int((t[g, r].family != 'nonsense').sum()), repeat=int((t[g, r].ok & (t[g, r].family != 'nonsense')).sum()), men=len(balls), least=FOR_LEADERS[g][r], matches=m['matches'],
                                     balls=m['balls'], through=m['through'], game=round(float(t[g, r].balls_a_match.iloc[0]), 1), longest=int(balls.max()), longest_name=men['name'][int(balls.argmax())])
    return pages


def known(t):
    out = {}
    for (g, r), a in t.items():
        rows = []
        for what, label in KNOWN[r]:
            x = a[(a.what == what) & (a.when.isin(['innings', 'all'])) & ((a.within == 'innings') | (a.how == 'rate'))]
            if not len(x):
                continue
            x = x.iloc[0]
            rows.append(dict(name=label, ok=bool(x.ok), half=two(x.half) if x.ok else None, least=two(x.least), games=two((x.half if x.ok else x.least) / x.balls_a_match), left=round(float(x.left), 2)))
        out[f'{g}-{r}'] = sorted(rows, key=lambda q: (not q['ok'], q['half'] or q['least']))
    return out


def famous(t, base):
    rows = []
    for words, r, what, when in FAMOUS:
        cells = {}
        for g in FORMATS:
            a = t[g, r]
            x = a[(a.what == what) & (a.when == when) & (a.how.isin([C, 'innings'])) & (a.within.isin(['', 'innings']))]
            if len(x):
                x = x.iloc[0]
                cells[g] = dict(ok=bool(x.ok), t=[round(float(x.D_t), 1), round(float(x.C_t), 1)], least=two(x.least), half=two(x.half) if x.ok else None,
                                beyond=round(float(x.left), 2), longest=base[f'{g}-{r}']['longest'])
        rows.append(dict(words=words, who=r, cells=cells))
    return rows


def law(t):
    """The comparisons of a man with himself, by what is counted. lit: the places, in the order the machine wrote them, of those that repeat."""
    a = pd.concat(t.values())
    a = a[(a.how == C) & (a.family != 'nonsense')]
    rows = []
    for name, whats in BANDS:
        row = dict(name=name)
        for r in ROLES:
            ok = a[a.what.isin(whats.split()) & (a.who == r)].ok.values
            row[r] = dict(n=len(ok), lit=np.flatnonzero(ok).tolist())
        rows.append(row)
    assert sum(x[r]['n'] for x in rows for r in ROLES) == len(a)
    return rows


def chart(t, ladders):
    """Every stat that repeats: how many balls it takes, how much of it average and strike rate miss, and what it is."""
    groups = {}
    for (g, r), a in t.items():
        lad = {tuple(x[k] for k in KEY[1:]): x for x in next(x for x in ladders['groups'] if (x['group'], x['who']) == (g, r))['rungs'] if x['verdict'] == 'confirmed'}
        rows = []
        for x in a[a.ok & (a.family != 'nonsense')].itertuples():
            k = (x.what, x.when, x.within, x.how)
            rows.append([int(round(100 * np.log10(x.half))), int(round(100 * x.left)), NAMES[k][0] if k in lad else label(g, r, *k), int(k in lad)])
        groups[f'{g}-{r}'] = sorted(rows)
    return groups


def pair_rows(out):
    """One man against another, matches in different years apart: runs, then wickets, as a share of what is usual."""
    asked = [('The bowler he’s facing', 'one bowler, years apart'), ('… beyond what sort of bowler he is', 'one bowler, for his type, years apart'), ('His partner', 'one partner, years apart'),
             ('For a bowler: who has the other end', 'one other end, years apart')]
    rows = {g: {(x['asked'], x['what']): x for x in json.loads((out / f'{g}_pairs.json').read_text())} for g in FORMATS}
    many = {g: x['one bowler, years apart', 'runs'] for g, x in rows.items()}
    cell = lambda x: dict(t=round(x['t'], 1), size=round(100 * x['sd'] / x['base'], 1), most=round(100 * x['most'] / x['base'], 1), half=two(x['half']) if x['half'] > 0 else None)
    return dict(rows=[dict(name=n, cells={g: dict(runs=cell(rows[g][k, 'runs']), wkt=cell(rows[g][k, 'wkt'])) for g in FORMATS}) for n, k in asked],
                pairs={g: int(x['units']) for g, x in many.items()}, balls={g: int(round(x['balls'])) for g, x in many.items()},
                planted={g: [round(rows[g]['planted 10%, years apart', 'runs']['t'], 1), round(rows[g]['planted 20%, years apart', 'wkt']['t'], 1)] for g in FORMATS})


def picture(rows, cell=4.8, across=200):
    """The home page's picture: a speck for every question about batters, lit if the answer repeats."""
    y, back, lit = 0, [], []
    for x in rows:
        n, deep = x['bat']['n'], -(-x['bat']['n'] // across)
        if n:
            back.append(f'<path d="M0 {y * cell:.1f}h960v{(n // across) * cell:.1f}h{(n % across - across) * cell:.1f}v{cell if n % across else 0}H0z"/>')
            lit += [f'M{i % across * cell:.1f} {(y + i // across) * cell:.1f}h4v4h-4z' for i in x['bat']['lit']]
            y += deep + .5
    top = (540 - y * cell) / 2
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><defs><pattern id="s" width="4.8" height="4.8" patternUnits="userSpaceOnUse"><rect width="3.4" height="3.4" fill="#2a3b52"/></pattern></defs>'
            f'<rect width="960" height="540" fill="#0d1826"/><g transform="translate(0 {top:.1f})"><g fill="url(#s)">{"".join(back)}</g><path fill="#ffc46b" d="{"".join(lit)}"/></g></svg>\n')


def main(out):
    t = tables(out)
    ladders = json.loads((DATA / 'ladders-held-out.json').read_text())
    pages = rungs(out, t, ladders)
    coins = {k: v for k, v in zip(('n', 't3'), np.sum([[len(z), ((z.D_t > 3) & (z.C_t > 2)).sum()] for z in
             (pd.read_parquet(out / f'{g}_{r}_nonsense.parquet').query('how == @C') for g in FORMATS for r in ROLES)], 0).tolist())}
    every = pd.concat([a[a.family != 'nonsense'] for a in t.values()])
    rep = every[every.ok]
    lad = [r for g in ladders['groups'] for r in g['rungs']]
    total = dict(tried=len(every), repeat=len(rep), same=int((rep.left < .2).sum()), balls=sum(pages[f'{g}-bat']['balls'] for g in FORMATS), matches=sum(pages[f'{g}-bat']['matches'] for g in FORMATS),
                 rungs=len(lad), confirmed=sum(r['verdict'] == 'confirmed' for r in lad), held=sum(r['verdict'] != 'failed' for r in lad), coins=coins, through=max(p['through'] for p in pages.values()),
                 pairs=int(((every.how == C)).sum()))
    page = dict(total=total, groups=pages, known=known(t), famous=famous(t, pages), law=law(t), pairs=pair_rows(out))
    clean = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n'
    (DATA / 'page.json').write_text(clean(page), encoding='utf-8', newline='\n')
    (DATA / 'map.json').write_text(clean(chart(t, ladders)), encoding='utf-8', newline='\n')
    (DATA.parent / 'home/stat-machine.svg').write_text(picture(page['law']), encoding='utf-8', newline='\n')
    print(json.dumps(total))


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--out', required=True, type=Path)
    main(a.parse_args().out)
