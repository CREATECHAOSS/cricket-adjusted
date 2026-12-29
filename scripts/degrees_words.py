"""Six Degrees of Bradman: the page's findings, written from data/degrees/page.json and check.json when the site is built (build.py)."""
from datetime import date
from html import escape
import json
from pathlib import Path

from degrees import slug

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ['Test', 'ODI', 'T20 international']
NUMBERS = 'no one two three four five six seven eight nine ten'.split()
number = lambda n: NUMBERS[n] if n < len(NUMBERS) else f'{n:,}'
the = lambda s: f'the {s}' if s in ('West Indies', 'Netherlands', 'United States of America', 'United Arab Emirates', 'Isle of Man', 'Bahamas', 'Cayman Islands', 'Cook Islands', 'Falkland Islands', 'Philippines', 'Maldives') else s


def day(s):
    d = date.fromisoformat(s)
    return f'{d.day} {d:%B %Y}'


def name(m, tag='b'):
    where = slug(m['n']) if m.get('a') == 1 else m.get('a')
    return f'<a href="../player/#{where}">{escape(m["n"])}</a>' if where else f'<{tag}>{escape(m["n"])}</{tag}>'


def link(x):
    more = f' and {x["n"] - 1:,} more' if x['n'] > 1 else ''
    return f'{"Same side" if x["same"] else "Opponents"}: <em>{" v ".join(map(escape, x["t"]))}</em>, {FORMATS[x["f"]]}, {escape(x["g"])}, {day(x["d"])}{more}'


def chain(c):
    out, end = [], len(c['men']) - 1
    for i, m in enumerate(c['men']):
        out.append(f'<li class="dg-man{" is-end" if i in (0, end) else ""}">{name(m)}<small>{escape(m["s"])}, {m["y"]}</small></li>')
        if i < end:
            out.append(f'<li class="dg-link">{link(c["links"][i])}</li>')
    return f'<ol class="dg-chain">{"".join(out)}</ol>'


def table(caption, head, rows):
    return (f'<table class="dg-tab"><caption>{caption}</caption><thead><tr>' + ''.join(f'<th scope="col"{" class=n" if i else ""}>{h}</th>' for i, h in enumerate(head)) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td{" class=n" if i else ""}>{c}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows) + '</tbody></table>')


who = lambda m: f'{name(m, "span")}<small>{escape(m["s"])}, {m["y"]}</small>'


def findings(p, k):
    a, b, bare = p['mates'], p['opp'], p['bare']
    top, second, foe = a['top'][0], a['top'][1], b['top'][0]
    rounds, old, first = a['round'][1:], p['oldest'], p['back'][0]
    with_him = [o for o in old if o['q']['n'] == old[0]['q']['n']]
    names = [o['n'] for o in with_him]
    listed = ', '.join(names[:-1]) + (' and ' if len(names) > 1 else '') + names[-1]
    card = lambda title, *body: f'  <section class="tc-card"><h2 class="tc-h2">{title}</h2>' + ''.join(body) + '</section>'
    text = lambda s: f'<p class="tc-p">{s}</p>'
    held = {f: (n, of, gone, short) for f, n, of, gone, short in p['cover']}
    all_in = 'every one of them is in a single web' if b['men'] == p['men'] else f'{b["men"]:,} of them are in a single web'
    out = [
        card('The real centre of cricket',
             text(f'<b>{escape(top["n"])}</b> is the man closest to everybody else: {top["v"]:.2f} steps, on average, from the other {a["men"] - 1:,} men that chains of teammates reach. {escape(second["n"])} is next, at {second["v"]:.2f}. The usual man is {a["mean"]:.1f} steps from the usual man.'),
             text(f'<b>It hangs on a few special matches.</b> The World, Asia and Africa XIs put men of many countries in one side. Leave those matches out and the web loses {a["men"] - bare["men"]:,} men, and its centre moves to {escape(bare["top"][0]["n"])} of {the(bare["top"][0]["s"].split(" and ")[0])}: what joins countries then is men who changed country.'),
             text(f'<b>Count opponents too and nearly everybody is close.</b> We have {p["men"]:,} men, and {all_in}: no two of them are more than {b["top"] and len(b["longest"]["links"])} steps apart. The centre is then {escape(foe["n"])} of {the(foe["s"])}.'),
             '<div class="dg-half">' + table('Closest by teammates', ['', 'Average steps'], [[who(m), f'{m["v"]:.2f}'] for m in a['top']]) + table('Closest, opponents too', ['', 'Average steps'], [[who(m), f'{m["v"]:.2f}'] for m in b['top']]) + '</div>',
             f'<h3 class="tc-h3">How far everybody is from {escape(top["n"])}</h3><dl class="dg-bars">'
             + ''.join(f'<dt>{i} step{"s" * (i > 1)}</dt><dd><i style="width:{70 * n / max(rounds):.1f}%"></i>{n:,}</dd>' for i, n in enumerate(rounds, 1)) + '</dl>'),
        card('The furthest from everyone, and the longest chain',
             text(f'{number(len(a["far"])).capitalize()} {"man is" if len(a["far"]) == 1 else "men share"} the far edge, {a["far"][0]["v"]:.1f} steps from the rest on average: {", ".join(name(m, "span") for m in a["far"])}, of {the(a["far"][0]["s"])} in {a["far"][0]["y"]}.'),
             text(f'The two men furthest apart are <b>{len(a["longest"]["links"])} steps</b> from each other. {a["pairs"]:,} pairs are as far apart as that; this is the pair who played most. {escape(a["longest"]["men"][0]["n"])} and {escape(a["longest"]["men"][-1]["n"])} played {abs(int(a["longest"]["men"][-1]["y"][:4]) - int(a["longest"]["men"][0]["y"][:4]))} years apart, but the chain has to come forward to {max(x["d"][:4] for x in a["longest"]["links"])} and go back again.'),
             f'<details><summary>See all {len(a["longest"]["links"])} steps</summary>{chain(a["longest"])}</details>'),
        card('The oldest links still alive',
             text(f'{escape(listed)} played for their country in the last year, and once shared a side with <b>{escape(old[0]["q"]["n"])}</b>, whose first match was in {old[0]["q"]["y"][:4]}. No man still playing has a teammate who began earlier.'),
             table('Men playing now, and the teammate who began longest ago', ['', 'Teammate', 'First together'], [[who(o), who(o['q']), o['d'][:4]] for o in old]),
             text(f'From a man playing now back to the first Test of all, in 1877, takes <b>{len(first["links"])} steps</b>. Of the {p["playing"]:,} men who played in the last year, {p["playing"] - p["don"][0]["out"]:,} can be joined to Bradman by teammates; the closest of them are {p["don"][0]["near"][0]["v"]} steps away.'),
             f'<details><summary>From {escape(first["men"][0]["n"])} to the first Test</summary>{chain(first)}</details>'),
        card('The men it all hangs on',
             text(f'Some countries are tied to the rest by one man. Take {escape(p["hinges"][0]["n"])} away and {p["hinges"][0]["v"]} others lose their only way to Bradman. Teammates only.'),
             table('Take him away, and this many are cut off', ['', 'Men'], [[who(m), m['v']] for m in p['hinges']])),
        '  <details class="tc-card"><summary class="tc-h3">What is counted, and what is missing</summary>'
        + text('Men’s Tests, one-day internationals and T20 internationals. Two men are joined if they were named in the same eleven; a substitute counts if he batted or bowled. With opponents switched on, the two elevens of a match count as one. League cricket doesn’t count.')
        + table('Matches we have, by their official numbers', ['', 'Have', 'Played', 'Missing'], [[f'{x}s', f'{held[f][0]:,}', f'{held[f][1]:,}', f'{held[f][2]:,}'] for f, x in zip(('TEST', 'ODI', 'T20I'), FORMATS)])
        + text(f'Most of what’s missing is T20 matches between smaller sides, and some of Afghanistan’s, which our source leaves out. A missing match can only make a true chain shorter than ours, never longer. In {held["TEST"][3] + held["ODI"][3] + held["T20I"][3]} teams a man or more is missing from the list.')
        + text(f'With teammates only, {p["men"] - a["men"]:,} men are outside the big web, in {a["parts"] - 1} islands of their own: a country nobody ever left for one of the others, or came from.')
        + text(f'<b>One man, one entry.</b> We joined each man’s records by his figures and his name. {p["two"]} men played for two countries, and they carry much of the traffic, so we looked hard at them. Our source gives {len(p["split"])} of its numbers to two men each, such as Asif Ali of Pakistan and Asif Ali of Bahrain, and we count those as two. Two more could be two men or one who moved, C Smith (Isle of Man and Malaysia) and Muhammad Farooq (Cyprus and the United Arab Emirates). We can’t tell, so each stays one.')
        + text(f'<b>Checked twice.</b> A second program, written separately and another way, found the same distances for all {k["men"]:,} men. We also looked up {k["links"]:,} links from {k["chains"]:,} chains again in the source files: {"all were there" if not k["missing"] else str(len(k["missing"])) + " were not there"}.')
        + text('Often many chains are equally short. We show the one through the men who played most. Your puzzle record is kept only in this browser.') + '</details>',
    ]
    return '\n'.join(out)


def words():
    read = lambda f: json.loads((ROOT / 'data/degrees' / f).read_text(encoding='utf-8'))
    p = read('page.json')
    c = p['kohli'][0]
    first = f'<h2 class="dg-big">{len(c["links"])} steps</h2><p class="tc-p">{escape(c["men"][0]["n"])} to {escape(c["men"][-1]["n"])}, by men who shared a side.</p>{chain(c)}'
    return dict(THROUGH=day(p['to']), KOHLI=number(len(c['links'])), FIRST=first, FINDINGS=findings(p, read('check.json')))


if __name__ == '__main__':
    print(words()['FINDINGS'])
