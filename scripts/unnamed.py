"""Names for the men our Test and ODI records hold only as an ESPNcricinfo number: found by their figures, never guessed.

    python scripts/unnamed.py            # by hand: reads old Cricinfo scorecards from the web, prints what matched

Kaggle's list of players leaves some men out, though their innings and spells are there. For each of their matches this reads the public
scorecard and looks for the man on that side whose every innings and every bowling line are the same as ours. He is named only if exactly
one man fits in every match we hold for him, and his name is then checked against his career line on Wikipedia. data/players/named.json keeps the answers with the page each came from; hist_tests.py and
hist_odi.py read it. The names there are spelled out by hand, from the source given beside them.
"""
import json
import re
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEEP = ROOT / '.refresh' / 'unnamed'
SITE = 'https://i.imgci.com/db/ARCHIVE/'
CODE = {'Australia': 'AUS', 'England': 'ENG', 'India': 'IND', 'New Zealand': 'NZ', 'Pakistan': 'PAK', 'South Africa': 'RSA', 'Sri Lanka': 'SL', 'West Indies': 'WI', 'Zimbabwe': 'ZIM',
        'Bangladesh': 'BDESH', 'United Arab Emirates': 'UAE', 'Netherlands': 'HOL', 'Kenya': 'KENYA'}
# scorecards the season indexes don't lead to
MORE = {'1933-02-23': ['1930S/1932-33/ENG_IN_AUS/ENG_AUS_T5_23-28FEB1933.html'], '1948-07-08': ['1940S/1948/AUS_IN_ENG/AUS_ENG_T3_08-13JUL1948.html'],
        '2002-10-17': ['2002-03/WI_IN_IND/SCORECARDS/WI_IND_T2_17-21OCT2002.html'],
        '2021-03-02': ['https://www.mykhel.com/cricket/afghanistan-vs-zimbabwe-2021-1st-test-scorecard-50752/'], '2023-06-14': ['https://www.mykhel.com/cricket/bangladesh-vs-afghanistan-2023-only-test-scorecard-57532/'],
        '2018-08-03': ['https://www.mykhel.com/cricket/netherlands-vs-nepal-2018-2nd-odi-scorecard-43722/'], '1979-06-16': ['https://www.mykhel.com/cricket/sri-lanka-vs-india-scorecard-world-cup-s9993-39295/'],
        '1996-10-23': ['1996-97/OD_TOURNEYS/TITAN/TITAN-MATCHES/IND_RSA_TITAN_ODI4_23OCT1996.html']}
TOURNEYS = {'1989-10-25': '1980S/1989-90/OD_TOURNEYS/NEHRU/', '1999-03-24': '1998-99/OD_TOURNEYS/PC-IND/SCORECARDS/', '1999-04-01': '1998-99/OD_TOURNEYS/PC-IND/SCORECARDS/',
            '2003-04-16': '2003/OD_TOURNEYS/TVS/SCORECARDS/', '2004-07-17': '2004/OD_TOURNEYS/ASIA/SCORECARDS/', '1996-10-23': '1996-97/OD_TOURNEYS/TITAN/SCORECARDS/'}
# id: his name as other pages would have it, and the Wikipedia page whose career line for him agrees. Written by hand once the figures had found him
FULL = {174: ('Leslie Gay', 'Leslie_Gay'), 186: ('Frederick Cook', 'Frederick_Cook_(cricketer)'), 188: ('Robert Gleeson', 'Robert_Gleeson'), 192: ('Charles Hime', 'Charles_Hime'),
        305: ('Dick Young', 'Dick_Young_(cricketer)'), 344: ('John McLaren', 'John_McLaren_(cricketer)'), 366: ('Cecil Dixon', 'Cec_Dixon'), 367: ('Len Tuckett', 'Len_Tuckett'), 414: ('Norman Reid', 'Norman_Reid_(cricketer)'),
        572: ('Johnny Arnold', 'Johnny_Arnold'), 609: ('Harry Alexander', 'Harry_Alexander_(cricketer)'), 631: ('MJ Gopalan', 'M._J._Gopalan'), 635: ('Yuvraj of Patiala', 'Yadavindra_Singh'),
        641: ('Hans Ebeling', 'Hans_Ebeling'), 696: ('Jim Parks senior', 'Jim_Parks_(cricketer,_born_1903)'), 713: ('Gerald Bond', 'Gerald_Bond'), 786: ('Jack Plimsoll', 'Jack_Plimsoll'), 829: ('George Emmett', 'George_Emmett'),
        847: ('Martin Hanley', 'Martin_Hanley'), 849: ('Madhusudan Rege', 'Madhusudan_Rege'), 969: ('Alfred Scott', 'Alfred_Scott_(West_Indian_cricketer)'), 1031: ('Narain Swamy', 'Narain_Swamy'),
        1041: ('Alphonso Roberts', 'Alphonso_Theodore_Roberts'), 1048: ('Alistair Taylor', 'Scotch_Taylor'), 1093: ('Keith Slater', 'Keith_Slater'), 1191: ('Javed Akhtar', 'Javed_Akhtar_(cricketer)'),
        1256: ('Ken Palmer', 'Ken_Palmer'), 1276: ('Peter Allan', 'Peter_Allan_(Australian_cricketer)'), 1371: ('Ken Eastwood', 'Ken_Eastwood'), 1373: ('Kenia Jayantilal', 'Kenia_Jayantilal'), 1388: ('Tony Howard', 'Tony_Howard'),
        1493: ('Imtiaz Ali', 'Imtiaz_Ali_(cricketer)'), 1705: ('Mithra Wettimuny', 'Mithra_Wettimuny'), 1707: ('Roshan Guneratne', 'Roshan_Guneratne'), 1787: ('Sanjeewa Weerasinghe', 'Sanjeewa_Weerasinghe'),
        1992: ('Ian Allen', 'Ian_Allen_(cricketer)'), 5668: ('Matthew Nicholson', 'Matthew_Nicholson_(cricketer)'), 10464: ('Gareth Breese', 'Gareth_Breese'), 70970: ('Munir Ahmad', 'List_of_Afghanistan_Test_cricketers'),
        90229: ('Abdul Wasi', 'Abdul_Wasi'), 95035: ('Abdul Malik', 'Abdul_Malik_(cricketer)'),
        10404: ('Andrew Puttick', 'Andrew_Puttick'), 1458: ('Gopal Bose', 'Gopal_Bose'), 1486: ('Arshad Pervez', 'Arshad_Pervez'), 1823: ('Gamini Perera', 'Gamini_Perera'), 1958: ('Lalithamana Fernando', 'Lalithamana_Fernando'),
        2135: ('Aruna Gunawardene', 'Aruna_Gunawardene'), 2193: ('Roydon Hayes', 'Roydon_Hayes'), 24731: ('Ramveer Rai', 'Ramveer_Rai'), 26635: ('Ranjan Gunatilleke', 'Ranjan_Gunatilleke'),
        4175: ('Pankaj Dharmani', 'Pankaj_Dharmani'), 47953: ('Sameer Zia', 'Sameer_Zia'), 7381: ('Gyanendra Pandey', 'Gyanendra_Pandey_(cricketer)'), 74663: ('Lalit Bhandari', 'Lalit_Bhandari'), 7862: ('Abhijit Kale', 'Abhijit_Kale')}
MON = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()


def page(url):
    f = KEEP / (re.sub(r'\W+', '_', url) + '.html')
    if not f.exists():
        KEEP.mkdir(parents=True, exist_ok=True)
        time.sleep(.5)
        try:
            t = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; page-reader)'}), timeout=40).read().decode('latin-1')
        except OSError as e:
            t = f'<!-- {e} -->'
        f.write_text(t, encoding='utf-8')
    return f.read_text(encoding='utf-8')


def links(url):
    return [h for h in re.findall(r'href="([^"]+)"', page(url), re.I) if not h.startswith(('http', '/', '#', 'mailto'))]


def find(date, country):
    """Addresses of scorecards for matches that began on this day in this country."""
    y, m, d = int(date[:4]), int(date[5:7]), int(date[8:])
    seasons = [f'{a}-{(a + 1) % 100:02d}' for a in ((y - 1, y) if m < 7 else (y, y - 1))] + [str(y)]
    day = re.compile(rf'(?<!\d)0?{d}(-\d+)?({MON[m - 1]})?(\d{{4}})?.*{MON[m - 1]}.*{y}|(?<!\d)0?{d}{MON[m - 1]}{y}|(?<!\d)0?{d}-\d+{MON[m - 1]}{y}', re.I)
    if date in MORE:
        return [u if u.startswith('http') else SITE + u for u in MORE[date]]
    if date in TOURNEYS:
        u = SITE + TOURNEYS[date]
        return [u + x for x in links(u) if re.search(rf'_0?{d}(-\d+)?{MON[m - 1]}{y}\.html$', x)]
    out = []
    for s in seasons:
        for root in (f'{SITE}{s[:3]}0S/{s}/', f'{SITE}{s}/'):
            for tour in links(root):
                if tour.endswith('/') and ('_IN_' not in tour or tour.rstrip('/').endswith('_IN_' + CODE.get(country, country))):
                    here = root + tour
                    subs = [here] + [here + x for x in links(here) if x.lower().endswith('/') and not x.startswith('.') and re.search('scorecard|odi|test', x, re.I)]
                    for u in subs:
                        out += [u + x for x in links(u) if x.lower().endswith('.html') and day.search(x.split('/')[-1]) and not re.search('SCHEDULE|SQUAD|AVS', x)]
    return list(dict.fromkeys(out))


def khel(url):
    """The same as card(), from a mykhel.com page: a row of cells for each man."""
    t = re.sub(r'(?s)<(style|script).*?</\1>', '', page(url))
    c = [x.strip() for x in re.split(r'<[^>]*>', t) if x.strip()]
    men, side, mode, i = {}, None, None, 0
    innings = [(k, re.match(r'^([A-Z ]+?) - \d+/\d+', x)[1].title()) for k, x in enumerate(c) if re.match(r'^[A-Z ]+ - \d+/\d+', x)]
    names = list(dict.fromkeys(s for _, s in innings))
    men = {s: defaultdict(lambda: ([], [])) for s in names}
    for n, (k, side) in enumerate(innings):
        other = next((s for s in names if s != side), side)
        x = c[k:innings[n + 1][0] if n + 1 < len(innings) else k + 400]
        b, w = x.index('SR') + 1, x.index('Eco') + 1
        end = next(i for i, v in enumerate(x) if v.startswith('Fall') and i > w)
        for j in range(b, next(i for i, v in enumerate(x) if v.startswith('Extras')) - 3):                            # a man, how he was out, runs, balls
            if re.match(r'^(\d+|-)$', x[j + 2]) and re.match(r'^(\d+|-)$', x[j + 3]) and re.match(r'^(not out|[a-z].*)', x[j + 1], re.I) and not re.match(r'^[\d.-]+$', x[j]) and not re.match(r'^[\d.-]+$', x[j + 1]):
                men[side][re.sub(r' \(.*', '', x[j])][0].append((int(x[j + 2].replace('-', '0')), x[j + 1].lower() in ('not out', 'n.o.')))
        for j in range(w, end - 4):                                                             # a man, overs, maidens, runs, wickets
            if not re.match(r'^[\d.-]+$', x[j]) and all(re.match(r'^([\d.]+|-)$', v) for v in x[j + 1:j + 5]):
                men[other][x[j]][1].append((int(x[j + 3].replace('-', '0')), int(x[j + 4].replace('-', '0'))))
    return men


def card(url):
    """{side: {man: ([runs, not out?] each innings, [runs, wickets] each spell)}} as printed. A bowler belongs to the other side."""
    if 'mykhel' in url:
        return khel(url)
    t = re.sub(r'<[^>]*>', '', page(url)).replace('&nbsp;', ' ').replace('&amp;', '&')
    out, side, mode, at = defaultdict(lambda: defaultdict(lambda: ([], []))), None, None, 0
    order = []
    for line in t.split('\n'):
        line = line.rstrip()
        h = re.match(r'^\s?([A-Z][A-Za-z .&\']+?) (?:1st |2nd )?innings\b(.*?)\s(R)\b', line)
        if h:
            side, mode, at = h[1].strip(), 'bat', h.start(3)
            order.append(side)
        elif side and re.match(r'^\s?Bowling', line):
            mode = 'bowl'
        elif re.match(r'^\s?(Extras|Total|DNB|FoW)', line):
            mode = None if mode == 'bat' else mode
        elif mode == 'bat':
            n = re.match(r"^\s?([*+]*[A-Z][A-Za-z'\-. ]+?)\s{2,}", line)
            r = re.search(r'(\d+)$', line[:at + 1])
            if n and r:
                out[side][n[1].strip('*+ ')][0].append((int(r[1]), 'not out' in line or 'retired hurt' in line or 'retired ill' in line))
        elif mode == 'bowl':
            n = re.match(r"^\s?([A-Z][A-Za-z'\-. ]+?)\s{2,}([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)", line)
            if n:
                out['v ' + side][n[1].strip()][1].append((int(n[4]), int(n[5])))
    sides = list(dict.fromkeys(order))
    men = {s: defaultdict(lambda: ([], [])) for s in sides}
    for s in sides:
        for n, (b, _) in out[s].items():
            men[s][n][0].extend(b)
        for o in sides:
            if o != s:
                for n, (_, w) in out['v ' + o].items():
                    full = [b for b in out[s] if b == n or b.split()[-1] == n.split()[-1] and (' ' not in n or b[0] == n[0])]      # bowlers go by surname
                    men[s][full[0] if len(full) == 1 else n][1].extend(w)
    return men


def ours(fmt):
    """The unnamed men: {id: [(match, side, innings, spells)]}"""
    d = json.loads((ROOT / {'test': 'data/tests/hist_tests_box.json', 'odi': 'data/white-ball/hist_odi_box.json'}[fmt]).read_text(encoding='utf-8'))
    known = json.loads((ROOT / 'data/players/named.json').read_text(encoding='utf-8')) if (ROOT / 'data/players/named.json').exists() else {}
    out = defaultdict(lambda: defaultdict(lambda: ['', [], []]))
    for i, (pid, name) in enumerate(zip(d['player_ids'], d['players'])):
        if 'Unnamed' in name or str(pid).split(':')[-1] in known:
            for k, cols in (('bat', d['bat_cols']), ('bowl', d['bowl_cols'])):
                for r in d[k]:
                    r = dict(zip(cols, r))
                    if r['p'] == i:
                        x = out[str(pid).split(':')[-1]][r['m']]
                        x[0] = d['teams'][r['t']]
                        if k == 'bat':
                            x[1] = [(int(v.strip().rstrip('*')), '*' in v) for v in r['sc'].split('&')] if fmt == 'test' else [(r['runs'], not r['outs'])]
                        else:
                            x[2] = [tuple(int(n) for n in reversed(v.strip().split('/'))) for v in r['fig'].split('&')] if fmt == 'test' else [(r['conc'], r['wkts'])]
    cols = d['match_cols']
    return {p: [(dict(zip(cols, d['matches'][m])), *v) for m, v in ms.items()] for p, ms in out.items()}


def main():
    named, wrong = {}, []
    for fmt in ('test', 'odi'):
        for pid, ms in sorted(ours(fmt).items(), key=lambda v: v[1][0][0]['date']):
            fits, cards = None, []
            for m, side, bat, bowl in ms:
                here = set()
                for u in find(m['date'], m['country']):
                    hit = {n for s, men in card(u).items() if s.lower() == side.lower() for n, (b, w) in men.items() if b == bat and w == bowl}
                    here |= hit
                    cards += [u] if hit else []
                fits = here if fits is None else fits & here
            name, wiki = FULL.get(int(pid), ('', ''))
            printed = next(iter(fits)) if len(fits) == 1 else ''
            ok = printed and name.split(' senior')[0].split()[-1] == printed.split()[-1]
            print(fmt, pid, ms[0][0]['date'][:10], ms[0][1], len(ms), 'match' + 'es' * (len(ms) > 1), '->', printed or sorted(fits), '=', name if ok else 'NOT NAMED', flush=True)
            if not ok or pid in named and named[pid]['name'] != name:
                wrong.append(pid)
                continue
            x = named.setdefault(pid, dict(name=name, side=ms[0][1], printed=printed, wikipedia='https://en.wikipedia.org/wiki/' + wiki, cards=[]))
            x['cards'] += [u for u in cards if u not in x['cards']]
    out = {p: named[p] for p in sorted(named, key=int) if p not in wrong}
    (ROOT / 'data/players/named.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(len(out), 'named,', len(wrong), 'left unnamed', wrong)


if __name__ == '__main__':
    main()
