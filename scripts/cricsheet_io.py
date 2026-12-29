"""Read Cricsheet match JSON from an extracted folder or straight from the downloaded ZIP archive.

Four things every white-ball script shares live here so they cannot drift apart:

* `eligible(info, fmt)`: which men's matches the white-ball models use. IPL: all. T20Is and ODIs: both sides ICC full members,
  or any match of an ICC (men's) World Cup, whoever played.
* `matches(src)`: for a ZIP it also reads the ZIP's twin in a `supplemental` folder beside it (written by
  `load_supplemental.py`: the Afghanistan internationals Cricsheet withholds), so every script sees the same matches.
* `matches()` puts right the results and balls we know to be wrong (put_right.py), and gives each man his own ID where Cricsheet, or our Afghanistan file, has mixed two men (who_is_who.py).
"""
import glob
import json
from pathlib import Path
from zipfile import ZipFile

from put_right import put_right
from who_is_who import load as who_is_who, right_ids

FULL_MEMBERS = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan',
                'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
# Cricsheet's names for the men's World Cup finals tournaments (not qualifiers, regional finals or League 2).
ICC_WORLD_CUP_EVENTS = {'ICC Cricket World Cup', 'ICC World Cup', 'World Cup',
                        "ICC Men's T20 World Cup", 'ICC World Twenty20', 'World T20'}


def event_name(info):
    event = info.get('event')
    return (event.get('name', '') if isinstance(event, dict) else str(event or '')).strip()


def eligible(info, fmt):
    """True when a men's match belongs in the white-ball models of `fmt` ('IPL', 'T20I' or 'ODI'). Gender and the T20/ODI
    match type are checked by the caller."""
    if fmt == 'IPL':
        return True
    teams = info.get('teams', [])
    return len(teams) == 2 and ((teams[0] in FULL_MEMBERS and teams[1] in FULL_MEMBERS) or event_name(info) in ICC_WORLD_CUP_EVENTS)


def _zip_matches(path):
    with ZipFile(path) as archive:
        for name in sorted(n for n in archive.namelist() if n.endswith('.json')):
            yield Path(name).stem, right_ids(put_right(name, json.loads(archive.read(name))))


def matches(src, supplemental=True):
    """Yield (file stem, parsed match) in file-name order, one match in memory at a time. For a ZIP, the matches of
    `<its folder>/supplemental/<same file name>` follow, when that file exists."""
    src = str(src)
    if src.lower().endswith('.zip'):
        yield from _zip_matches(src)
        twin = Path(src).parent / 'supplemental' / Path(src).name
        if supplemental and twin.exists():
            yield from _zip_matches(twin)
        return
    for path in sorted(glob.glob(src + '/*.json')):
        with open(path, encoding='utf-8') as source:
            yield Path(path).stem, right_ids(put_right(path, json.load(source)))


def named():
    """{scorecard id: name} for the men Kaggle's list of players leaves out (scripts/unnamed.py found them by their figures)."""
    return {f'k:{i}': m['name'] for i, m in who_is_who()['named'].items()}


def link_by_name(link, K, C, knames, cnames, pairs, days, gap=8):
    """The men link_ids() can't join because no innings of theirs is on both files, or none was theirs alone: Afghans, whose matches Cricsheet
    withholds, and men with a Test or two before the scorecards end. A Cricsheet man nobody has claimed is taken for the scorecard man with his
    surname and country if a full first name is the same or an initial fits, if neither has another candidate, if they never met in one match,
    and if no more than `gap` years lie between them. K and C are lists of tables with mk, pid and team, and `days` is
    {mk: 'YYYY-MM-DD'}. Returns the new links only."""

    def men(tables, names, skip, back=None):
        out = {}
        for d in tables:
            for mk, pid, team in zip(d.mk, d.pid, d.team):
                if pid in skip or not names.get(pid) or ' ' not in names[pid]:
                    continue
                x = out.setdefault(pid, (set(), set(), set()))
                x[0].add((back or {}).get(mk, mk))
                x[1].add(team)
                x[2].add(int(days[mk][:4]))
        return out

    def same(c, k):
        (cg, cs), (kg, ks) = (n.replace('-', ' ').rsplit(' ', 1) for n in (c, k))
        if cs.lower() != ks.lower():
            return False
        return cg[0] == kg[0] if cg.isupper() or kg.isupper() else cg.lower() == kg.lower()

    c, k = men(C, cnames, set(link), pairs), men(K, knames, set(link.values()))
    far = lambda a, b: min(a[2]) > max(b[2]) + gap
    fits = {i: [j for j, y in k.items() if x[1] & y[1] and not x[0] & y[0] and not far(x, y) and same(cnames[i], knames[j])] for i, x in c.items()}
    claims = {}
    for i, js in fits.items():
        for j in js:
            claims.setdefault(j, []).append(i)
    return {i: js[0] for i, js in fits.items() if len(js) == 1 and len(claims[js[0]]) == 1}


def namesakes(played):
    """Two men with one name must not become one man in tables kept by name. `played` is a list of (match, year, {name: id}); the man with more
    matches keeps the name and the other gets the year of his first match after it: {(match, name): 'Shahadat Hossain (2023)'}."""
    seen = {}
    for mid, year, people in played:
        for name, pid in people.items():
            seen.setdefault(name, {}).setdefault(pid, []).append((year, mid))
    out = {}
    for name, ids in seen.items():
        for pid in sorted(ids, key=lambda p: (-len(ids[p]), min(ids[p]), p))[1:]:
            out.update({(mid, name): f'{name} ({min(ids[pid])[0]})' for _, mid in ids[pid]})
    return out
