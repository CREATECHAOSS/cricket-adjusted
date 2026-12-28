"""The World Test Championship's Tests, deductions and published tables -> data/wtc/cycles.json. By hand, not weekly.

    python scripts/wtc_data.py PAGES      # a folder with the wiki text of the four Wikipedia pages: w2019.txt, w2021.txt, w2023.txt, w2025.txt
                                          # en.wikipedia.org/w/index.php?title=2025–2027_World_Test_Championship&action=raw
                                          # then set READ below to the day

Cricsheet's files don't say which Tests count for the championship, what is still to be played or who was docked points. Wikipedia lists every
Test and cites the ICC's notice for each deduction. Results are NOT taken from here: they come from our own scorecards (wtc.py), matched in
order (the second scorecard of Australia v New Zealand in Australia is their second Test), and the table they make is checked against the
published one (test_wtc.py).

Deductions are the difference between the points a side was given for a Test and what its result is worth. When a side is docked points, or a
Test is moved or called off, run this again or change cycles.json by hand: a deduction is [side, points], and a Test called off gets "off": true.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'wtc' / 'cycles.json'
READ = '2026-12-28'
CODE = dict(AUS='Australia', BAN='Bangladesh', ENG='England', IND='India', NZ='New Zealand', NZL='New Zealand', PAK='Pakistan', SA='South Africa', RSA='South Africa', SL='Sri Lanka', SRI='Sri Lanka', WIN='West Indies', WI='West Indies')
SIDES = sorted(set(CODE.values()))
MONTHS = {m: i + 1 for i, m in enumerate('January February March April May June July August September October November December'.split())}


def plain(s):
    s = re.sub(r'<ref[^>/]*/>|<ref.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'\{\{efn.*?\}\}', '', s, flags=re.S)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    return re.sub(r"'''?|\{\{small\|", '', s).strip()


def side(s):
    c = re.search(r'\{\{ *[Cc]r(?:-rt)?\|([A-Z]+)', s)
    return CODE[c[1]]


def boxes(text):
    """Every {{Cricket match summary}} with the heading it stands under."""
    head = ''
    for m in re.finditer(r'^====+ *(.*?) *====+ *$|\{\{Cricket match summary', text, flags=re.M):
        if m[1] is not None:
            head = plain(m[1])
            continue
        depth, i = 0, m.start()
        while True:
            two = text[i:i + 2]
            if two in ('{{', '}}'):
                depth += 1 if two == '{{' else -1
                i += 2
                if not depth:
                    break
            else:
                i += 1
        yield head, text[m.start():i]


def first_day(s):
    s = plain(s)
    year = re.findall(r'20\d\d', s)
    month = re.search('|'.join(MONTHS), s)
    day = re.match(r'\d+', s)
    y = int(year[0])
    if len(year) == 1 and month[0] == 'December' and 'January' in s:                   # 30 December - 3 January 2027
        y -= 1
    return (f'{y}-{MONTHS[month[0]]:02d}-{int(day[0]):02d}', True) if day else (f'{y}-{MONTHS[month[0]]:02d}-28', False)


def cycle(text, start):
    stage = text[re.search(r'^== *League stage *==', text, flags=re.M).start():re.search(r'^== *Final', text, flags=re.M).start()]
    out, n = [], {}
    for head, b in boxes(stage):
        f = {k: v.strip() for k, v in re.findall(r'^\| *(\w+) *= ?(.*?)(?=^\| *\w+ *=|\}\}\Z)', b, flags=re.S | re.M)}
        two = {side(f['team1']), side(f['team2'])}
        host = min(two, key=lambda t: head.find(t) if t in head else 999)
        assert host in head, head
        away = (two - {host}).pop()
        date, fixed = first_day(f['date'])
        res = plain(f.get('result', ''))
        points = {t: int(v) for t, v in re.findall(rf'({"|".join(SIDES)}) (-?\d+)', plain(f.get('points', '')).replace('−', '-').replace('–', '-'))}
        k = f'{host} v {away}'
        n[k] = n.get(k, 0) + 1
        out.append(dict(date=date, **({} if fixed else dict(month=True)), home=host, away=away, n=n[k], venue=re.sub(r',\s*,', ',', plain(f.get('venue', '')))[:80],
                        res=res, points=points))
    table = {}
    for t, code in ((t, c) for c, t in CODE.items()):
        v = {k: re.search(rf'\|{k}_{code} *= *([\d.]+)', text) for k in ('win', 'loss', 'draw', 'col5', 'col6', 'col7', 'col8', 'col9')}
        if v['win'] and v['col8']:
            table[t] = {n: float(v[k][1]) if n == 'pct' else int(v[k][1]) for n, k in dict(won='win', lost='loss', drawn='draw', docked='col6', contested='col7', points='col8', pct='col9').items()}
    assert len(table) == 9
    return out, table


def main(folder):
    out = dict(read=READ, source='Wikipedia, "2025–2027 World Test Championship" and the pages of the three before it, which cite the ICC and ESPNcricinfo', cycles={})
    for start in (2019, 2021, 2023, 2025):
        text = (Path(folder) / f'w{start}.txt').read_text(encoding='utf-8')
        tests, table = cycle(text, start)
        size = {}
        for t in tests:
            size[t['home'], t['away']] = size.get((t['home'], t['away']), 0) + 1
        for t in tests:
            done = bool(t['points'])
            t['docked'] = []
            if done:
                full = 120 // size[t['home'], t['away']] if start == 2019 else 12
                r = t['res'].lower()
                won = next((s for s in (t['home'], t['away']) if r.startswith(s.lower())), None)
                due = {s: full if s == won else 0 if won else full // 3 if 'draw' in r else full // 2 for s in (t['home'], t['away'])}
                t['docked'] = [[s, due[s] - t['points'][s]] for s in due if s in t['points'] and due[s] != t['points'][s]]
            if not done and start < 2025:
                t['off'] = True                                                            # called off in the pandemic
            del t['points'], t['res']
        up = re.search(r'\| *update *= *(\d+ \w+ \d{4})', text[text.index('League table'):])
        out['cycles'][f'{start}-{start + 2 - 2000}'] = dict(tests=tests, published=table, **(dict(published_on=first_day(up[1])[0]) if up else {}))
        print(start, len(tests), 'Tests;', 'docked', [(t['date'], *d) for t in tests for d in t['docked']], sum('off' in t for t in tests), 'called off')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main(sys.argv[1])
