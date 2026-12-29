"""Who is who across the pages: data/players/links.json, so a page about a player can link to him on the others.

    python scripts/player_links.py        # build.py does this too, so the links follow every refresh

The pages name men in two ways ("Virat Kohli", "V Kohli") and there are namesakes. The Selectors has both a short name and an ID and Match
Winners an ID and a full name, so those two are joined by ID. The other pages carry only the short name, and a man is joined to them only if
nobody shares that name (data/players/shared_names.json, or two men in one of our own files), and he played for the same country there.
Anyone who can't be placed for certain gets no link. A wrong link is worse than none."""
import json, re, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import packed
import who_is_who

ROOT = Path(__file__).resolve().parents[1]
read = lambda f: packed.loads((ROOT / 'data' / f'{f}.json').read_text(encoding='utf-8'))
NATIONS = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
FORMATS = ('TEST', 'ODI', 'T20I')


def slug_of(name):
    """His address on Match Winners, as assets/wins-core.js makes it."""
    plain = re.sub("[\u0300-\u036f]", '', unicodedata.normalize('NFD', name)).lower().replace('’', '').replace("'", '')
    return re.sub('[^a-z0-9]+', '-', plain).strip('-')


def lab(file):
    """{name: (balls batting, balls bowling, first year, last year, sides)} from one of Player Lab's files."""
    d, out = read(file), {}
    day, a, b = (d['match_cols'].index(k) for k in ('date', 't1', 't2'))
    for i, job in enumerate(('bat', 'bowl')):
        p, m, t, balls = (d[f'{job}_cols'].index(k) for k in ('p', 'm', 't', 'balls'))
        for row in d[job]:
            x = out.setdefault(d['players'][row[p]], [0, 0, 9999, 0, set()])
            year = int(d['matches'][row[m]][day][:4])
            x[i] += row[balls]
            x[2], x[3] = min(x[2], year), max(x[3], year)
            x[4].add(d['teams'][row[t]])
    return out


def ties(men):
    """{his ID on The Selectors and The Scout: his ID on Match Winners}, for the few joined by hand (who_is_who.py) whom Match Winners had already under the other"""
    return {k: f'c:{c}' for c, k in who_is_who.load()['scorecards'].items() if k not in men and f'c:{c}' in men}


def people():
    """Everyone the pages know, joined where that is certain: ({ID: man}, find). scripts/player_file.py starts from the same men."""
    wins, picks = read('wins/players'), read('selectors/players')
    shared = set(read('players/shared_names')) | {n for n, k in Counter(p[0] for p in picks).items() if k > 1}
    men, slugs = {}, set()                              # ID: what we know of him
    for p in wins['players']:
        first, slug = min(f[1] for f in p[3].values()), slug_of(p[1])
        slug = f'{slug}-{first}' if slug in slugs else slug
        slugs.add(slug)
        men[p[0]] = dict(id=p[0], full=p[1], sides={wins['teams'][t] for t in p[2]}, last=max(f[2] for f in p[3].values()), wins=slug)
    tied = ties(men)
    for short, i, runs in picks:
        m = men.setdefault(tied.get(i, i), dict(id=tied.get(i, i), sides=set(), last=0))
        m['short'] = short
        m['sides'] |= {r[0].split('-', 1)[1].replace('-', ' ') for r in runs}
        m['last'] = max([m['last']] + [r[3] for r in runs])
        best = max(runs, key=lambda r: r[1])
        m['picks'] = f'{best[0].split("-")[0]}/{i}'
    by_short, by_full = defaultdict(list), defaultdict(list)
    for m in men.values():
        if 'short' in m: by_short[m['short']].append(m)
        if 'full' in m:
            for s in m['sides']: by_full[m['full'], s].append(m)

    for name, i in who_is_who.load()['also'].items():   # the name the ball-by-ball has for him, where his scorecards have another
        if i in men and name not in by_short:
            men[i].setdefault('full', men[i].get('short', name))
            men[i]['short'] = name
            by_short[name].append(men[i])

    def find(name, sides, first=0):
        """The man with this short name, a new entry if none of ours has it, or None if we can't be sure."""
        if name in shared or '(' in name:
            return None
        if name not in by_short:
            m = men['n:' + name] = dict(id='n:' + name, short=name, sides=set(sides) & NATIONS, last=0)
            by_short[name].append(m)
            return m
        m = by_short[name][0]
        elsewhere = set(sides) & NATIONS and m['sides'] and not set(sides) & m['sides']
        return None if elsewhere or m['last'] and first > m['last'] + 8 else m

    for file, key, fmt in (('tests/tests_matchlevel', 'tests', 'TEST'), ('white-ball/wb_ml_T20I', 'lab', 'T20I'), ('white-ball/wb_ml_ODI', 'lab', 'ODI'), ('white-ball/wb_ml_IPL', 'lab', 'IPL')):
        for name, (bat, bowl, first, last, sides) in lab(file).items():
            if fmt != 'IPL' and name in by_short and not sides & by_short[name][0]['sides'] and by_short[name][0]['sides']:
                continue                                # a namesake from another country
            m = find(name, set() if fmt == 'IPL' else sides, first)
            if not m or bat + bowl < 60:
                continue
            role = 'bat' if bat >= bowl else 'bowl'
            m.setdefault('formats', {})[fmt] = name
            if key == 'tests':
                m['tests'] = role
            elif bat + bowl > m.get('balls', 0):        # one link to the white-ball Player Lab, for the format he's faced and bowled most in
                m['balls'], m['lab'] = bat + bowl, [role, fmt]
    for file, key in (('one-cricket/bowlers', 'bowls'), ('settle/settle', 'bats')):
        people = read(file)['players']
        twice = {n for n, k in Counter(p[0] for p in people).items() if k > 1}
        for p in people:
            m = p[0] not in twice and find(p[0], {p[1]} if p[1] else set(), p[3])
            if m: m[key] = 1
    for fmt in ('test', 'odi', 't20i'):
        for p in read(f'careers/{fmt}')['men']:
            found = by_full.get((p[0], p[1])) or [m for m in by_short.get(p[0], []) if p[0] not in shared and p[1] in m['sides']]
            if len(found) == 1:
                found[0].setdefault('careers', []).append([fmt, p[0]])          # his name there can differ from one format to the next
    for g in ('test-bat', 'test-bowl', 'odi-bat', 'odi-bowl'):                   # Cricket Twins goes by the same IDs; the group he has played most in
        for p in read(f'twins/{g}')['men']:
            if p[0] in men and p[6] > men[p[0]].get('twin_n', 0):
                men[p[0]].update(twin=f'{g}/{p[0]}', twin_n=p[6])
    for g in read('lost-years/lost')['gaps']:                                   # the same IDs as Match Winners; a man only it knows has nobody to link to
        if g['id'] in men and ('R' in g or 'W' in g):
            men[g['id']]['lost'] = g['id']
    s = read('scout/scout')                                                     # the same IDs again
    for k in [*s['men'], *(r[0] for r in s['unknown'])]:
        if tied.get(k, k) in men:
            men[tied.get(k, k)]['scout'] = k
    taken = set()                                                              # his address in The Player File: the one on Match Winners if he's there
    for k in sorted(men, key=lambda k: ('wins' not in men[k], k)):
        m = men[k]
        slug = m.get('wins') or slug_of(m.get('full') or m['short']) or 'player'
        for more in ('', *sorted(m['sides'])[:1], k.split(':')[1]):
            if slug + (more and '-' + slug_of(more)) not in taken:
                m['file'] = slug + (more and '-' + slug_of(more))
                break
        taken.add(m['file'])
    return men, find


def by_id():
    """{every ID he may go by: man}: people(), and the few joined by hand under their other ID too. For looking a man up, not for going through them."""
    men, _ = people()
    return {**men, **{k: men[c] for k, c in ties(men).items()}}


def build():
    men, _ = people()
    pages = lambda m: sum(k in m for k in ('scout', 'twin', 'lost', 'wins', 'picks', 'tests', 'lab', 'bowls', 'bats', 'careers'))
    # [full name, short name, address in Match Winners, The Selectors, Tests role, white-ball role and format, One Cricket, Getting In, format and name in Career Forecasts, group and ID in Cricket Twins, The Lost Years, The Scout, The Player File]
    rows = [[m.get('full', 0), m.get('short', 0), m.get('wins', 0), m.get('picks', 0), m.get('tests', 0), m.get('lab', 0), m.get('bowls', 0), m.get('bats', 0),
             m.get('careers', 0), m.get('twin', 0), m.get('lost', 0), m.get('scout', 0), m['file']] for m in men.values() if pages(m) > 1]
    return sorted(rows, key=lambda r: (r[0] or r[1], str(r[1]), str(r[3])))


def write():
    rows = build()
    out = ROOT / 'data/players/links.json'
    out.write_text('[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows) + ']\n', encoding='utf-8', newline='\n')
    return rows, out


if __name__ == '__main__':
    rows, out = write()
    print(f'{len(rows):,} men on two pages or more, {out.stat().st_size / 1024:.0f} KB')
    for who in ('Virat Kohli', 'Joe Root', 'Jasprit Bumrah', 'Muthiah Muralidaran', 'Suryakumar Yadav'):
        print([r for r in rows if r[0] == who])
