"""Who played with whom: every team in every men's Test, ODI and T20 international on file, one ID per man. For Six Degrees of Bradman.

    python scripts/heavy.py scripts/degrees_data.py [RAW]        # RAW: the folder with Cricsheet's zips and supplemental/ (or CRICKET_RAW). Writes .refresh/degrees/table.json

Tests from 1877 and ODIs from 1971 come from the scorecards in data/baselines (complete to March 2024), and Cricsheet's files since. T20 internationals are all
Cricsheet's, with the Afghanistan matches it withholds. A man's Cricsheet ID and his scorecard ID are joined by his figures and then by his name, as on the
other pages (hist_odi.link_ids, cricsheet_io.link_by_name, data/players/who_is_who.json). A team is the men named in the eleven, and any substitute who batted or bowled.
What's missing is counted from the official match numbers.

Cricsheet's register now and then gives two men one ID, and here that would be a bridge between countries that never was. Those we know of are in
data/players/who_is_who.json, and matches() has put them right. Any other ID that looks like two men (who_is_who.looks_like_two and clashes) is listed as NEW, and
test_degrees.py fails until somebody has looked at him.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import link_by_name, matches, named  # noqa: E402
import every_ball  # noqa: E402
import hist_odi  # noqa: E402
import hist_tests  # noqa: E402
import who_is_who  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.refresh' / 'degrees'
UNLISTED = {'k:442': 'Jack MacBryan'}          # he never batted or bowled in a Test, so the list of names skips him


def cricsheet(path, skip):
    """[(key, date, number, venue, (side, side), ({id}, {id}))] and {id: name}; skip: keys the scorecards have."""
    out, names, seen = [], {}, set()
    for stem, d in matches(path):
        i = d['info']
        if i.get('gender') != 'male' or len(i.get('teams', [])) != 2:
            continue
        who, key = i.get('registry', {}).get('people', {}), (i['dates'][0], frozenset(i['teams']))
        teams = []
        for t in i['teams']:
            ids = set()
            for n in i.get('players', {}).get(t, []):
                p = f'c:{who.get(n, n)}'
                ids.add(p)
                names[p] = n.removesuffix(f' ({t})')
            teams.append(ids)
        if f'c:{stem}' in skip or (key[0], key[1], frozenset(names[p].split()[-1] for p in teams[0] | teams[1])) in seen:          # Cricsheet has it now, and so has the supplement
            continue
        seen.add((key[0], key[1], frozenset(names[p].split()[-1] for p in teams[0] | teams[1])))
        out.append((f'c:{stem}', i['dates'][0], i.get('match_type_number'), i.get('venue') or '', tuple(i['teams']), tuple(teams)))
    return out, names


ALIAS = {'Swaziland': 'Eswatini'}


def leagues(raw, link):
    """(first day, last day, side, IDs) for every league match, where the archives are at hand"""
    out = []
    for path in [raw / 'ipl_json.zip', *sorted((raw / 'leagues').glob('*_male_json.zip'))]:
        for _, d in matches(path) if path.exists() else ():
            i = d['info']
            who = i.get('registry', {}).get('people', {})
            out += [(i['dates'][0], i['dates'][-1], t, {link.get(p, p) for p in (f'c:{who.get(n, n)}' for n in i.get('players', {}).get(t, []))}) for t in i['teams'] if i.get('gender') == 'male']
    return out


def main():
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else every_ball.root()
    OUT.mkdir(parents=True, exist_ok=True)
    cards = pd.read_csv(ROOT / 'data/baselines/wins_field.zip', usecols=['fmt', 'match', 'side', 'player'])
    rows, link, knames, cnames, K, C, pairs_all, days, report = [], {}, {}, {}, [], [], {}, {}, {}
    for fmt, mod, name in (('TEST', hist_tests, 'tests'), ('ODI', hist_odi, 'odis')):
        km, kb, kw, *_, names, _ = mod.load_kaggle(ROOT / 'data/baselines' / f'kaggle_{name}.zip')
        got = mod.load_cricsheet(raw / f'{name}_json.zip')
        cm, cb, cw = got[:3]
        pairs = mod.pair_matches(km, cm)
        pairs = pairs[0] if isinstance(pairs, tuple) else pairs
        more, _ = mod.link_ids(pairs, kb, kw, cb, cw)
        for c, k in more.items():
            if link.get(c, k) != k:
                report.setdefault('links that disagree', []).append((c, link[c], k))
            link.setdefault(c, k)
        knames.update(names), cnames.update(got[-1])
        C += [cb[['mk', 'pid', 'team']], cw[['mk', 'pid', 'team']]]
        pairs_all.update(pairs)
        days.update(zip([*km.key, *cm.key], [*km.date, *cm.date]))
        f = cards[cards.fmt == fmt[0].lower()]
        team = defaultdict(set)
        for m, s, p in zip(f.match, f.side, f.player):
            team[f'k:{m}', s - 1].add(f'k:{p}')
        named_team = {(k, t): i for k, a, b in zip(km.key, km.t1, km.t2) for i, t in enumerate((a, b))}
        extra = Counter()
        for d in (kb, kw):
            for m, p, t in zip(d.mk, d.pid, d.team):
                s = team[m, named_team[m, t]]
                extra[fmt] += p not in s
                s.add(p)
        number = km['odi_no'] if 'odi_no' in km else km[[c for c in km if c.endswith('no')][0]]
        for k, d, n, g, a, b in zip(km.key, km.date, number, km.ground, km.t1, km.t2):
            rows.append([fmt, k, d, int(n), g, a, b, team[k, 0], team[k, 1]])
        K.append(pd.DataFrame([(k, p, t) for k, a, b in zip(km.key, km.t1, km.t2) for s, t in enumerate((a, b)) for p in team[k, s]], columns=['mk', 'pid', 'team']))
        last = km.date.max()
        new, more = cricsheet(raw / f'{name}_json.zip', set(pairs))
        cnames.update(more)
        new = [r for r in new if r[1] > last]
        rows += [[fmt, k, d, n, g, *t, *x] for k, d, n, g, t, x in new]
        report[fmt] = dict(cards=len(km), since=len(new), cards_to=last, subs=extra[fmt])
    t20, more = cricsheet(raw / 't20s_json.zip', set())
    cnames.update(more)
    rows += [['T20I', k, d, n, g, *t, *x] for k, d, n, g, t, x in t20]
    report['T20I'] = dict(cards=0, since=len(t20))
    for r in rows:
        r[5], r[6] = ALIAS.get(r[5], r[5]), ALIAS.get(r[6], r[6])
    rows.sort(key=lambda r: (r[2], r[0], r[1]))
    # men the figures couldn't join: by name and country, never two who met in one match
    more = [(r[1], p, t) for r in rows if r[1][0] == 'c' for t, x in ((r[5], r[7]), (r[6], r[8])) for p in x]
    C.append(pd.DataFrame(more, columns=['mk', 'pid', 'team']))
    days.update({r[1]: r[2] for r in rows})
    knames.update({**named(), **UNLISTED})
    hand = {f'c:{c}': k for c, k in who_is_who.load()['scorecards'].items() if f'c:{c}' in cnames and f'c:{c}' not in link}
    link.update(hand)
    extra = link_by_name(link, K, C, knames, cnames, pairs_all, days)
    link.update(extra)
    report['joined'] = dict(figures=len(link) - len(extra) - len(hand), names=len(extra), hand=len(hand))
    split = Counter()
    for r in rows:
        for i in (7, 8):
            ids = {link.get(p, p) for p in r[i]}
            split['lost'] += len(r[i]) - len(ids)
            r[i] = sorted(ids)
        split['both sides'] += bool(set(r[7]) & set(r[8]))
    rows.sort(key=lambda r: (r[2], r[0], r[1]))
    men = {p for r in rows for p in r[7] + r[8]}
    names = {}
    for p in men:
        names[p] = knames.get(p)
    back = {}
    for c, k in link.items():
        back.setdefault(k, c)
    names = {p: names[p] or cnames.get(p) or cnames.get(back.get(p, '')) for p in men}
    for fmt in ('TEST', 'ODI', 'T20I'):
        x = [r for r in rows if r[0] == fmt]
        top = max(r[3] for r in x[-25:] if r[3])                          # the latest matches' numbers: one from July 2026 says 4931 for 3931
        report[fmt].update(matches=len(x), top=top, missing=top - len(x), first=x[0][2], last=x[-1][2], short=sum(len(r[i]) < 11 for r in x for i in (7, 8)))
    runs = who_is_who.spells([(r[2], r[t], r[i]) for r in rows for t, i in ((5, 7), (6, 8))])
    report['TWO_COUNTRIES'] = [[names[p], *[t for t, *_ in x]] for p, x in runs.items() if len(x) > 1]
    report['SPLIT'] = [m['name'] for m in who_is_who.load()['moved'] if m['mixed'] == 'source, internationals']
    # anyone new who looks like two men: a person has to look, and put him in data/players/who_is_who.json either way. test_degrees.py fails until then
    ok = {link.get(p, p) for q in who_is_who.cleared() for p in (q, f'c:{q}')}
    odd = {p: ' then '.join(f'{t} {a} to {b}' for t, a, b in x) for p, x in runs.items() if len(x) > 1 and who_is_who.looks_like_two(x)}
    days_of = {r[1]: r[2] for r in rows}
    odd.update({p: f'{b} and {c} on {a}' for p, (a, b, c) in who_is_who.clashes([(days_of[r[1]], days_of[r[1]], r[t], r[i]) for r in rows for t, i in ((5, 7), (6, 8))] + leagues(raw, link)).items()})
    report['NEW'] = [f'{p} {names.get(p) or cnames.get(p, "")}: {v}' for p, v in odd.items() if p not in ok]
    # and a man of our Afghanistan files whom only his name joins to his scorecards: the other pages join by figures, or by the list, so there he'd be two men
    ours = set()
    for name in ('odis', 't20s'):
        for _, d in matches(ROOT / f'data/baselines/supplemental/{name}_json.zip', supplemental=False):
            ours |= {f'c:{p}' for p in d['info']['registry']['people'].values()}
    report['NEW'] += [f'{c} {cnames[c]}: {k} by his name alone. Put him under scorecards' for c, k in extra.items() if c in ours]
    report.update(men=len(men), nameless=sum(not n for n in names.values()), check=dict(split))
    (OUT / 'table.json').write_text(json.dumps(dict(report=report, names=names, rows=rows, link=link), ensure_ascii=False), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False)[:9000])


if __name__ == '__main__':
    main()
