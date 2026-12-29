"""Wrap the dashboard pages and the For Nerds page into standalone HTML pages, served from the root of a site."""
import collections, datetime, glob, html, json, os, re, sys, hashlib, urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
from share_cards import CARDS
import front, ledger, lost_build, packed, player_file, player_links

def ver(path):
    # Line endings normalised, so a Windows checkout (CRLF) builds the same version strings as the LF files served.
    return hashlib.sha1(open(path, "rb").read().replace(b"\r\n", b"\n")).hexdigest()[:8]

FOOT = """<footer class="site-foot">
  Ball-by-ball data from <a href="https://cricsheet.org">Cricsheet</a> (Open Data Commons Attribution licence).
  Career figures from ESPNcricinfo Statsguru. The models are our own. Data through {{{{{page}.through}}}}.
</footer>"""

def facts():
    """data/refresh.json (scripts/refresh_all.py): match counts and the last day of play behind each page. Each entry also
    gets `through` ('21 December 2026'), `short` ('21 Dec 2026') and `year`; {{tests.through}} in a page's source is
    replaced by it."""
    out = json.load(open('data/refresh.json', encoding='utf-8'))['facts']
    out['selectors'] = dict(last=json.load(open('data/selectors/page.json', encoding='utf-8'))['through'])
    out['stat_machine'] = dict(last=json.load(open('data/stat-machine/page.json', encoding='utf-8'))['total']['through'])
    w = packed.load('data/wins/players.json')          # pages with a date of their own: they can be behind the rest (EXTRAS in refresh_all.py)
    out['wins'] = dict(men=len(w['players']), last=max(f['last'] for f in w['meta']['formats'].values()))
    star = max((x for x in w['players'] if 'TEST' in x[3]), key=lambda x: x[3]['TEST'][5] + x[3]['TEST'][6])                               # most Tests won for his side
    out['wins'].update(star=star[1], star_side=w['teams'][star[2][0]], star_wins=str(round(star[3]['TEST'][5] + star[3]['TEST'][6])))
    o, l, c = (json.load(open(f'data/sides/{k}.json', encoding='utf-8')) for k in ('odi', 'leagues', 'check'))
    out['sides'] = dict(odis=o['n'], t20s=l['n'], last=max(o['last'], l['last']), odi_tested=c['ODI']['together']['matches'], test_last=c['TEST']['last']['matches'],
                        league_right=round(100 * c['LEAGUES']['last_close']['right']))
    out['one_cricket'] = dict(last=json.load(open('data/one-cricket/bowlers.json', encoding='utf-8'))['meta']['last'])
    out['myths'] = dict(last=json.load(open('data/myths/results.json', encoding='utf-8'))['last'])
    g = json.load(open('data/grounds/grounds.json', encoding='utf-8'))['meta']
    out['grounds'] = dict(n=g['grounds'], matches=f"{g['matches']:,}", last=g['last'])
    c = json.load(open('data/world-cup/cup.json', encoding='utf-8'))                                                       # a frozen forecast: scripts/worldcup_build.py
    out['world_cup'] = dict(last=c['upto'], made=front.day(c['made']))
    t = json.load(open('data/twins/page.json', encoding='utf-8'))['groups']                                                # rebuilt by hand
    out['twins'] = dict(last=min(g['through'] for g in t.values()))
    out['collapse'] = dict(last=json.load(open('data/collapse/page.json', encoding='utf-8'))['through'])                    # by hand: scripts/collapse_page.py
    out['eternal'] = dict(last=json.load(open('data/eternal/cup.json', encoding='utf-8'))['through'])                         # a fixed edition: scripts/eternal.py
    out['turning'] = dict(last=json.load(open('data/turning/page.json', encoding='utf-8'))['last'])                         # by hand: scripts/turning_page.py
    out['today'] = dict(last=json.load(open('data/today/through.json', encoding='utf-8'))['last'])
    out['unfinished'] = dict(last=json.load(open('data/unfinished/page.json', encoding='utf-8'))['last'])                   # by hand: scripts/unfinished.py write
    out['one_fifty'] = dict(last=json.load(open('data/one-fifty/page.json', encoding='utf-8'))['last'])
    out['odds'] = dict(last=json.load(open('data/odds/page.json', encoding='utf-8'))['last'])                   # by hand: scripts/odds_page.py
    out['away'] = dict(last=json.load(open('data/away/page.json', encoding='utf-8'))['last'])                   # by hand: scripts/away_page.py
    out['fortress'] = dict(last=json.load(open('data/fortress/page.json', encoding='utf-8'))['last'])
    out['belt'] = dict(last=max(f['last'] for f in json.load(open('data/belt/page.json', encoding='utf-8'))['formats'].values()))
    out['reach'] = dict(last=json.load(open('data/reach/page.json', encoding='utf-8'))['last'])
    out['race'] = dict(last=str(datetime.date.fromordinal(max(json.load(open(f'data/race/{f}-bat.json', encoding='utf-8'))['last'] for f in ('TEST', 'ODI', 'T20I')) + datetime.date(1820, 1, 1).toordinal())))
    out['ledger'] = dict(last=json.load(open('data/ledger/ledger.json', encoding='utf-8'))['last'])
    out['beat'] = dict(last=out['ledger']['last'])                       # its past matches are a finished set; the coming ones move with The Ledger
    out['wtc'] = dict(last=json.load(open('data/wtc/live.json', encoding='utf-8'))['last'])
    out['greatest_matches'] = dict(last=json.load(open('data/greatest-matches/index.json', encoding='utf-8'))['last'])
    out['paper'] = dict(last=json.load(open('data/paper/index.json', encoding='utf-8'))['issues'][0]['id'])
    out['pairs'] = dict(last=json.load(open('data/stands/page.json', encoding='utf-8'))['last'])
    out['unlucky'] = dict(last=json.load(open('data/unlucky/page.json', encoding='utf-8'))['last'])
    out['your_age'] = dict(last=json.load(open('data/your-age/men.json', encoding='utf-8'))['through'])
    out['greatest_way'] = dict(last=json.load(open('data/greatest/page.json', encoding='utf-8'))['last'])
    out['name_match'] = dict(last=json.load(open('data/name-match/matches.json', encoding='utf-8'))['through'])        # by hand: scripts/name_match.py
    out['grid'] = dict(last=json.load(open('data/grid/men.json', encoding='utf-8'))['through'])
    out['degrees'] = dict(last=json.load(open('data/degrees/page.json', encoding='utf-8'))['to'])
    out['higher'] = dict(last=json.load(open('data/higher/days.json', encoding='utf-8'))['through'])
    out['echoes'] = dict(last=max(json.load(open(f'data/echoes/{f}.json', encoding='utf-8'))['last'] for f in ('T20', 'ODI')))
    out['watch'] = dict(last=max(out['echoes']['last'], json.load(open('data/rain/rain.json', encoding='utf-8'))['last']))
    out['lost_years'] = dict(last=lost_build.top()['through'])          # the real record lists, redone here so they follow every refresh
    out['scout'] = dict(last=json.load(open('data/scout/scout.json', encoding='utf-8'))['through'])                          # by hand too
    out['careers'] = dict(last=json.load(open('data/careers/odi.json', encoding='utf-8'))['meta']['through'])
    out['long_game'] = dict(last=json.load(open('data/long-game/index.json', encoding='utf-8'))['last'])
    out['captains'] = dict(last=json.load(open('data/captains-call/calls.json', encoding='utf-8'))['last'])
    out['selection'] = dict(last=json.load(open('data/selection/men.json', encoding='utf-8'))['last'])
    out['rivalry'] = dict(last=json.load(open('data/rivalry/made.json', encoding='utf-8'))['last'])                           # rebuilt by hand
    out['arms'] = dict(last=json.load(open('data/arms-race/seasons.json', encoding='utf-8'))['last'])
    b = json.load(open('data/records/records.json', encoding='utf-8'))
    k = next(x for x in b['formats']['test']['records'] if x['key'] == 'mwickets')
    assert (k['value'], k['who']) == (19, 'Jim Laker') and k['freak'] < .05, 'the opening of The Record Book is no longer true'
    out['records'] = dict(last=b['last'], freak=str(round(100 * k['freak'])))                     # rebuilt by hand
    r = json.load(open('data/rain/rain.json', encoding='utf-8'))
    x = max((m for m in r['matches'] if m['kind'] != 'stopped'), key=lambda m: abs(m['chance'] - m['before']))
    out['rain'] = dict(last=r['last'], chases=r['seen']['chases'], side=x['second'], when=x["date"][:4], way='up' if x['chance'] > x['before'] else 'down', points=f"{100 * abs(x['chance'] - x['before']):.0f}")
    out['player'] = dict(last=max(out[k]['last'] for k in ('tests', 'white_ball')), men=sum(1 for _ in open('data/player/index.json', encoding='utf-8')))
    a, t = (json.load(open(f'data/ask/{k}.json', encoding='utf-8')) for k in ('words', 'test'))
    end = max(s[1] for s in a['span']['balls'].values())
    out['ask'] = dict(last=f'{end[:4]}-{end[4:6]}-{end[6:]}', balls=f"{a['balls'] / 1e6:.1f}", asked=sum(1 for _ in open('data/ask/questions.txt', encoding='utf-8')), right=t['right'], unseen=t['questions'])
    out['settle'] = dict(last=json.load(open('data/settle/settle.json', encoding='utf-8'))['meta']['last'])
    for f in out.values():
        if 'last' in f:
            d = datetime.date.fromisoformat(f['last'])
            month = 'January February March April May June July August September October November December'.split()[d.month - 1]
            f.update(through=f'{d.day} {month} {d.year}', short=f'{d.day} {month[:3]} {d.year}', year=str(d.year))
    return out

def stamp(html, known):
    def value(m):
        v = known[m[1]][m[2]]                      # a KeyError here names a token the refresh doesn't fill
        return f'{v:,}' if isinstance(v, int) else v
    return re.sub(r'\{\{(\w+)\.(\w+)\}\}', value, html)

SITE = 'https://cricket-adjusted.cricketadjusted.workers.dev/'     # where the site lives, for the share tags: apps that show link cards want a whole address
nav_html, PAGE_FACTS = front.menu, front.FACTS          # the menu, and which date goes at the foot of a page: scripts/front.py

def page(title, body, sources, which, repo):
    body = re.sub(r'<meta name="dash-[^"]+"(?: content="[^"]*")?>\n', '', body)
    for asset in ('assets/theme.css', 'assets/tests-viz.css', 'assets/tests-viz.js', 'assets/tests-geography.js', 'assets/tests-polish.js',
                  'assets/tests-stories.js', 'assets/tests-venues.js', 'assets/tests-alltime.js',
                  'assets/explain.js', 'assets/player-link.js', 'assets/phone-tables.js', 'assets/tests-explainers.js', 'assets/wb-explainers.js',
                  'assets/wb-engine.js', 'assets/wb-tactics.js', 'assets/wb-talent.js', 'assets/wb-match.js',
                  'assets/wb-stories.js', 'assets/wb-venues.js', 'assets/wb-alltime.js', 'assets/wb-auction.js', 'assets/leagues.js'):
        if f'../{asset}"' in body:
            body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    body = body.replace('Both scripts and their inputs are in Sources beside the page.',
                        'Both scripts are our own.')
    body = body.replace('The model script and its inputs are in Sources beside the page.',
                        'The model script is our own.')
    nav = nav_html(which)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{CARDS[which][2]}">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script src="../assets/d3.min.js?v={ver("assets/d3.min.js")}"></script>
<script>window.DASH_SOURCES = {json.dumps(sources)}; window.DATA_YEARS = {{tests: {{{{tests.year}}}}, odi: {{{{ODI.year}}}}}};</script>
<script src="../assets/unpack.js?v={ver("assets/unpack.js")}"></script>
<script src="../assets/dash.js?v={ver("assets/dash.js")}"></script>
</head>
<body>
{nav}
<main class="site-wrap">
<div class="dashboard-notice" id="dashboard-notice" role="status" hidden>
  <p id="dashboard-notice-text"></p>
  <button id="dashboard-retry" type="button" hidden>Retry data downloads</button>
</div>
<div id="dash-root">
{body}
</div>
{FOOT.format(repo=repo, page=PAGE_FACTS[which])}
</main>
</body>
</html>
"""

def home_page(text):
    """The front page: src/home_page.html with the menu, the search box, the findings read from the data files, this week's paper and the list of doors (scripts/front.py)."""
    for token, made in (('{{MENU}}', nav_html('', './')), ('{{SEARCH}}', front.search_box('./', big=True)), ('{{WEEK}}', front.home_week()), ('{{RESULTS}}', front.home_results()), ('{{DOORS}}', front.home_doors()), ('{{SCRIPT}}', f"{stadium_script('')} {on_this_day_script()}")):
        assert text.count(token) == 1, f'src/home_page.html should have {token} once'
        text = text.replace(token, made)
    return re.sub(r'(?<=")((?:data/home/[\w-]+\.svg|assets/(?:pics/[\w-]+\.webp|home\.js|site\.css|theme\.css|stadium-panel\.js)))"', lambda m: f'{m[1]}?v={ver(m[1])}"', text)

def nerds_page(body, repo):
    """The For Nerds page is plain HTML, CSS and a little inline script: no d3, no data downloads."""
    body = body.replace('{{TRIED}}', front.tried())
    body = re.sub(r'<meta name="dash-[^"]+"(?: content="[^"]*")?>\n', '', body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>For Nerds: how Cricket, adjusted works</title>
<meta name="description" content="The data, models, validation, bugs and limits behind Cricket, adjusted.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<link rel="stylesheet" href="../assets/nerds.css?v={ver("assets/nerds.css")}">
</head>
<body>
{nav_html('nerds')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page='all')}
</main>
</body>
</html>
"""

def stadium_script(up='../'):
    """Where assets/stadium-panel.js finds the 3D ground, which loads only when a reader opens it."""
    import csv
    ids = {p['id'] for f in ('data/draft/profiles.json', 'data/draft/ipl.json', 'data/replay/matches.json') for p in json.load(open(f, encoding='utf-8'))['players']}
    with open('data/bowler_styles.csv', encoding='utf-8', newline='') as f:
        spin = sorted(r['cricsheet_id'] for r in csv.DictReader(f) if r['style'] == 'Spin' and r['cricsheet_id'] in ids)
    open('data/draft/spinners.json', 'w', encoding='utf-8', newline='\n').write(json.dumps(spin, separators=(',', ':')) + '\n')
    url = lambda f: f'{up}{f}?v={ver(f)}'
    return f"window.STADIUM = {json.dumps(dict(module=url('assets/stadium.mjs'), trophy=url('assets/trophy.mjs'), three=url('assets/vendor/three.min.js'), spinners=url('data/draft/spinners.json'), famous=url('data/replay/famous.json')))};"

def draft_page(body, repo):
    """The Draft: no d3 and no dash.js. assets/draft.js fetches the players itself."""
    for asset in ('assets/theme.css', 'assets/draft-engine.js', 'assets/draft-season.js', 'assets/draft-career.js', 'assets/draft-season-page.js', 'assets/draft-career-page.js', 'assets/draft-online.js', 'assets/poster.js', 'assets/stadium-panel.js', 'assets/draft.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    data = 'data/draft/profiles.json'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Draft: pick a T20 side and play the match</title>
<meta name="description" content="Draft an XI from the world's T20 players against a rival, then play the match ball by ball on their real records, or play whole seasons with a squad of 15.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.DRAFT_DATA = "../{data}?v={ver(data)}"; window.DRAFT_IPL = "../data/draft/ipl.json?v={ver('data/draft/ipl.json')}"; window.DRAFT_PEER = "../assets/peerjs.min.js?v={ver("assets/peerjs.min.js")}"; {stadium_script()} {poster_script()}</script>
</head>
<body>
{nav_html('draft')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['draft'])}
</main>
</body>
</html>
"""

def share_tags(name):
    """What a chat app or social site shows for a link to the page (scripts/share_cards.py draws the picture)."""
    folder, headline, under, _ = CARDS[name]
    tags = [('og:type', 'website'), ('og:site_name', 'Cricket, adjusted'), ('og:title', headline), ('og:description', under), ('og:url', SITE + folder),
            ('og:image', f'{SITE}assets/cards/{name}.png?v={ver(f"assets/cards/{name}.png")}'), ('og:image:width', '1200'), ('og:image:height', '630'),
            ('og:image:alt', f'{headline.rstrip("?")}: {under}')]
    return ''.join(f'<meta property="{k}" content="{html.escape(v)}">\n' for k, v in tags) + '<meta name="twitter:card" content="summary_large_image">\n'

def icon_tags(name):
    """The tab icon, and what a phone uses when the site is put on its home screen (scripts/icons.py)."""
    up, url = '../' if CARDS[name][0] else '', lambda f: f'assets/icons/{f}?v=' + ver(f'assets/icons/{f}')
    return (f'<link rel="icon" href="{up}{url("ball.svg")}" type="image/svg+xml">\n<link rel="apple-touch-icon" href="{up}{url("ball-180.png")}">\n'
            f'<link rel="manifest" href="{up}{url("site.webmanifest")}">\n')

def add_share_tags(name):
    path = CARDS[name][0] + 'index.html'
    text = open(path, encoding='utf-8').read()
    text = re.sub(r'<(?:meta (?:property="og:|name="twitter:)|link rel="(?:icon|apple-touch-icon|manifest)")[^>]*>\n', '', text)        # index.html keeps last week's
    text, n = re.subn(r'(</title>\n)', lambda m: m[1] + icon_tags(name) + share_tags(name), text, count=1)
    assert n == 1, f'{path} has no title line'
    open(path, 'w', encoding='utf-8', newline='\n').write(text)

def replay_page(body, repo):
    """Change One Ball: assets/replay.js fetches the match list, then one season's balls at a time."""
    for asset in ('assets/theme.css', 'assets/draft-engine.js', 'assets/replay-engine.js', 'assets/stadium-panel.js', 'assets/replay.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    url = lambda name: f'../data/replay/{name}.json?v=' + ver(f'data/replay/{name}.json')
    years = sorted(f[:-5] for f in os.listdir('data/replay') if f[:4].isdigit())
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Change One Ball: replay any IPL match</title>
<meta name="description" content="Open any full IPL match since 2008, change how one ball ended, and see how the rest might have gone.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.REPLAY_DATA = {json.dumps(dict(matches=url('matches'), seasons={y: url(y) for y in years}))}; {stadium_script()}</script>
</head>
<body>
{nav_html('replay')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['replay'])}
</main>
</body>
</html>
"""

def poster_script():
    """Where assets/poster.js finds its backdrop."""
    return f"window.POSTER_DATA = {json.dumps(dict(back='../assets/pics/ground-tall.webp?v=' + ver('assets/pics/ground-tall.webp')))};"

def on_this_day_script(up='', files='{month}'):
    """Where assets/home.js, and assets/today.js, find a month of data/today (scripts/today.py)."""
    v = hashlib.md5(''.join(ver(f'data/today/{k}{i:02d}.json') for k in ('', 'all-') for i in range(1, 13)).encode()).hexdigest()[:8]
    return f"window.{'TODAY' if up else 'ON_THIS_DAY'} = {json.dumps(f'{up}data/today/{files}.json?v={v}')};"

def today_page(body, repo):
    """On This Day: assets/today.js draws data/today/ (scripts/today.py)."""
    for asset in ('assets/theme.css', 'assets/today.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    y = json.load(open('data/today/through.json', encoding='utf-8'))
    year, _, _, tale, *_ = next(s for s in json.load(open('data/today/07.json', encoding='utf-8'))['days']['26'] if s[2].startswith('Jim Laker'))
    took = sum(int(w) for w in re.findall(r'(\d+)/', tale.split(' for ')[0]))
    say = dict(LEDE=f'In a Test that began on 26 July {year}, Jim Laker took {took} wickets, still the most anyone has. Nearly every date has a story. Pick one, or type your birthday.',
               COUNT=f'{y["stories"]:,} stories, on {y["days"]} of the 366 dates.')
    body = re.sub(r'\{\{TD_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>On This Day: what happened in cricket on any date</title>
<meta name="description" content="The best that men’s cricket has from every date of the year, and from the day you were born.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>{on_this_day_script('../', '{file}')}</script>
</head>
<body>
{nav_html('today')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['today'])}
</main>
</body>
</html>
"""

def quote_check(body):
    """Fills in what scripts/timeless_check.py --write and scripts/last_over_check.js and last_over_bowl_check.js --write found, and how many tests there are."""
    for k, v in json.load(open('data/last-over/check.json', encoding='utf-8')).items():
        body = body.replace('{{LO_%s}}' % k.upper(), str(v))
    for k, v in json.load(open('data/last-over/check-bowl.json', encoding='utf-8')).items():
        body = body.replace('{{LOB_%s}}' % k.upper(), str(v))
    check = json.load(open('data/timeless/check.json', encoding='utf-8'))
    for k in ('tests', 'favourite', 'seventies', 'slope'):
        body = body.replace('{{CHECK_%s}}' % k.upper(), f'{check[k]:,}')
    files = [open(f, encoding='utf-8').read() for f in sorted(glob.glob('scripts/test_*.py'))]
    return body.replace('{{TEST_FILES}}', str(len(files))).replace('{{TESTS}}', str(sum(len(re.findall(r'^ +def test_', f, re.M)) for f in files)))

def timeless_page(body, repo):
    """The Timeless Test: assets/timeless.js fetches the players and the engine's tables. The page quotes scripts/timeless_check.py --write."""
    for asset in ('assets/theme.css', 'assets/test-engine.js', 'assets/timeless-core.js', 'assets/stadium-panel.js', 'assets/poster.js', 'assets/timeless.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    body = quote_check(body)
    data = {k: f'../data/timeless/{k}.json?v=' + ver(f'data/timeless/{k}.json') for k in ('players', 'tables')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Timeless Test: any two Test sides since 1877</title>
<meta name="description" content="Could Bradman's Invincibles beat Viv Richards's West Indies? Pick any two Test elevens since 1877, or build your own, and play it to a finish.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.TIMELESS_DATA = {json.dumps(data)}; {stadium_script()} {poster_script()}</script>
</head>
<body>
{nav_html('timeless')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['timeless'])}
</main>
</body>
</html>
"""

def eternal_page(body, repo):
    """The Eternal Cup: assets/eternal.js plays it in the browser from data/eternal/cup.json (scripts/eternal.py, by hand); the engine's failed test is quoted."""
    for asset in ('assets/theme.css', 'assets/eternal-core.js', 'assets/eternal.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, c = (json.load(open(f'data/eternal/{k}.json', encoding='utf-8')) for k in ('cup', 'check'))
    q, p = d['chances']['0'], c['passed']
    assert p['A'] and p['B'] and not p['C'] and not p['D'] and not p['E'] and d['times'] == 20000                      # the words on the page say so
    top = max(range(len(d['sides'])), key=lambda i: q['win'][i])
    words = dict(THROUGH=front.day(d['through']), TOP=f"{d['sides'][top]['team']} {d['sides'][top]['year']}", TOPWIN=f"{100 * q['win'][top]:.0f}",
                 WI=f"{100 * sum(w for w, s in zip(q['win'], d['sides']) if s['team'] == 'West Indies'):.0f}", FAV=f"{100 * q['favourites']:.0f}", UPSETS=f"{q['upsets']:.0f}",
                 GAMES=c['matches'], ENGINE=f"{c['loss']['engine']:.3f}", SIDES=f"{c['loss']['sides']:.3f}", EQUAL=f"{c['loss']['equal']:.3f}",
                 OUTE=f"{100 * c['engine']['all_out']:.0f}", OUTR=f"{100 * c['real']['all_out']:.0f}")
    for k, v in words.items():
        assert '{{%s}}' % k in body, k
        body = body.replace('{{%s}}' % k, str(v))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Eternal Cup: a World Cup of the greatest one-day sides</title>
<meta name="description" content="The 32 greatest men's one-day sides of every era in one knockout. Follow a side or predict every match, play it, and see who really should win.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ETERNAL_DATA = "../data/eternal/cup.json?v={ver("data/eternal/cup.json")}";</script>
</head>
<body>
{nav_html('eternal')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['eternal'])}
</main>
</body>
</html>
"""

def mystery_page(body, repo):
    """Mystery Cricketer: assets/mystery.js fetches the players and the order of answers (scripts/mystery.py)."""
    for asset in ('assets/theme.css', 'assets/mystery-core.js', 'assets/mystery.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    data = {k: f'../{f}?v=' + ver(f) for k, f in (('players', 'data/page/mystery.json'), ('answers', 'data/mystery/answers.json'))}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mystery Cricketer: guess today's Test player</title>
<meta name="description" content="A new Test cricketer to guess every day. Name any player since 1877 and six clues show how close you are.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.MYSTERY_DATA = {json.dumps(data)};</script>
</head>
<body>
{nav_html('mystery')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['mystery'])}
</main>
</body>
</html>
"""

def records_page(body, repo):
    """The Record Book: assets/records.js fetches data/records/records.json (scripts/records.py, run by hand). The page quotes data/records/check.json."""
    for asset in ('assets/theme.css', 'assets/records.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    c = json.load(open('data/records/check.json', encoding='utf-8'))
    names = (('gen', 'The Record Book'), ('formula', 'Matches to come, over all matches'), ('tail', 'A curve through the best twenty men'), ('own', 'How often it fell in the last thirty years'))
    rows = ''.join(f'<tr{" class=is-ours" if k == "gen" else ""}><th scope="row">{n}</th><td>{c["loss"][k]:.2f}</td><td>{c["far"][k]:.0f}</td></tr>' for k, n in names)
    miss = sum(r['gen'][0] for r in c['rows'] if (r['fmt'], r['cut']) == ('test', 2016))
    for k, v in dict(sims='2,000', n=c['n'], said=round(c['said']), fell=c['fell'], inside=f"{100 * c['inside']:.0f}%", rows=rows, miss=round(miss), repo=repo).items():
        body = body.replace('{{RB_%s}}' % k.upper(), str(v))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Record Book: freaks, certainties and what falls next</title>
<meta name="description" content="Men’s cricket replayed 2,000 times to see which records were bound to happen and which were freaks, and the chance each one falls by 2030, 2035 and 2040.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.RECORDS = '../data/records/records.json?v={ver("data/records/records.json")}';</script>
</head>
<body>
{nav_html('records')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['records'])}
</main>
</body>
</html>
"""


def arms_page(body, repo):
    """The Arms Race: assets/arms.js fetches the seasons, the frozen forecast and the test (scripts/arms_page.py)."""
    for asset in ('assets/theme.css', 'assets/arms.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    c, r = (json.load(open(f'data/arms-race/{f}.json', encoding='utf-8')) for f in ('check', 'race'))
    for k, v in front.arms_words(c, r, json.load(open('data/ledger/frozen/t20-pace-2026.json', encoding='utf-8'))).items():
        body = body.replace('{{AR_%s}}' % k.upper(), str(v))
    body = body.replace('{{AR_REPO}}', repo)
    files = dict(seasons='data/arms-race/seasons.json', race='data/arms-race/race.json', check='data/arms-race/check.json', frozen='data/ledger/frozen/t20-pace-2026.json')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Arms Race: how fast is T20 changing?</title>
<meta name="description" content="Every season of twelve T20 competitions: what made scoring faster, the batters who were years ahead, and a dated forecast to 2029.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ARMS = {json.dumps({k: f'../{v}?v={ver(v)}' for k, v in files.items()})};</script>
</head>
<body>
{nav_html('arms-race')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['arms-race'])}
</main>
</body>
</html>
"""


def selection_page(body, repo):
    """The Selection Room: assets/selection.js fetches the squads (scripts/sel_page.py). The words quote data/selection/."""
    for asset in ('assets/theme.css', 'assets/selection-core.js', 'assets/selection.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    words, warn = front.selection_words(*(json.load(open(f'data/{f}.json', encoding='utf-8')) for f in ('selection/check', 'selection/rating', 'selection/men', 'even/suspects', 'even/ipl')))
    for k, v in words.items():
        body = body.replace('{{SR_%s}}' % k.upper(), str(v))
    body = body.replace('{{SR_REPO}}', repo)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Selection Room: who would you pick?</title>
<meta name="description" content="Pick an IPL or Syed Mushtaq Ali side and see how much each man moves its chance of winning. Most choices are toss-ups.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.SELECTION = {json.dumps(dict(file='../data/selection/men.json?v=' + ver('data/selection/men.json'), warn=warn), ensure_ascii=False)};</script>
</head>
<body>
{nav_html('selection')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['selection'])}
</main>
</body>
</html>
"""


def captains_page(body, repo):
    """The Captain's Call: assets/captains.js fetches the declarations (scripts/captain_page.py). The words quote data/captains-call/check.json."""
    for asset in ('assets/theme.css', 'assets/captains-core.js', 'assets/captains.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, c = (json.load(open(f'data/captains-call/{f}.json', encoding='utf-8')) for f in ('calls', 'check'))
    for k, v in front.captain_words(d, c).items():
        body = body.replace('{{CC_%s}}' % k.upper(), str(v))
    body = body.replace('{{CC_REPO}}', repo)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Captain’s Call: declare now, or bat on?</title>
<meta name="description" content="Every third-innings declaration in men’s Tests since 2001, with what closing sooner or later was worth. Make the call yourself, then see the odds.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.CAPTAINS = {json.dumps('../data/captains-call/calls.json?v=' + ver('data/captains-call/calls.json'))};</script>
</head>
<body>
{nav_html('captains-call')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['captains-call'])}
</main>
</body>
</html>
"""


def long_game_page(body, repo):
    """The Long Game: assets/long-game.js fetches the Tests, a year at a time (scripts/long_page.py). The page quotes data/long-game/check.json."""
    for asset in ('assets/theme.css', 'assets/long-game-core.js', 'assets/long-game.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, c = (json.load(open(f'data/long-game/{f}.json', encoding='utf-8')) for f in ('index', 'check'))
    b, c, (fell, rose), chase = c['build'], c['final'], d['fell'], c['chase']['final']['100']
    miss = b['calibration']['first late']
    marks = lambda k: (c['loss'][k], *c['parts'][k], c['draw_loss'][k])
    rows = ''.join(f'<tr{" class=is-ours" if k == "model" else ""}><th scope="row">{n}</th>' + ''.join(f'<td>{x:.3f}</td>' for x in marks(k)) + '</tr>'
                   for k, n in (('model', 'The Long Game'), ('lookup', 'Same score, wickets and day in the past'), ('ratings', 'The sides’ past results alone'), ('frequency', 'Innings and day alone')))
    clock = json.load(open('data/long-game/clock.json', encoding='utf-8'))['final']['long']
    words = dict(clock='29 December 2026', clock_new=f"{clock['new']:.3f}", clock_old=f"{clock['old']:.3f}", tests=len(d['tests']), final=c['matches'], fell=fell, rose=rose, rate=f'{100 * rose / fell:.0f}%', rows=rows, old=d['old'], repo=repo, built='{} to {}'.format(*b['years']), was=miss['was'], said=miss['said'],
                 changed='28 December 2026', chase_old=f"{chase['old']:.2f}", chase_new=f"{chase['new']:.2f}")
    for k, v in words.items():
        body = body.replace('{{LG_%s}}' % k.upper(), str(v))
    files = {k: f'../data/long-game/{k}.json?v=' + ver(f'data/long-game/{k}.json') for k in ('index', 'table', *sorted({t[1][:4] for t in d['tests']}))}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Long Game: win, draw and defeat odds for every Test</title>
<meta name="description" content="The chance of a win, a draw and a defeat after every over of {len(d['tests'])} Tests: the greatest turnarounds and escapes, the players who moved them, and odds for any position.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.LONG_GAME = {json.dumps(files, separators=(',', ':'))};</script>
</head>
<body>
{nav_html('long-game')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['long-game'])}
</main>
</body>
</html>
"""

def rain_page(body, repo):
    """The Rain Rule: assets/rain.js fetches the fitted numbers and the real matches (scripts/rain_build.py)."""
    for asset in ('assets/theme.css', 'assets/rain-engine.js', 'assets/rain.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Rain Rule: a fairer target when overs are lost</title>
<meta name="description" content="A T20 rain calculator that keeps a chase as likely as it was, compared with Duckworth-Lewis-Stern, and the real matches where the target was most unfair.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.RAIN_DATA = {json.dumps('../data/rain/rain.json?v=' + ver('data/rain/rain.json'))};</script>
</head>
<body>
{nav_html('rain')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['rain'])}
</main>
</body>
</html>
"""

def selectors_page(body, repo):
    """The Selectors: assets/selectors.js fetches the numbers (scripts/selectors_page.py); the figures in the text come from the same files."""
    for asset in ('assets/theme.css', 'assets/selectors-core.js', 'assets/selectors.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    at = 'data/selectors/'
    p = json.load(open(at + 'page.json', encoding='utf-8'))
    t, c = p['total'], p['check']
    bat = {f: c['projections'][f + ' bat'] for f in ('TEST', 'ODI', 'T20I')}
    out, share = c['league']['left out'], {f: round(100 * b['r_model'] ** 2) for f, b in bat.items()}
    words = dict(sides=f"{t['matches']:,}", drops=f"{t['drops']:,}", men=f"{t['men']:,}", gone=f"{t['drops'] - t['back']:,}", bats=f"{sum(b['matches'] for b in bat.values()):,}", batgain=f"{bat['TEST']['gain']:.0f}%", batgain_odi=f"{bat['ODI']['gain']:.0f}%",
                 batgain_t20=f"{bat['T20I']['gain']:.0f}%", share=f"about {share['TEST']}% in Tests, {share['ODI']}% in ODIs and {share['T20I']}% in T20Is", league=out['gain'], league_lo=f"{out['range'][0]:.1f}", league_hi=f"{out['range'][1]:.1f}",
                 never=c['league']['never capped']['men'], repo=repo)
    for k, v in words.items():
        body = body.replace('{{SL_%s}}' % k.upper(), str(v))
    far = lambda f: f'../{at}{f}.json?v=' + ver(f'{at}{f}.json')
    data = dict(page=far('page'), players=far('players'), files={f[:-5]: far(f[:-5]) for f in sorted(os.listdir(at)) if f.startswith(('TEST-', 'ODI-', 'T20I-'))})
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Selectors: would the numbers pick a better side?</title>
<meta name="description" content="Every men’s international side since 1990 beside the men left out, with what each was likely to do next from earlier matches alone. Look up any player or match.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.SELECTORS_DATA = {json.dumps(data)};</script>
</head>
<body>
{nav_html('selectors')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['selectors'])}
</main>
</body>
</html>
"""

def last_over_page(body, repo):
    """The Last Over: assets/last-over.js fetches the chases, then the 3D ground once a reader starts one. The page quotes scripts/last_over_check.js --write."""
    for asset in ('assets/theme.css', 'assets/last-over-core.js', 'assets/last-over-bowl.js', 'assets/last-over.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    body = quote_check(body)
    data = {k: f'../data/last-over/{k}.json?v=' + ver(f'data/last-over/{k}.json') for k in ('chases', 'days')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Last Over: finish a real IPL chase, or defend it</title>
<meta name="description" content="Bat or bowl the last over of a real IPL chase in a 3D stadium: the real target, the real players, your timing.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.LAST_OVER_DATA = {json.dumps(data)}; {stadium_script()}</script>
</head>
<body>
{nav_html('last-over')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['last-over'])}
</main>
</body>
</html>
"""

def galaxy_page(body, repo):
    """The Galaxy: full width, no d3. assets/galaxy.js fetches the players, and three.js only when the browser has WebGL."""
    for asset in ('assets/theme.css', 'assets/galaxy-core.js', 'assets/galaxy-scene.js', 'assets/galaxy.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    url = lambda path: f'../{path}?v={ver(path)}'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Galaxy: every star is a Test cricketer</title>
<meta name="description" content="Fly through 150 years of Test cricket in 3D. Every player with 10 or more Tests is a star, placed by batting, bowling and time.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.GALAXY_DATA = {json.dumps(dict(players=url('data/galaxy/players.json'), three=url('assets/vendor/three.min.js')))};</script>
</head>
<body>
{nav_html('galaxy')}
<main class="gx-main">
{body}
<div class="site-wrap">
{FOOT.format(repo=repo, page=PAGE_FACTS['galaxy'])}
</div>
</main>
</body>
</html>
"""

def settle_page(body, repo):
    """Getting In: assets/settle.js fetches every batter's level and the tables that play out an innings (scripts/settle_build.py)."""
    for asset in ('assets/theme.css', 'assets/settle-engine.js', 'assets/settle.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Getting In: how hard is each T20 batter to shift?</title>
<meta name="description" content="How likely a T20 batter is to be out on each ball he faces, how many runs he still has coming, and who your best bowler should aim at.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.SETTLE_DATA = {json.dumps('../data/settle/settle.json?v=' + ver('data/settle/settle.json'))};</script>
</head>
<body>
{nav_html('getting-in')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['getting-in'])}
</main>
</body>
</html>
"""

def wins_page(body, repo):
    """Match Winners: assets/wins.js fetches every player's wins, by format and by year, and the record of the checks."""
    for asset in ('assets/theme.css', 'assets/unpack.js', 'assets/wins-core.js', 'assets/wins.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../{f}?v={ver(f)}' for k, f in dict(players='data/wins/players.json', years='data/wins/years.json', check='data/wins/check.json').items()}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Match Winners: how many matches each cricketer won</title>
<meta name="description" content="How many more matches his side won because it had him and not a stand-in: every men's Test, ODI and T20I player in one table, with a range on every number.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.WINS_DATA = {json.dumps(files)};</script>
</head>
<body>
{nav_html('wins')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['wins'])}
</main>
</body>
</html>
"""

def lost_years_page(body, repo):
    """The Lost Years: assets/lost-years.js fetches every gap filled in, and the real record lists (scripts/lost_build.py)."""
    for asset in ('assets/theme.css', 'assets/lost-years.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../data/lost-years/{k}.json?v={ver(f"data/lost-years/{k}.json")}' for k in ('lost', 'top')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Lost Years: what did war, bans and absence take from Test cricketers?</title>
<meta name="description" content="The Test runs Bradman, Hutton, Pollock and hundreds more would probably have made in the years they missed, always with a range, and tested on years we hid.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.LOST_DATA = {json.dumps(files)};</script>
</head>
<body>
{nav_html('lost-years')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['lost-years'])}
</main>
</body>
</html>
"""

def degrees_page(body, repo):
    """Six Degrees of Bradman: scripts/degrees_words.py writes the findings; assets/degrees.js searches the web of teams."""
    import degrees_words
    for asset in ('assets/theme.css', 'assets/degrees-core.js', 'assets/degrees.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    say = degrees_words.words()
    body = re.sub(r'\{\{DG_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Six Degrees of Bradman: who played with whom</title>
<meta name="description" content="Any two men who played international cricket, joined by the shortest chain of teammates, with the match for every link. And a new pair to join every day.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.DEGREES = {json.dumps(f"../data/degrees/web.bin?v={ver('data/degrees/web.bin')}")};</script>
</head>
<body>
{nav_html('degrees')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['degrees'])}
</main>
</body>
</html>
"""


def lines_version():
    """One version for all the files of chances: Name That Match asks for the same addresses as The Greatest Matches, so a reader loads them once."""
    return hashlib.md5(b''.join(open(f, 'rb').read().replace(b'\r\n', b'\n') for f in sorted(glob.glob('data/greatest-matches/*-*.json')))).hexdigest()[:8]


def name_match_page(body, repo):
    """Name That Match: assets/name-match.js plays it, from data/name-match/matches.json (scripts/name_match.py, by hand) and The Greatest Matches' lines."""
    for asset in ('assets/theme.css', 'assets/name-match-core.js', 'assets/name-match.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    men = json.load(open('data/name-match/matches.json', encoding='utf-8'))['matches'].values()
    n, years = (lambda *rules: sum(m['rule'] in rules for m in men)), sorted(m['date'][:4] for m in men)
    say = dict(COUNT=len(men), FROM=years[0], TO=years[-1], BIG=n('final', 'knockout'), CUP=n('cup'), TEST=n('test'), CLOSE=n('close'), ESCAPE=n('escape'))
    body = re.sub(r'\{\{NM_(\w+)\}\}', lambda x: str(say[x[1]]), body)
    data = ['../data/name-match/matches.json?v=' + ver('data/name-match/matches.json'), '?v=' + lines_version()]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Name That Match: a daily cricket puzzle</title>
<meta name="description" content="One famous match, shown only as each side’s chance of winning. Name the sides and the year. Each wrong guess brings a clue, and there is a new match every day.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.NAME_MATCH = {json.dumps(data)};</script>
</head>
<body>
{nav_html('name-match')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['name-match'])}
</main>
</body>
</html>
"""


def grid_page(body, repo):
    """The Grid: assets/grid.js plays it, from data/grid/ (scripts/grid.py, grid_days.js)."""
    for asset in ('assets/theme.css', 'assets/grid-core.js', 'assets/grid.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    core = open('assets/grid-core.js', encoding='utf-8').read()
    c, last = json.load(open('data/grid/twice.json', encoding='utf-8')), datetime.date.fromisoformat(json.load(open('data/grid/men.json', encoding='utf-8'))['through'])
    fewest, known = re.search(r'FEWEST = (\d+), KNOWN = (\d+)', core).groups()
    say = {'THROUGH': f'{last.day} {last:%B %Y}', 'MEN': f"{c['men']:,}", 'MARKS': f"{c['marks']:,}", 'FEWEST': fewest, 'KNOWN': known, **{k: f"{n:,}" for k, n in c['missing'].items()}}
    body = re.sub(r'\{\{GR_(\w+)\}\}', lambda x: say[x[1]], body)
    data = [f'../data/grid/{f}.json?v=' + ver(f'data/grid/{f}.json') for f in ('men', 'days')]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Grid: a daily cricket puzzle</title>
<meta name="description" content="Nine squares, nine guesses. Name a cricketer who fits each row and column. The same grid for everyone, new every day, and as many more as you like.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.GRID = {json.dumps(data)};</script>
</head>
<body>
{nav_html('grid')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['grid'])}
</main>
</body>
</html>
"""


def higher_page(body, repo):
    """Higher or Lower: assets/higher.js unpacks the questions scripts/higher.py drew."""
    for asset in ('assets/theme.css', 'assets/higher-core.js', 'assets/higher.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    pools = sorted(glob.glob('data/higher/pool-*.json'))
    at = lambda p: f"../{p.replace(os.sep, '/')}?v={ver(p)}"
    d = datetime.date.fromisoformat(json.load(open('data/higher/days.json', encoding='utf-8'))['through'])
    say = dict(THROUGH=f'{d.day} {d:%B %Y}', POOL=f"{json.load(open(pools[0], encoding='utf-8'))['n']:,}")
    body = re.sub(r'\{\{HL_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Higher or Lower: a daily cricket game</title>
<meta name="description" content="Two cricket facts: which is higher? Ten new questions a day, the same for everyone, and one miss ends the run.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.HIGHER = {json.dumps(dict(days=at('data/higher/days.json'), pool=[at(p) for p in pools]))};</script>
</head>
<body>
{nav_html('higher')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['higher'])}
</main>
</body>
</html>
"""


def greatest_words(p, m, c):
    """The Greatest, Your Way: the sentences that carry figures. The checks stop the build if the words would no longer be true."""
    H, men = c['halves'], sorted((x + [m['men'][i][1]] for i, x in enumerate(p['men']) if x), key=lambda x: -x[0][2])
    first, often = max(men, key=lambda x: x[0][0]), men[0]
    ways, ever = sum(1 for x in men if x[3]), sum(1 for x in men if x[0][0])
    pc = lambda v: f'{100 * v:.0f}%'
    assert first[0][0] < .5 and often[0][2] > .5 and all(H[f]['peak']['held'] < .35 * H[f]['peak']['stood_out'] for f in H) and all(H[f][k][2] < .3 for f in H for k in ('away', 'strong', 'big'))
    assert all(H[f]['big'][1] < .35 for f in H) and all(H[f]['peak']['repeats'] > H[f]['peak']['by_luck'] for f in H)
    li = lambda *v: ''.join(f'<li>{x}</li>' for x in v)
    big = ' '.join(f"{c['info'][f]['big']} of {c['info'][f]['matches']:,} {n}" + (',' if f == 'TEST' else ' and' if f == 'ODI' else '') for f, n in (('TEST', 'Tests'), ('ODI', 'ODIs'), ('T20I', 'T20Is')))
    return {
        'LEDE': f"It depends what you value. So move the sliders and see who comes first. We also tried {p['mixes']:,} mixes of values, to find who is great however you look at it and who needs one view.",
        'MIXES': f"{p['mixes']:,}",
        'MANY': f"We tried {p['mixes']:,} reasonable mixes. {first[-1]} comes first most often, in {pc(first[0][0])} of them. {often[-1]} is in the top ten most often, in {pc(often[0][2])}. {ever} men come first in at least one, and nobody in half. Every mix here counts both batting and bowling, one of them perhaps for half, which helps the men who did both.",
        'BELIEVE': f"For each man we looked for the mix nearest the middle that puts him first, over the whole of every slider. {ways} of the {p['all']:,} men have one. For the rest we found none in {p['draws']:,} tries, though a rare one could have slipped past.",
        'PARTS': li(
            'Every slider weighs one figure, from <a href="../wins/">Match Winners</a>: how many more matches his side won because it had him and not a stand-in. It is set against his own time, and counts men’s Tests, ODIs and T20Is between the full members.',
            f"<b>Best years</b> are the five in a row that lift him most. They are mostly luck. In Tests, men’s best five years stood {H['TEST']['peak']['stood_out']:.3f} wins a match above their usual in half of the matches, and only {H['TEST']['peak']['held']:.3f} in the other half. Some rises are real, so we count them, but pulled well back towards his usual.",
            '<b>Away</b> and <b>strong opponents</b> count what he did there. They don’t say he rose to it: being better there than elsewhere hardly shows up again in his other matches.',
            f"<b>Big matches</b> are World Cups, Champions Trophies, T20 World Cups, Test Championship finals and the last Test of a series that could still be won: {big}. They are few, so the ranges are wide.",
            '<b>Eras with few sides</b> marks a year down by how few sides were playing, against today. Whether old cricket was weaker is your call; our figures can’t tell.'),
        'MISSING': li(
            '<b>Nerve.</b> We tried six ways to find men who are better when it matters most, and none passed. So “big matches” means results in them, never nerve.',
            '<b>Fielding, keeping and captaincy.</b> The records don’t say enough about them to put them in wins. That is hard on Gilchrist, Sobers and Brearley.',
            '<b>The IPL and other T20 leagues.</b> Match Winners’ figures failed their test there.',
            '<b>How good the cricket was.</b> We couldn’t show that men of one era would beat men of another, so there is no slider that pretends to.'),
        'SCALE': 'A win in a Test, a win in a T20I and a good five years aren’t the same thing, so something has to put them on one scale. Ours sets the ten best men at each to 100. We ran every mix again on three other scales.',
        'SCALES': ''.join(f"<tr><th scope=\"row\">{n}</th><td class=\"is-n\">{pc(p['same'][k]['first'])}</td><td class=\"is-n\">{p['same'][k]['ten']:.1f} of 10</td></tr>" for k, n in (('spread', 'By how far men differ'), ('win', 'A win is a win, in any format'), ('place', 'Points for places, 1st to 100th')))}


def greatest_page(body, repo):
    """The Greatest, Your Way: assets/greatest.js weighs data/greatest/men.json as the reader likes (scripts/greatest_data.py, which runs greatest_mixes.js)."""
    for asset in ('assets/theme.css', 'assets/greatest-core.js', 'assets/greatest.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    p, m, c = (json.load(open(f'data/greatest/{k}.json', encoding='utf-8')) for k in ('page', 'men', 'check'))
    say = {'REPO': repo, **greatest_words(p, m, c)}
    body = re.sub(r'\{\{GY_(\w+)\}\}', lambda x: str(say[x[1]]), body)
    files = {**{k: f'../data/greatest/{k}.json?v={ver(f"data/greatest/{k}.json")}' for k in ('men', 'page')}, 'year': int(p['last'][:4])}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Greatest, Your Way: who is the greatest cricketer?</title>
<meta name="description" content="Peak or long career, Tests or white ball, batting or bowling? Say what you value and see who comes first, then how often each man does in {p['mixes']:,} other mixes.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.GREATEST = {json.dumps(files)};</script>
</head>
<body>
{nav_html('greatest')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['greatest'])}
</main>
</body>
</html>
"""


def turning_words(p, c, ten, low, n):
    """The Turning Points' sentences that carry figures. The checks stop the build if the words would no longer be true."""
    K, cups = c['kinds'], [x for x in p['cups'] if x]
    assert [K[k]['passed'] for k in p['kinds']] == [True, True, False, False] and all(v['passed'] for v in c['stages'].values()) and p['famous'][2]['rank'] == 1 and .08 <= ten < .095
    mean = lambda f: sum(f(x['s']) for x in cups) / n
    return {
        'LEDE': f"In the 2007 T20 World Cup final Pakistan needed six from four balls. Misbah scooped the next one to short fine leg, and 53 points of title chance went with it. No other ball in the {n} World Cups, Champions Trophies and T20 World Cups we could read moved a title as much.",
        'LIST': 'In a final that is the chance of the match itself; earlier on, a match is only part of the title. Pick one to change it.',
        'SHARE': f"Mostly the quiet ones, and there are thousands of them. In an average tournament the ten biggest balls moved {100 * ten:.0f}% of all the title chance that changed hands, and the hundred biggest {100 * mean(lambda s: s['hundred'] / s['all']):.0f}%. But the quietest thousand moved about {100 * mean(lambda s: s['quiet'] / s['all']):.1f}%: those are mostly from matches already decided.",
        'TEST': f"We went back to the morning of every match and asked who would win the title. World Cups, Champions Trophies and T20 World Cups passed. The T20 leagues beat equal chances, but their odds weren’t bold enough to pass our rule, and the Blast’s lead could be luck. So no IPL or other league balls are listed.",
        'FACTS': ''.join(f'<li>{x}</li>' for x in (
            'Our odds know the score, the wickets and the balls left, and how strong the sides are. They don’t know who is batting, on strike or bowling.',
            'They are weakest in tight one-day finishes, and we say so beside those balls.',
            f"{p['matches']} of the {sum(x['s']['of'] for x in cups)} matches are read. Rain or missing ball-by-ball files rule out the rest, and in some rain-cut matches only the end of the chase counts.",
            'Our ball-by-ball files of World Cups start in 2003, so 1983, 1996 and 1999 aren’t here.',
            'The Test Championship isn’t listed: three finished seasons are too few to test its table. No ball in its three finals moved the title by more than about 16 points; the biggest was Boult getting Pant out in 2021.'))}


def turning_page(body, repo):
    """The Turning Points: assets/turning.js draws data/turning/ (scripts/turning_page.py, by hand)."""
    for asset in ('assets/theme.css', 'assets/turning-core.js', 'assets/turning.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    p, c = (json.load(open(f'data/turning/{k}.json', encoding='utf-8')) for k in ('page', 'check'))
    cups = [x for x in p['cups'] if x]
    share = lambda f: sum(f(x['s']) for x in cups) / len(cups)
    ten, low = share(lambda s: s['top'] / s['all']), share(lambda s: s['below'] / s['all'])
    row = lambda n, v: f"<tr><th scope=\"row\">{n}</th><td class=\"is-n\">{v['cups']}</td><td class=\"is-n\">{v['loss']:.2f}</td><td class=\"is-n\">{v['equal']:.2f}</td><td>{'Passed' if v['passed'] else 'Failed, left out'}</td></tr>"
    say = {'REPO': repo, 'ROWS': ''.join(row(n, v) for g in ('stages', 'kinds') for n, v in c[g].items()), **turning_words(p, c, ten, low, len(cups))}
    body = re.sub(r'\{\{TP_(\w+)\}\}', lambda x: str(say[x[1]]), body)
    files = {k: f'../data/turning/{k}.json?v={ver(f"data/turning/{k}.json")}' for k in ('page', 'balls')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Turning Points: which ball changed cricket most?</title>
<meta name="description" content="The single balls that moved a World Cup, Champions Trophy, IPL or T20 league title most. Give any of them another ending and see how every side’s chance changes.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.TURNING = {json.dumps(files)};</script>
</head>
<body>
{nav_html('turning')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['turning'])}
</main>
</body>
</html>
"""


def one_fifty_page(body, repo):
    """One Hundred and Fifty: every word from data/one-fifty/page.json (scripts/one_fifty.py); assets/one-fifty.js draws its chart."""
    for asset in ('assets/theme.css', 'assets/one-fifty.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    p, e = json.load(open('data/one-fifty/page.json', encoding='utf-8')), html.escape
    card = lambda what, c, n='': f'<div><dt>{what}</dt><dd><h3{n}>{e(c["head"])}</h3><p>{e(c["say"])}</p><a href="../{e(c["link"][0])}">{e(c["link"][1])}</a></dd></div>'
    chapters = '\n'.join(
        f'<article class="of-ch" id="d{c["d"]}"><p class="of-when">{e(c["name"])}</p><h2>{e(c["head"])}</h2><p>{e(c["say"])}</p>'
        f'<p class="of-small">{c["tests"]} Tests between {c["sides"]} sides. {e(c["ruled"])}</p>'
        f'<dl class="of-three">{card("The match", c["match"])}{card("The man", c["man"])}{card("The number", c["number"], chr(32) + "class=" + chr(34) + "of-n" + chr(34))}</dl></article>' for c in p['chapters'])
    n, M = p['next'], p['measures']
    ahead = '' if not n else (
        f'  <section class="of-next" aria-labelledby="of-next"><h2 class="tc-h2" id="of-next">What might fall next?</h2><p>{e(n["who"])}’s {n["value"]:,} is the most Test runs anyone has made. {e(n["man"])} has {n["now"]:,}. '
        f'Our forecast gives the record a {n["p"]}% chance of falling by the end of {n["by"]}, most likely to {e(n["man"])}.</p><p>That kind of forecast passed its test: of {n["asked"]} old records, it said {n["said"]} would fall and {n["fell"]} did. '
        f'It can still be wrong. In the last ten years of the test it expected {n["late"][0]} Test records to fall, and {n["late"][1] or "none"} did.</p><p><a href="../records/">The Record Book</a></p></section>')
    cell = lambda m, v: f'{v:.{m["dp"]}f}' + ('%' if m['unit'] == '%' else '')
    table = ('<table><thead><tr><th scope="col">Decade</th><th scope="col">Tests</th>' + ''.join(f'<th scope="col">{e(m["name"])}{"" if m["unit"] in ("%", "runs", "sides") else f" ({m["unit"]})"}</th>' for m in M.values()) + '</tr></thead><tbody>'
             + ''.join(f'<tr><th scope="row">{e(c["name"])}</th><td>{c["tests"]}</td>' + ''.join(f'<td>{cell(m, m["decades"][i])}</td>' for m in M.values()) + '</tr>' for i, c in enumerate(p['chapters'])) + '</tbody></table>')
    say = dict(LEDE=f'The first Test began on 15 March 1877. There have been {p["tests"]:,} men’s Tests in all. Scroll through them decade by decade, and see what changed most in each.',
               CHAPTERS=chapters, NEXT=ahead, TABLE=table,
               THIN=f'Old scorecards say less. They give the balls a batter faced for {p["faced"][0]}% of innings before 1950, against {p["faced"][1]}% since 2000, and our files have no minutes at all. So nothing here rests on either. The balls bowled are there for every Test.')
    body = re.sub(r'\{\{OF_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>150 years of Test cricket: what changed, decade by decade</title>
<meta name="description" content="Test cricket turns 150 on 15 March 2027. One scroll through every decade: what changed most, and one match, one man and one number from each.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ONE_FIFTY = '../data/one-fifty/page.json?v={ver("data/one-fifty/page.json")}';</script>
</head>
<body>
{nav_html('150')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['150'])}
</main>
</body>
</html>
"""

def unfinished_words(p, c):
    """Unfinished Business' sentences that carry figures. The checks stop the build if the words would no longer be true."""
    R, T, n = p['rows'], p['teams'], len(p['rows'])
    top = [max(r[10], 100 - r[10]) for r in R]
    sure, level = sum(t >= 90 for t in top), sum(t <= 60 for t in top)
    last = [r for r, t in zip(R, top) if r[6] == 3 and r[9] == 9 and t >= 90 and (r[10] >= 50) == (r[7] == 1)]
    sides = sorted((s for s in p['sides'] if s[1] >= 20), key=lambda s: -s[2] / s[1])
    nz, eng = (next(s for s in p['sides'] if T[s[0]] == x) for x in ('New Zealand', 'England'))
    assert nz[2] / nz[1] > .4 and nz[4] == min(s[4] for s in sides) and eng[4] == max(s[4] for s in sides)
    famous = {k: R[i] for k, i in p['famous']}
    ot, cardiff, durban, sydney = (famous[k] for k in ('Old Trafford 2005', 'Cardiff 2009', 'Durban 1939', 'Sydney 2021'))
    assert ot[10] > 95 and cardiff[10] < 1 and 5 < durban[10] < 15 and 40 < sydney[10] < 60
    won = [s for s in p['series'] if s[4] != s[5]]
    flips = [s for s in won if (s[7] if s[4] > s[5] else s[9]) < 50]
    ashes = next(s for s in p['series'] if s[0] == '2009' and {T[s[1]], T[s[2]]} == {'England', 'Australia'})
    assert ashes[4] != ashes[5] and max(ashes[7:]) == ashes[9] and T[ashes[1]] == 'England'
    w = p['wtc'][0]['rows']
    kiwi = next(r for r in w if r[0] == 'New Zealand')
    eng_ = next(r for r in w if r[0] == 'England')
    assert eng_[2] - eng_[1] > 5 and eng_[3] > .5 and kiwi[1] == kiwi[2] and kiwi[3] < .25 and {r[0] for r in w[:2]} == {'India', 'New Zealand'} and all(r[3] > .95 for x in p['wtc'][1:] for r in x['rows'][:2])
    eras = [100 * e[2] / e[1] for e in p['eras'] if e[1] >= 50]
    assert all(all(c[g]['rules'].values()) for g in 'AB') and not all(c['day']['rules'].values()) and max(eras) - min(eras) < 10
    pc = lambda v: f'{v:.0f}%'
    return {
        'LEDE': f"Old Trafford, 2005: Australia’s last pair held on, 52 runs short. With no clock England win that {ot[10]:.0f} times in 100. We played all {n} drawn men’s Tests since 1877 on from where they stopped, until somebody won.",
        'STOLEN': f"In {sure} of the {n}, one side had at least a nine in ten chance of winning when time or rain ended it. In {len(last)} of those the last pair was batting to save it. We can’t rank the most certain ones: beyond 99% the sums have no more to say, so those are newest first.",
        'LEVEL': f"Only {level}, about one in {n / level:.0f}: neither side had more than a 60% chance. Sydney 2021 was one. Nearly a third were as good as won, and that has hardly moved in any decade since the 1950s.",
        'SAVED': f"New Zealand. In {nz[2]} of their {nz[1]} draws the other side was well on top, and playing them all out would have cost them about {-nz[4]:.0f} more defeats than wins. England were denied most: about {eng[4]:.0f} more wins than defeats.",
        'SIDES': ''.join(f'<tr><th scope="row">{T[s[0]]}</th><td class="is-n">{s[1]}</td><td class="is-n">{s[2]}</td><td class="is-n">{s[3]}</td><td class="is-n">{"+" if s[4] > 0 else "−"}{abs(s[4]):.0f}</td></tr>' for s in sides),
        'SERIES': f"Of {len(won)} series that somebody won with a draw along the way, {len(flips)} would more likely than not have ended differently. The Ashes of 2009 is one: England won it 2–1, but with Cardiff and Edgbaston played out Australia win the series {ashes[9]:.0f} times in 100.",
        'WTC': f"New Zealand won the first World Test Championship in 2021, and had no draws of their own on the way to the final. But {p['wtc'][0]['drawn']} other Tests were drawn. With those played out New Zealand reach the final only about {100 * kiwi[3]:.0f} times in 100, because England usually gain a lot and climb past them. The finalists of 2023 and 2025 stay the same.",
        'WTC_ROWS': ''.join(f'<tr><th scope="row">{a}</th><td class="is-n">{b:.1f}%</td><td class="is-n">{x:.1f}%</td><td class="is-n">{pc(100 * q) if q >= .005 else "–"}</td></tr>' for a, b, x, q in w[:4]),
        'TEST': f"Nobody can know how a drawn Test would have ended. So we took Tests that did finish, stopped them where draws usually end, and called the winner. The odds were built on odd years only and marked once on even ones. They beat every simple rule by a long way, and sides given 70% won about 70% of the time.",
        'ROWS': ''.join(f'<tr><th scope="row">{name}</th><td class="is-n">{c[g]["tests"]}</td><td class="is-n">{c[g]["loss"]:.2f}</td><td class="is-n">{c[g]["rivals"]["leader"]:.2f}</td><td class="is-n">{c[g]["rivals"][c[g]["strength"]]:.2f}</td><td class="is-n">0.69</td></tr>'
                        for g, name in (('A', 'Scorecards only, 1880 on'), ('B', 'Ball by ball, 2002 on'))),
        'FACTS': ''.join(f'<li>{x}</li>' for x in (
            f"<b>One more day failed.</b> We also tried giving each Test just 90 more overs. Those odds beat the simple rules too, but were too timid about who would win, so they broke our rule and aren’t here.",
            'The odds know the score, the wickets left, how the match has gone for both sides, the scoring of the time, and how strong the sides were. They don’t know who was batting, who was hurt or how the pitch was wearing. At Sydney in 2021 two of India’s men were injured.',
            'A side playing for a draw bats differently from one that can win. With no clock both would have played on differently from the first day. We only play on from the end.',
            f"In {sum(r[6] < 2 for r in R)} of these Tests hardly half the match was played. There the chances lean on who was stronger.",
            f"Even Durban in 1939, meant to be played to a finish, wasn’t: after ten days England had a boat to catch, 42 runs short with five wickets left. We make them {100 - durban[10]:.0f}% to have won.")),
    }


def race_page(body, repo):
    """The Race: assets/race.js draws data/race/*.json (scripts/race.py)."""
    for asset in ('assets/theme.css', 'assets/race.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    from race import ENOUGH
    said = [f'{ENOUGH[f, "bat"]:,} runs or {ENOUGH[f, "bowl"]} wickets in {n}' for f, n in (('TEST', 'Tests'), ('T20I', 'T20Is'))]
    assert ENOUGH['TEST', 'bat'] == ENOUGH['ODI', 'bat'] and ENOUGH['TEST', 'bowl'] == ENOUGH['ODI', 'bowl']
    body = body.replace('{{RC_ENOUGH}}', f'{said[0]} or ODIs, or {said[1]}')
    files = {k: f'../data/race/{k}.json?v={ver(f"data/race/{k}.json")}' for k in ('page', *(f'{f}-{k}' for f in ('TEST', 'ODI', 'T20I') for k in ('bat', 'bowl')))}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Race: cricket careers run against each other, and who led the world</title>
<meta name="description" content="Pick up to six men and watch their runs, hundreds or wickets climb. And see who led the world at any moment since 1877.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.RACE = {json.dumps(files)};</script>
</head>
<body>
{nav_html('race')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['race'])}
</main>
</body>
</html>
"""


def reach_page(body, repo):
    """Within Reach: assets/reach.js draws data/reach/page.json (scripts/reach.py)."""
    for asset in ('assets/theme.css', 'assets/reach.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    P = json.load(open('data/reach/page.json', encoding='utf-8'))
    from reach import FEWEST
    for k, v in (('QUIET', {6: 'six'}.get(P['quiet'], P['quiet'])), ('MONTHS', P['months']), ('TOP', P['top']), ('RECENT', P['recent']), ('FAR', P['far']), ('FEWEST', {5: 'five'}.get(FEWEST, FEWEST))):
        body = body.replace(f'{{{{WR_{k}}}}}', str(v))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Within Reach: the milestones and records cricketers are closing in on</title>
<meta name="description" content="Who is about to reach a round number, pass a great or take a record, in Tests, ODIs and T20Is. Simple arithmetic, new every week.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.REACH = '../data/reach/page.json?v={ver("data/reach/page.json")}';</script>
</head>
<body>
{nav_html('reach')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['reach'])}
</main>
</body>
</html>
"""


def belt_page(body, repo):
    """The Belt: assets/belt.js draws data/belt/page.json (scripts/belt.py)."""
    for asset in ('assets/theme.css', 'assets/belt.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Belt: who holds cricket’s title, passed on by every defeat?</title>
<meta name="description" content="Beat the holder and the belt is yours. Follow it through every men’s Test, ODI and T20I since 1877, and see who has it now.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.BELT = '../data/belt/page.json?v={ver("data/belt/page.json")}';</script>
</head>
<body>
{nav_html('belt')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['belt'])}
</main>
</body>
</html>
"""


def pairs_words(p, old):
    """The Pairs' sentences that carry figures. The checks stop the build if the words would no longer be true."""
    T, O, W = p['formats']
    names = {n[1]: int(i) for i, n in p['names'].items()}
    two = sorted((names['jack-hobbs'], names['herbert-sutcliffe']))
    n, outs, runs = next(r[2:5] for r in T['best']['0']['avg'] if r[:2] == two)
    others = []
    for slug in ('jack-hobbs', 'herbert-sutcliffe'):
        h = 0
        for c in slug:
            h = (h * 33 + ord(c)) % 65521
        rows = json.load(open(f'data/stands/{h % 256:02x}.json', encoding='utf-8'))[slug][0][0]
        others.append((sum(r[3] for r in rows) - runs) / (sum(r[2] for r in rows) - outs))
    assert min(p['beat'][0][0] / p['beat'][0][1], p['beat'][1][0] / p['beat'][1][1]) > .5 and T['first'][:4] == '1877' and O['first'][:4] == '1971' and W['first'][:4] == '2005'
    r = T['rescues']['runs'][0]
    man = lambda i: p['names'][str(i)][0]
    good = sum(old[f]['falls that fit'] for f in old if f != 'apart')
    assert good == sum(old[f]['falls'] for f in old if f != 'apart')
    share = sum(old[f]['same'] for f in ('TEST', 'ODI')) / sum(old[f]['stands'] for f in ('TEST', 'ODI'))
    li = lambda *x: ''.join(f'<li>{t}</li>' for t in x)
    return {
        'PR_LEDE': f'Jack Hobbs and Herbert Sutcliffe averaged {runs / outs:.0f} together in Tests. With everyone else, Hobbs’ stands averaged {others[0]:.0f} and Sutcliffe’s {others[1]:.0f}. Pick any two men to see every stand they shared, or one man to see all his partners.',
        'PR_RESCUE': f'{man(r[0])} and {man(r[1])} came together at {r[5]} for {r[4] - 1} and added {r[2]}{"" if r[3] else "*"}. These are the biggest stands by pairs who came in with their side in real trouble.',
        'PR_CLICK': f'We can’t say so, and this page doesn’t. It only counts. Of the {p["beat"][0][1]} Test pairs with 20 stands or more, {p["beat"][0][0]} averaged more together than either man did with everyone else. But good batters bat with good batters, and “everyone else” includes the tail. When Myth Lab allowed for who the two men were, it found <a href="../myths/#say-chemistry">no sign that some pairs just click</a>.',
        'PR_BACK': li(
            f'<b>Tests: from the first, in March 1877.</b> {T["matches"]:,} matches, to {front.day(T["last"])}. By the official count {T["missing"]} are missing. We have none of Afghanistan’s since {front.day(T["afghan"][1])}.',
            f'<b>One-day internationals: from the first, in January 1971.</b> {O["matches"]:,} matches, to {front.day(O["last"])}. By the official count {O["missing"]} are missing. {O["afghan"][0]} are Afghanistan’s, the last on {front.day(O["afghan"][1])}. {O["empty"]} matches on file have no stand listed.',
            f'<b>T20 internationals: from the first, in February 2005.</b> {W["matches"]:,} matches, to {front.day(W["last"])}: only those counted on our T20I ratings, mostly between the leading sides. Just {W["afghan"][0]} are Afghanistan’s, because our main source leaves that side out.',
            f'<b>Left out:</b> {p["nameless"]} stands where the file doesn’t name one of the men, Super Overs, and league and other domestic cricket. Men’s cricket only.'),
        'PR_STANDS': f'{p["stands"]:,}',
        'PR_SHARE': f'{100 * share:.1f}%',
        'PR_FACTS': li(
            'Where we have every ball, a stand is all the runs while those two were in. Older matches come from the scorecards, with runs taken from the fall of wickets.',
            f'For the older scorecards the second program built the stands from the batting order and the fall of wickets, without looking at the partnership list. The {100 - 100 * share:.1f}% that didn’t match are nearly all innings where a man went off hurt, or where the card lists the openers out of order. All {good:,} falls of wicket fit the stands we show.',
            'If a man goes off hurt, that stand is over but not out, and his partner starts a new one. If the two bat together again later, that’s another stand.',
            'Some old cards don’t say what the score was when a man went off hurt. There we use the card’s own runs for the stand, which can be a run or two out.',
            f'Men who share a name are kept apart, by number and not by name. There are {p["men"]:,} men here and {p["pairs"]:,} pairs.',
            'The lists by average need 20 stands for any wicket, 10 for each of the first six and 5 after that. In T20Is it’s 10, 5 and 3. We set that before seeing any list.'),
    }


def pairs_page(body, repo):
    """The Pairs: assets/pairs.js draws data/stands/ (scripts/stands.py)."""
    for asset in ('assets/theme.css', 'assets/find-man.js', 'assets/pairs.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    for k, v in pairs_words(*(json.load(open(f'data/stands/{k}.json', encoding='utf-8')) for k in ('page', 'old'))).items():
        body = body.replace('{{' + k + '}}', v)
    files = {k: f'../data/stands/{k}.json?v={ver(f"data/stands/{k}.json")}' for k in ('page', 'men')}
    files.update(shelves='../data/stands/', v=hashlib.sha256(b''.join(open(f'data/stands/{i:02x}.json', 'rb').read().replace(b'\r\n', b'\n') for i in range(256))).hexdigest()[:8])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Pairs: every batting partnership</title>
<meta name="description" content="Pick any two men and see every stand they shared in Tests, ODIs and T20Is, the best pairs for each wicket, and the great rescues.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.PAIRS = {json.dumps(files)};</script>
</head>
<body>
{nav_html('pairs')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['pairs'])}
</main>
</body>
</html>
"""


def fortress_page(body, repo):
    """The Fortress: assets/fortress.js draws data/fortress/ (scripts/fortress.py)."""
    for asset in ('assets/theme.css', 'assets/fortress.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Fortress: the longest unbeaten and winning runs in cricket</title>
<meta name="description" content="The hardest places to win and the longest runs in men’s Tests, ODIs, T20Is and leagues: at home, away and at every ground, who ended them, and which are still going.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.FORTRESS = {{{', '.join(f"{k}: '../data/fortress/{k}.json?v={ver(f'data/fortress/{k}.json')}'" for k in ('page', 'TEST', 'ODI', 'T20I', 'LEAGUES'))}}};</script>
</head>
<body>
{nav_html('fortress')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['fortress'])}
</main>
</body>
</html>
"""


def unlucky_page(body, repo):
    """The Unluckiest Cricketers: assets/unlucky.js draws data/unlucky/page.json, and fetches men.json when somebody searches (scripts/unlucky.py)."""
    for asset in ('assets/theme.css', 'assets/find-man.js', 'assets/unlucky.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../data/unlucky/{k}.json?v={ver(f"data/unlucky/{k}.json")}' for k in ('page', 'men')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Unluckiest Cricketers: right man, wrong team</title>
<meta name="description" content="Who gave the most to his side and won least for it? The unluckiest and luckiest men in Tests, ODIs and T20Is, and the best who were never world champions.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.UNLUCKY = {json.dumps(files)};</script>
</head>
<body>
{nav_html('unlucky')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['unlucky'])}
</main>
</body>
</html>
"""


def your_age_page(body, repo):
    """At Your Age: assets/your-age.js does the sums in the reader's browser from data/your-age/ (scripts/your_age.py). The birthday never leaves the page."""
    for asset in ('assets/theme.css', 'assets/your-age.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d = json.load(open('data/your-age/men.json', encoding='utf-8'))
    for k, v in dict(MEN=len(d['names']), LEFT=d['left'][0], NEW=d['left'][1]).items():
        body = body.replace('{{YA_' + k + '}}', f'{v:,}')
    files = {k: f'../data/your-age/{k}.json?v={ver(f"data/your-age/{k}.json")}' for k in ('men', 'greats')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>At Your Age: what had cricketers done when they were as old as you?</title>
<meta name="description" content="Type your birthday and see who had finished, who hadn’t started and what the greats had done at exactly your age. Your birthday stays on your device.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.YOURAGE = {json.dumps(files)};</script>
</head>
<body>
{nav_html('your-age')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['your-age'])}
</main>
</body>
</html>
"""


def unfinished_page(body, repo):
    """Unfinished Business: assets/unfinished.js draws data/unfinished/page.json (scripts/unfinished.py, by hand)."""
    for asset in ('assets/theme.css', 'assets/unfinished.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    say = unfinished_words(*(json.load(open(f'data/unfinished/{k}.json', encoding='utf-8')) for k in ('page', 'check')))
    body = re.sub(r'\{\{UB_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Unfinished Business: who would have won the drawn Tests?</title>
<meta name="description" content="Every drawn men’s Test since 1877, played on until somebody wins. Find any draw and see who was going to win it.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.UNFINISHED = '../data/unfinished/page.json?v={ver("data/unfinished/page.json")}';</script>
</head>
<body>
{nav_html('unfinished')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['unfinished'])}
</main>
</body>
</html>
"""


def odds_words(p, c):
    """Against All Odds' sentences that carry figures. The checks stop the build if the words would no longer be true."""
    L, F, R = p['lists'], p['facts'], c['res']
    form = dict(TEST='Tests', ODI='ODIs', T20I='T20 internationals', LEAGUE='T20 leagues')
    job = dict(bat='innings', bowl='spells', both='bat and ball')
    name = lambda k: f"{form[k.split('_')[0]]}, {job[k.split('_')[1]]}"
    come = lambda x: f"{x['came']:,} ({x['due']:,.0f})"
    assert sorted(c['out']) == ['LEAGUE both', 'T20I both'] and L['TEST_bat']['came'] > 1.4 * L['TEST_bat']['due'] and L['ODI_bat']['came'] > 1.2 * L['ODI_bat']['due']
    assert F['rarer'] < 20 and p['lists']['TEST_bat']['rows'][0][0] == 'Tip Foster' and 1.15 < R['ODI bat']['honest']['100']['ratio'] < 1.25
    many = sum(L[k]['days'] for k in L if not k.endswith('both'))
    return {
        'LEDE': f"Trent Bridge, 2013. Ashton Agar, 19 and on debut, comes in last and makes 98. Men in his place usually made about 5. We asked how likely a day like that was for the man who had it, and did the same for {many:,} innings and spells.",
        'LISTS': f"A last man’s 98 can beat a great’s 200. Of the {F['doubles']} double hundreds in these Tests, our model puts only {F['rarer']} ahead of Agar’s day. Half of all hundreds were 1 in {F['hundreds']} days or likelier for the man who made them, and half of all double hundreds 1 in {F['usual']} or likelier.",
        'LUCK': f"So much cricket is played that freak days have to happen, and most lists hold about as many as they should. In Test batting, luck alone should give about {L['TEST_bat']['due']:.0f} innings rarer than 1 in {L['TEST_bat']['cap']:,}, and there were {L['TEST_bat']['came']}. Batters in Tests and ODIs have beaten the odds a bit more often than they should, so our longest odds there are a little too long.",
        'LUCK_ROWS': ''.join(f'<tr><th scope="row">{name(k)}</th><td>1 in {v["cap"]:,}</td><td class="is-n">{v["days"]:,}</td><td class="is-n">{v["due"]:.0f}</td><td class="is-n">{v["came"]}</td></tr>' for k, v in L.items()),
        'TEST': "We wrote the test down first. Each year was read by a model that knew only the years before it. We settled the method on even years, then marked the odd years once. Rare days came about as often as we said, by place in the order and by era, and our odds beat a plain spread around each man’s own average in all four formats, for batting and for bowling.",
        'ROWS': ''.join(f'<tr><th scope="row">{name(k.replace(" ", "_"))}</th>' + ''.join(f'<td class="is-n">{come(m["honest"][n])}</td>' for n in ('10', '100', '1000')) + '</tr>' for k, m in R.items() if k not in c['out']),
        'FACTS': ''.join(f'<li>{x}</li>' for x in (
            '<b>Bat and ball in T20s failed.</b> Days good with both came less often than we said, so those formats have none.',
            '<b>We stop where the test stops.</b> “Rarer than 1 in 5,000” means just that. Our model has a longer number for Tip Foster’s 287 on debut in 1903, but nobody could check it.',
            'The odds know a man’s record so far, lately and in all, his usual place in the order, the other side’s record, and what men in that place were making. They don’t know the pitch, the weather or the size of the ground.',
            'His place that day is the one thing we take from the match itself. Without it we couldn’t say what a man on debut was picked for.',
            'An innings is judged by its runs and a spell by its wickets, then by the runs it cost. How fast he scored, or who won, doesn’t count.',
            'For a day with bat and ball, both halves had to be 1 in 5 days or rarer for him.',
            f"There has to be a past to learn from, so Test innings start in {L['TEST_bat']['first']}, ODIs in {L['ODI_bat']['first']} and T20s in {L['T20I_bat']['first']}. T20 internationals are those between the leading nations, and the leagues are the IPL and ten others.")),
    }


def odds_page(body, repo):
    """Against All Odds: assets/odds.js draws data/odds/ (scripts/odds_page.py, by hand)."""
    for asset in ('assets/theme.css', 'assets/odds.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    say = odds_words(*(json.load(open(f'data/odds/{k}.json', encoding='utf-8')) for k in ('page', 'check')))
    body = re.sub(r'\{\{AO_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Against All Odds: the least likely days in cricket</title>
<meta name="description" content="How likely was that innings, for the man who played it? The least likely innings, spells and matches in men’s cricket, and any player’s own.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ODDS = {{page: '../data/odds/page.json?v={ver("data/odds/page.json")}', men: '../data/odds/men.json?v={ver("data/odds/men.json")}', shards: '../data/odds/men/'}};</script>
</head>
<body>
{nav_html('against-all-odds')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['against-all-odds'])}
</main>
</body>
</html>
"""


def away_words(p, c):
    """Away From Home's sentences that carry figures. The checks stop the build if the words would no longer be true."""
    K = p['kinds']
    name = dict(TEST_bat='Test batting', TEST_bowl='Test bowling', ODI_bat='ODI batting', ODI_bowl='ODI bowling')
    T, W, O, Q = (K[k] for k in name)
    pc = lambda v: f"{'+' if round(v) > 0 else '−' if round(v) < 0 else ''}{abs(v):.0f}%"
    could = lambda v: f"{pc(v[0])} to {pc(v[1])}"
    assert all(v['pass'] and 'own' not in v['kept'] and 'tours' not in v['kept'] and 'country' in v['kept'] for v in c.values())
    assert ['origin' in c[k]['kept'] for k in name] == [False, False, True, True]
    assert set(sorted(T['now'], key=T['now'].get)[:2]) == {'Australia', 'South Africa'} and max(T['now'], key=T['now'].get) == 'Zimbabwe' and T['now']['India'] < -8
    assert set(sorted(Q['now'], key=Q['now'].get)[-2:]) == {'India', 'South Africa'} and max(W['now'], key=W['now'].get) == 'Australia'
    assert T['countries']['South Africa']['all']['sure'] and T['countries']['Australia']['all']['sure'] and not any(f['sure'] for f in (T['again'] + W['again']))
    assert T['sent'][0][0] > 5 and T['sent'][1][0] < -5 and T['time']['sure'] and T['time']['slope'] < 0 and not O['time']['sure']
    assert O['again'][0]['sure'] and O['again'][0]['x'] < -2
    down = [x for x in ('New Zealand', 'India', 'Australia', 'South Africa') if T['timeby'][x]['sure'] and T['timeby'][x]['slope'] < 0]
    assert len(down) == 4
    tens = {t[0]: t[1:] for t in T['time']['tens']}
    j = next(x for x in W['journeys'] if x['who'] == 'Sri Lanka' and x['to'] == 'India')
    assert j['sure'] and not any(x['sure'] for x in T['journeys'])
    named = [f"{x['who']} in {'the West Indies' if x['to'] == 'West Indies' else x['to']} ({name[k]}, {pc(x['x'])})" for k in name for x in K[k]['journeys'] if x['sure'] and x is not j]
    lead = lambda v: f"{v['gain']:.1f} ({min(v['tours'][0], v['men'][0]):.1f} to {max(v['tours'][1], v['men'][1]):.1f})"
    return {
        'LEDE': f"A home average can flatter. We took every Test tour since 1950, and ODI tours since 1985, and asked what the next one should bring. Today, a batter going to Australia or South Africa should make about {abs((T['now']['Australia'] + T['now']['South Africa']) / 2):.0f}% fewer in Tests than on an ordinary tour.",
        'HARD': f"In Tests, Australia and South Africa are hardest for batters, then India. Bowlers have their worst time in Australia. In ODIs it’s India and South Africa: a wicket there costs a visitor about {Q['now']['India']:.0f}% and {Q['now']['South Africa']:.0f}% more than on an ordinary tour.",
        'AGAIN': f"In Tests, no. It looks that way, because second-timers average {T['raw'][1]:.1f} and first-timers {T['raw'][0]:.1f}. But only the good ones go back. Batters who’d be sent there again had beaten our forecast by {T['sent'][0][0]:.0f}% the first time, and the rest had missed it by {abs(T['sent'][1][0]):.0f}%. Set each man against his own record and nothing clear is left: {pc(T['again'][0]['x'])} on a first tour, {pc(T['again'][1]['x'])} on a second. In ODIs, batters fall about {abs(O['again'][0]['x']):.0f}% short on their first tour of a country, but knowing that didn’t help a forecast.",
        'OWN': "Has he done well there before? That’s worth almost nothing. A few innings in Australia are mostly luck, and giving them extra weight made none of our four forecasts surely better. They tell you how good he is, but not that the place suits him.",
        'TIME': f"Not for Test batters. In the 1950s visitors averaged {abs(tens[1950][0]):.0f}% less than the home side in the same matches, and in the 2010s {abs(tens[2010][0]):.0f}% less. The gap has grown by about {abs(T['time']['slope']):.0f} points every ten years (between {abs(T['time']['hi']):.1f} and {abs(T['time']['lo']):.1f}), and most clearly in New Zealand, India, Australia and South Africa. Some of that may simply be home sides getting better. In ODIs there’s no clear change.",
        'TENS': ''.join(f'<tr><th scope="row">{y}s</th><td class="is-n">{pc(v[0])}</td><td class="is-n">{could(v[1:])}</td></tr>' for y, v in tens.items() if v[0] is not None),
        'TOURS': f"{sum(v['tours'] for v in c.values()):,}",
        'TEST': "We wrote the rule down first and settled our choices on tours that began in even years. Then we marked the odd years, once. Each forecast knew only what had happened before that tour. It had to beat the man’s own average, pulled toward the average player’s, and beat that again with a home and away gap added. It did, in all four.",
        'ROWS': ''.join(f'<tr><th scope="row">{name[k]}</th><td class="is-n">{v["tours"]:,}</td><td class="is-n">{lead(v["beats"]["a"])}</td><td class="is-n">{lead(v["beats"]["b2"])}</td><td class="is-n">{100 * v["honest"]["inside"]:.0f} in 100</td></tr>' for k, v in c.items()),
        'FACTS': ''.join(f'<li>{x}</li>' for x in (
            '<b>What helped:</b> the country he goes to, in all four. Which side he plays for helped in ODIs, by very little in bowling, and failed in Tests.',
            '<b>What didn’t:</b> his own past record there, and whether it was his first tour or a later one. Both are left out.',
            '<b>The gain is small for one man.</b> A tour is a few innings, and luck swamps it. The forecast is a better guess, with a wide range.',
            'We also looked at the plain typical miss, which wasn’t in our rule. There we’re clearly better only in Test batting. His own average does better with the ball, because it guesses low and most tours fall below an average that a few big ones lift.',
            f"<b>Journeys.</b> Beyond the country itself, few pairs stand out, and none in Test batting. Sri Lanka’s bowlers in India do: wickets cost them {j['x']:.0f}% more than other visitors in Tests. The others: {'; '.join(named)}. More is worse for a bowler and better for a batter. About one in ten of such names will be luck.",
            'The gap by decade is about runs. In Myth Lab, home sides’ edge in results hasn’t clearly grown or shrunk. Both can be true, as that one allows for how strong the sides were.',
            'A tour here means playing the home side in its own country. Pakistan’s years in the Emirates count as home. Matches in a third country count in a man’s record, but not as tours.',
            'Batters usually in the top seven, with 10 innings behind them. Bowlers with 1,000 balls. Leading men’s nations only, Tests from 1950 and ODIs from 1985.',
            'We don’t know who he’ll face, the pitches, his fitness or his age.')),
    }


def away_page(body, repo):
    """Away From Home: assets/away.js draws data/away/ (scripts/away_page.py, by hand)."""
    for asset in ('assets/theme.css', 'assets/away.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    say = away_words(*(json.load(open(f'data/away/{k}.json', encoding='utf-8')) for k in ('page', 'check')))
    body = re.sub(r'\{\{AW_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Away From Home: how players do on tour</title>
<meta name="description" content="Pick a player and a country and see what to expect of him on his next tour, with a range. Which countries are hardest, and does a second tour go better?">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.AWAY = {{page: '../data/away/page.json?v={ver("data/away/page.json")}', men: '../data/away/men.json?v={ver("data/away/men.json")}'}};</script>
</head>
<body>
{nav_html('away')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['away'])}
</main>
</body>
</html>
"""


def collapse_page(body, repo):
    """The Collapse: assets/collapse.js draws data/collapse/ (scripts/collapse_page.py, by hand)."""
    for asset in ('assets/theme.css', 'assets/collapse.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, c = (json.load(open(f'data/collapse/{k}.json', encoding='utf-8')) for k in ('page', 'check'))
    assert [c[g]['verdict'] for g in ('TEST', 'ODI', 'T20')] == ['no such thing', 'no such thing', 'the opposite'] and max(c['sides'][k]['gain'][1] for k in c['sides']) < 0          # the words below say so
    t, late = d['tally'], d['later']
    few = lambda g, name: f"{t[g]['real']:,} times in {t[g]['innings']:,} {name}, where luck gives {t[g]['level'][0]:,.0f} (range {t[g]['level'][1]} to {t[g]['level'][2]})"
    assert t['ODI']['level'][1] <= t['ODI']['real'] <= t['ODI']['level'][2] and t['T20']['real'] < t['T20']['level'][1] and t['ODI']['rare'] > 2 * t['ODI']['files'] / 1000          # and these
    rare = lambda g: f"{t[g]['rare']} of {t[g]['files']:,}"
    say = {'REPO': repo, 'REAL': f"{d['real']:,}", 'LUCK': f"{round(d['luck'], -1):,.0f}", 'INNINGS': f"{d['innings']:,}", 'YEARS': '2022 to 2026',
           'LATER_INNINGS': f"{late['innings']:,}", 'LATER_REAL': late['real'], 'LATER_LUCK': f"{late['luck']:.0f}", 'LATER_LOW': late['range'][0], 'LATER_HIGH': late['range'][1],
           'BALLS': f"From 2022 to 2026, ODI sides lost five wickets in six overs {few('ODI', 'innings')}. T20 sides lost four in two overs {few('T20', 'innings')}: fewer than luck.",
           'RARE': f"In Tests, {rare('TEST')} innings were rarer than 1 in 1,000, about what luck gives. In ODIs it was {rare('ODI')}, more than the {t['ODI']['files'] / 1000:.0f} or so luck gives. That may be a few very hard days for batting that our model can’t see.",
           'FASTER': f"Wickets fell {t['TEST']['faster']:.0f}% faster in Tests and {t['ODI']['faster']:.0f}% faster in ODIs of 2022 to 2026 than the model expected from earlier years. The white-ball counts of collapses above allow for that. We added this step after seeing the results: without it, ODIs had {t['ODI']['real']} against {t['ODI']['as fitted'][0]:.0f}, more than luck gives."}
    body = re.sub(r'\{\{CO_(\w+)\}\}', lambda x: str(say[x[1]]), body)
    files = dict(page=f'../data/collapse/page.json?v={ver("data/collapse/page.json")}', innings=f'../data/collapse/innings.json?v={ver("data/collapse/innings.json")}', after={g: c[g]['near'][:3] for g in ('TEST', 'ODI', 'T20')})
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Collapse: does one wicket bring another?</title>
<meta name="description" content="Are batting collapses panic, or just what luck looks like? The chance of a wicket on every ball, famous collapses beside a hundred luck-only copies, and the unlikeliest Test collapses since 1877.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.COLLAPSE = {json.dumps(files)};</script>
</head>
<body>
{nav_html('collapse')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['collapse'])}
</main>
</body>
</html>
"""


def wtc_page(body, repo):
    """The Road to the Final: assets/wtc.js draws data/wtc/live.json, and assets/wtc-core.js plays the rest out in the browser."""
    for asset in ('assets/theme.css', 'assets/wtc-core.js', 'assets/wtc.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, c, z, t = (json.load(open(f, encoding='utf-8')) for f in ('data/wtc/live.json', 'data/wtc/check.json', 'data/wtc/cycles.json', 'data/ledger/check.json'))
    assert c['passed'] and all(v['ours'] < min(v['table'], v['equal']) for v in c['by'].values())                                # the words below say so
    s, p = d['C']['sides'], d['say']['final']
    pct = lambda v: 'under 1%' if v < .01 else 'over 99%' if v > .995 else f'{100 * v:.0f}%'
    order = [i for i in sorted(range(len(s)), key=lambda i: -p[i]) if p[i] >= .02]
    join = lambda v, w='and': v[0] if len(v) == 1 else f'{", ".join(v[:-1])} {w} {v[-1]}'
    done = not d['tests']
    state = f'{join([s[i] for i in order])} are through.' if done else f'{s[order[0]]} have a {pct(p[order[0]])} chance of getting there' + (f', {join([f"{s[i]} {pct(p[i])}" for i in order[1:]])}.' if order[1:] else '.')
    docked = collections.Counter()
    for x in z['cycles'][d['cycle']]['tests']:
        docked.update({a: n for a, n in x['docked']})
    loose = sorted({f'{x["home"]} v {x["away"]}' for x in z['cycles'][d['cycle']]['tests'] if x.get('month') and not x.get('off')})
    late = [f'{s[d["C"]["tests"][k]["h"]]} v {s[d["C"]["tests"][k]["a"]]}' for k in d['late']]
    more = sum(abs(a['points'] - z['cycles'][d['cycle']]['published'][a['side']]['points']) for a in d['table'])
    say = {'LAST': front.day(d['last']), 'FINAL': f'{d["final"]["venue"]}, in {d["final"]["when"]}', 'PLAYS': f'{d["plays"]:,}', 'SAY': state, 'TESTS': f'{t["matches"]["TEST"]["matches"]}', 'READ': front.day(z['read']),
           'TEST': f'We stopped each of the last three championships when a quarter, half, three quarters and nine tenths of its Tests had been played, and used only what was known then. The rule was written before we looked. '
                   f'Our chances of reaching the final were closer to what happened than two simple guesses, in all three.',
           'MARKS': ''.join(f'<tr><th scope="row">{n.replace("-", "–")}</th>' + ''.join(f'<td class="is-n">{v[k]:.3f}</td>' for k in ('ours', 'equal', 'table')) + '</tr>' for n, v in [*c['by'].items(), ('All three', c['all'])]),
           'LATE': ('Still missing: ' + join(late) + '.') if late else 'Our table was checked against the published one, and matched it.' if not more else 'Our table matched the published one when we last checked, and has moved on since.',
           'DOCKED': join([f'{k} {n}' for k, n in docked.most_common()]), 'LOOSE': (f'{join(loose)} had no dates or grounds yet, so we put {"it" if len(loose) == 1 else "them"} last.') if loose and not done else '',
           'SHARED': pct(sum(d['say']['shared']) / 2)}
    body = re.sub(r'\{\{WT_(\w+)\}\}', lambda x: say[x[1]], body)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Road to the Final: who will play for the 2027 Test Championship?</title>
<meta name="description" content="Every side’s chance of reaching the 2027 World Test Championship final, how much each Test left matters, and a what-if: set the results and see the table and the chances change.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.WTC_DATA = '../data/wtc/live.json?v={ver("data/wtc/live.json")}';</script>
</head>
<body>
{nav_html('wtc')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['wtc'])}
</main>
</body>
</html>
"""


def paper_page(body, repo):
    """The Monday Paper: assets/paper.js sets the newest issue, which is in the page, and fetches a back issue when it's asked for (scripts/paper.py)."""
    for asset in ('assets/theme.css', 'assets/paper.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    x = json.load(open('data/paper/index.json', encoding='utf-8'))['issues']
    new = json.load(open(f"data/paper/{x[0]['id']}.json", encoding='utf-8'))
    data = json.dumps(dict(issues=x, newest=new, folder='../data/paper/'), ensure_ascii=False).replace('</', '<\\/')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Monday Paper: the week in cricket, by the numbers</title>
<meta name="description" content="A front page made by rules every week: the match of the week, the biggest upset, our forecasts marked, records closing in and a newcomer to watch.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.PAPER = {data};</script>
</head>
<body>
{nav_html('paper')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['paper'])}
</main>
</body>
</html>
"""

def watch_page(body, repo):
    """The Second Screen: assets/watch.js keeps the score and draws; the sums are The Rain Rule's, The Long Game's and Echoes'. The words on what passed come from data/watch/check.json."""
    for asset in ('assets/theme.css', 'assets/rain-engine.js', 'assets/long-game-core.js', 'assets/echoes-core.js', 'assets/watch-core.js', 'assets/watch.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    read = lambda f: json.load(open(f, encoding='utf-8'))
    k, rain, w, eg = read('data/watch/check.json'), read('data/rain/rain.json')['result'], read('data/echoes/weights.json'), read('data/watch/replays.json')[0]
    P = k['parts']
    assert [n for n, v in P.items() if v['shown']] == ['1-12'] and k['quiet'] == 3 and eg['date'] == '2024-06-29'          # the words on the page say so
    early = [v['miss'][0] for n, v in P.items() if n not in ('first', '1-12')]
    cell = lambda v: f"{v['miss'][0]:.1f} ({v['miss'][1]:.1f} to {v['miss'][2]:.1f})".replace('-', '−')
    names = {'first': 'First innings, from the 5th over', '61-120': 'Chase, 61 to 120 balls left', '31-60': 'Chase, 31 to 60 left', '13-30': 'Chase, 13 to 30 left', '1-12': 'Chase, 1 to 12 left'}
    words = dict(MATCHES=f"{P['first']['matches']:,}", YEARS=f"{k['years'][0]} to {k['years'][1]}", LEADER=f"{rain['leader']['Ours']:.0f}", RATE=f"{rain['leader']['Run rate']:.0f}", LOW=f'{min(early):.0f}', HIGH=f'{max(early):.0f}',
                 CHECK=''.join(f"<tr><th scope=\"row\">{names[n]}</th><td>{cell(v)}</td><td>{'Yes, but not the last three balls' if v['shown'] else 'No'}</td></tr>" for n, v in P.items()))
    body = re.sub(r'\{\{WA_(\w+)\}\}', lambda x: words[x[1]], body)
    letters = re.findall(r'\[[^\]]*\]|.', eg['log'])
    chase, balls, cut = letters.index('N') + 1, 0, 0
    for cut in range(chase, len(letters)):                                      # 15 overs into the chase
        balls = int(letters[cut].split('.')[4]) if letters[cut][0] == '[' else balls + (letters[cut] != 'x')
        if balls == 90:
            break
    start = '~'.join(['1', 'T20', eg['c'], urllib.parse.quote(eg['names'][0]), urllib.parse.quote(eg['names'][1]), eg['start'], ''.join(letters[:cut + 1])])
    file = lambda f: f'../{f}?v={ver(f)}'
    data = json.dumps(dict(files=dict(T20=file('data/echoes/T20.json'), ODI=file('data/echoes/ODI.json'), rain=file('data/rain/rain.json'), table=file('data/long-game/table.json'), check=file('data/watch/check.json')),
                           wicket={f: w[f]['w'] for f in ('T20', 'ODI')}, example=start, id=eg['id']))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>The Second Screen: who is ahead in the match you’re watching?</title>
<meta name="description" content="Type in the score you see, tap each ball, and see who is ahead, what could swing the match next, and the old match it looks most like. Tests, ODIs and T20s.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.WATCH = {data};</script>
</head>
<body>
{nav_html('watch')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['watch'])}
</main>
</body>
</html>
"""


def echoes_page(body, repo):
    """Echoes: assets/echoes.js reads the typed score and fetches that format's matches (scripts/echoes_build.py); the test's figures are in the page."""
    for asset in ('assets/theme.css', 'assets/echoes-core.js', 'assets/echoes.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    t, w = (json.load(open(f'data/echoes/{k}.json', encoding='utf-8')) for k in ('result', 'weights'))
    d = {f: json.load(open(f'data/echoes/{f}.json', encoding='utf-8')) for f in ('T20', 'ODI')}
    n = {f: len(x['matches']) for f, x in d.items()}
    assert not any(t[f]['forecast'] for f in t) and t['T20']['alike'] and t['ODI']['alike'] and not t['TEST']['alike'] and round(t['TEST']['close'], 2) == .5          # the words on the page say so
    a, b = t['T20'], t['ODI']
    words = {'EC_LAST': front.day(max(x['last'] for x in d.values())), 'EC_ALL': f"{sum(n.values()):,}", 'EC_T20': f"{n['T20']:,}", 'EC_ODI': f"{n['ODI']:,}", 'EC_TESTS': f"{t['TEST']['matches']} Tests since 2021 against all those before them, back to 2001",
             'EC_MARKS': ''.join(f"<tr><th scope=\"row\">{name}</th><td>{t[f]['matches']:,}</td><td>{t[f]['near']:.3f}</td><td>{t[f]['plain']:.3f}</td></tr>" for f, name in (('T20', 'T20s'), ('ODI', 'ODIs'), ('TEST', 'Tests'))),
             'EC_ALIKE': f"In an ODI’s first innings, the runs a side still added were {b['next']:.0f} away from those its look-alikes added, on average. Pick 50 by the plain score alone and it’s {b['next_rival']:.0f}. In T20s the gain is small: {a['next']:.1f} runs against {a['next_rival']:.1f}."}
    for k, v in words.items():
        assert '{{%s}}' % k in body, k
        body = body.replace('{{%s}}' % k, v)
    data = json.dumps(dict(files={f: f'../data/echoes/{f}.json?v=' + ver(f'data/echoes/{f}.json') for f in n}, wicket={f: w[f]['w'] for f in n}))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Echoes: when has this happened before?</title>
<meta name="description" content="Type any T20 or ODI score and see the 50 real matches that looked most like it, and how each one ended.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ECHOES = {data};</script>
</head>
<body>
{nav_html('echoes')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['echoes'])}
</main>
</body>
</html>
"""


def beat_page(body, repo):
    """Beat the Model: assets/beat.js deals the past matches of data/beat/ (scripts/beat_data.py, a finished set) and the coming ones of The Ledger."""
    for asset in ('assets/theme.css', 'assets/beat-core.js', 'assets/beat.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    c, w = (json.load(open(f, encoding='utf-8')) for f in ('data/beat/check.json', 'data/wtc/live.json'))
    assert [k for k, v in c.items() if not v['offered']] == ['leagues']                       # the words on the page say so
    say = {'REPO': repo, 'LEAGUES': c['leagues']['matches'], **{k.upper().replace('-', '_'): f"{v['score']:.0f}" for k, v in c.items() if v['offered']}}
    body = re.sub(r'\{\{BM_(\w+)\}\}', lambda x: str(say[x[1]]), body)
    kinds, side = [k for k, v in c.items() if v['offered']], w['C']['sides']
    files = dict(files={f: f'../data/beat/{f}.json?v={ver(f"data/beat/{f}.json")}' for k in kinds for f in (k, f'{k}-answers')}, counts={k: c[k]['matches'] for k in kinds},
                 ledger=f'../data/ledger/ledger.json?v={ver("data/ledger/ledger.json")}', frozen='../data/ledger/frozen/', marked='../data/ledger/marked/', full=BEAT_FULL,
                 fixtures=[[m['date'], side[t['h']], side[t['a']], m['venue']] for m, t in zip(w['more'], w['C']['tests']) if not m['played'] and not m['month']])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Beat the Model: do you know cricket better than our odds?</title>
<meta name="description" content="Say how likely each result is in real cricket matches, past and coming, then see what happened, how sure you should have been, and whether you beat our forecasts.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.BEAT = {json.dumps(files, ensure_ascii=False)};</script>
</head>
<body>
{nav_html('beat')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['beat'])}
</main>
</body>
</html>
"""

BEAT_FULL = ['Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe']

def ledger_page(body, repo):
    """The Ledger: assets/ledger.js fetches the marks, and the frozen files of the quarter in play (scripts/ledger.py)."""
    for asset in ('assets/theme.css', 'assets/ledger.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, c = (json.load(open(f'data/ledger/{k}.json', encoding='utf-8')) for k in ('ledger', 'check'))
    m, men = c['matches'], c['men']
    assert not m['ODI']['passed'] and all(m[g]['passed'] for g in ('TEST', 'T20I', 'LEAGUES')) and men['runs']['passed'] and men['wkts']['passed']          # the words below say so
    n, k = len(d['entries']), d['settled']
    right = lambda g: f"{100 * m[g]['right']:.0f}"
    held = [f"{100 * men[w]['all']['held']:.0f}" for w in ('runs', 'wkts')]
    miss = lambda w, i: f"{men[w]['all']['miss'][i]:.{0 if w == 'runs' else 1}f}"
    say = {'REPO': repo,
           'STATE': f'{n} are in so far, and nothing has settled yet.' if not k else f'{k:,} forecasts have been marked so far.' + (' That is still few: luck can move everything below.' if k < 300 else ''),
           'ODI': f"We tried the same method on {m['ODI']['matches']} ODIs of {m['ODI']['first']} to {m['ODI']['last']}. It came out a little closer than plain past results, but not by enough to rule out luck.",
           'TRIAL': f"The ratings behind them failed an earlier test as a way to rank sides. As forecasts, on {m['TEST']['matches']} Tests and {m['T20I']['matches']:,} T20 internationals, they were clearly closer than the simple guess. Future matches will settle it.",
           'MEN': f"Played back from {men['runs']['first'][:4]} to {men['runs']['last'][:4]}, the ranges held {held[0]} times in 100 for runs and {held[1]} for wickets. The middle figure was out by {miss('runs', 'forecast')} runs a man, and a quarter of his last year by {miss('runs', 'year')}. For wickets it was {miss('wkts', 'forecast')} and {miss('wkts', 'year')}."}
    body = re.sub(r'\{\{LG_(\w+)\}\}', lambda x: say[x[1]], body)
    full, seen = {}, collections.Counter(r[1] for r in json.load(open('data/players/links.json', encoding='utf-8')) if r[1])
    known = {r[1]: r[0] for r in json.load(open('data/players/links.json', encoding='utf-8')) if r[0] and r[1] and seen[r[1]] == 1}
    for e in d['entries']:
        if e['kind'] == 'men':
            for rows in json.load(open(f"data/ledger/frozen/{e['id']}.json", encoding='utf-8'))['men'].values():
                full.update({r[0]: known[r[1]] for r in rows if r[1] in known})
    files = dict(repo=repo, ledger=f'../data/ledger/ledger.json?v={ver("data/ledger/ledger.json")}', frozen='../data/ledger/frozen/', prints={k['id']: k['sha256'] for k in json.load(open('data/ledger/locks.json', encoding='utf-8'))}, practice=ledger.practice(),
                 practiced=sum(m[g]['matches'] for g in ledger.GROUPS), names=full)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Ledger: when we make a forecast, is it right?</title>
<meta name="description" content="Every dated cricket forecast on this site, frozen before the matches and marked as they are played: the score so far, the biggest misses, and how each did against a simple guess.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.LEDGER = {json.dumps(files, ensure_ascii=False)};</script>
</head>
<body>
{nav_html('ledger')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['ledger'])}
</main>
</body>
</html>
"""

def greatest_matches_page(body, repo):
    """The Greatest Matches: assets/greatest-matches.js fetches the list, and a year of a format when one of its matches is opened (scripts/great_build.py)."""
    for asset in ('assets/theme.css', 'assets/greatest-matches.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    d, t, n = (json.load(open(f'data/greatest-matches/{k}.json', encoding='utf-8')) for k in ('index', 'test', 'nerve'))
    count = collections.Counter(r[0] for r in d['rows'])
    second, first = t['second'], t['first']
    assert all(second[g]['passed'] for g in ('ODI', 'T20')) and first['TEST']['passed'] and not any(first[g]['passed'] or n[k]['passed'] for g in ('ODI', 'T20') for k in n)          # the words below say so
    pc = lambda v: f'{100 * v:.0f}%'
    bands = ((.2, .3), (.4, .5), (.6, .7), (.8, .9))
    bins = lambda g, z, lo, hi: next(b for b in second[g]['page']['zones'][z]['bins'] if lo <= b[0] < hi)
    rows = [('T20', 'all', 'T20s, every ball'), ('T20', 'late', 'T20s, last 5 overs'), ('T20', 'tight', 'T20s, last 2 overs, still tight'),
            ('ODI', 'all', 'ODIs, every ball'), ('ODI', 'late', 'ODIs, last 10 overs'), ('ODI', 'tight', 'ODIs, last 5 overs, still tight')]
    cell = lambda g, z, lo, hi: '<td>–</td>' if z == 'tight' and hi > .8 else '<td>{} <small>({} to {})</small></td>'.format(*map(pc, bins(g, z, lo, hi)[1:4]))
    tight, odi, test = first['T20']['zones']['tight'], second['ODI']['page']['zones']['tight'], first['TEST']['zones']['100']
    size = [x['missed'] * x['stake'] * x['each'] for x in n.values()]
    say = {'COUNT': f"{len(d['rows']):,}", 'REPO': repo,
           'NERVE': 'Nobody can be shown to.',
           'NERVE_LONG': f"In matches up to 21 December 2026, we took the tenth of balls with the most riding on them, and compared each man with himself on other balls in the same part of an innings. Then we asked if his edge in his odd matches came back in his even ones. In six trials, batting and bowling in each format, <b>it never did</b>. That doesn’t prove nerve is a myth, but typical gaps of {min(size):.0f} to {max(size):.0f} points of win chance a match should have shown up. Myth Lab had already looked at <a href=\"../myths/\">knock-outs, chases and finishers</a>.",
           'HEAD': ''.join(f'<th scope="col">We said about {round(100 * (lo + hi) / 2)}%</th>' for lo, hi in bands),
           'ROWS': ''.join(f'<tr><th scope="row">{name} <small>· {second[g]["page"]["zones"][z]["matches"]:,} matches</small></th>{"".join(cell(g, z, *b) for b in bands)}</tr>' for g, z, name in rows),
           'FAILED': f"Reading each year from earlier years only, it beat simply looking up what past sides did in T20s, but in tight finishes from {first['T20']['years'][0]} on the chasers won {tight['miss'][0]:.0f} points more often than it said. Finishing keeps getting better, and it was always behind. In ODIs it was too sure of itself.",
           'FRESH': f"{sum(second[g]['fresh']['zones']['all']['matches'] for g in ('ODI', 'T20')):,}",
           'ODI': f"With the match still open in the last five overs, chasers won {odi['miss'][0]:.0f} points more often than we said. {odi['matches']} matches can’t rule out luck ({odi['miss'][1]:.0f} to {odi['miss'][2]:.0f}), but lean their way.".replace('(-', '(−'),
           'TEST': f"On {test['matches']} chases from {first['TEST']['years'][0]} on that got within 100, that was closer to what happened, and it passed at the first look.",
           'LEFT': f"{sum(d['rain'].values()) - count['ODI'] - count['T20']:,}"}
    body = re.sub(r'\{\{GM_(\w+)\}\}', lambda m: say[m[1]], body)
    v = lines_version()
    files = dict(sets='../data/greatest-matches/', v=v, **{k: f'../{p}?v={ver(p)}' for k, p in dict(index='data/greatest-matches/index.json', nerve='data/greatest-matches/nerve.json').items()})
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Greatest Matches: which swung the most, and which ball decided it?</title>
<meta name="description" content="Both sides’ chances after every ball of {len(d['rows']):,} Tests, ODIs and T20s: the biggest swings, the greatest escapes, the balls that decided them, and who stands up when it matters.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.GREAT = {json.dumps(files)};</script>
</head>
<body>
{nav_html('greatest-matches')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['greatest-matches'])}
</main>
</body>
</html>
"""

def grounds_page(body, repo):
    """The Ground Report: assets/grounds.js fetches every ground's character, the players' figures made fair, and the record of the checks."""
    for asset in ('assets/theme.css', 'assets/grounds-core.js', 'assets/grounds.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../data/grounds/{k}.json?v={ver(f"data/grounds/{k}.json")}' for k in ('grounds', 'men', 'check')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Ground Report: how every cricket ground really plays</title>
<meta name="description" content="How every cricket ground plays once the players are taken out, how it has changed, and which famous ideas about grounds are only luck: Tests, ODIs and T20s, with ranges.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.GROUNDS_DATA = {json.dumps(files)};</script>
</head>
<body>
{nav_html('grounds')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['grounds'])}
</main>
</body>
</html>
"""

def world_cup_page(body, repo):
    """World Cup 2027: assets/worldcup.js draws the frozen chances and plays tournaments in the browser."""
    for asset in ('assets/theme.css', 'assets/worldcup-core.js', 'assets/worldcup.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../data/world-cup/{k}.json?v={ver(f"data/world-cup/{k}.json")}' for k in ('cup', 'past', 'check')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>World Cup 2027: who will win, and how sure can anybody be?</title>
<meta name="description" content="Every side’s chance of winning the 2027 men’s ODI World Cup, with ranges. Play the tournament yourself, swap players in and out, and see how past World Cups looked the day before they began.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.WORLD_CUP_DATA = {json.dumps(files)};</script>
</head>
<body>
{nav_html('world-cup')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['world-cup'])}
</main>
</body>
</html>
"""


def player_page(body, repo):
    """The Player File: assets/player.js, with the words in player-core.js, from one small file in data/player/ for the man asked for."""
    for asset in ('assets/theme.css', 'assets/find-man.js', 'assets/player-core.js', 'assets/story-core.js', 'assets/player.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    of = hashlib.sha1(''.join(ver(p.replace(os.sep, '/')) for p in sorted(glob.glob('data/player/*.json') + glob.glob('data/stories/??.json'))).encode()).hexdigest()[:8]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Player File: look anyone up</title>
<meta name="description" content="Everything this site knows about any cricketer in one place: how good he was, the matches he won, who he plays like and what comes next. Or set two men side by side.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.PLAYER_DATA = {{v: '{of}'}};</script>
</head>
<body>
{nav_html('player')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['player'])}
</main>
</body>
</html>
"""


def rivalry_page(body, repo):
    """The Rivalry Engine: assets/rivalry.js fetches one format's two files from data/rivalry/ (scripts/rivalry_page.py). The bunnies are written in here."""
    f, c = (json.load(open(f'data/rivalry/{k}.json', encoding='utf-8')) for k in ('found', 'check'))
    names, e = {'TEST': 'Tests', 'ODI': 'ODIs', 'T20': 'T20s'}, lambda s: s.replace('&', '&amp;')
    ok = {k: v['passed'] for k, v in c.items()}
    # the page's words say this and nothing else, so they stop the build if a new test says otherwise
    assert not any(v['pair'] for v in ok.values()) and [k for k, v in ok.items() if not v['both']] == ['ODI wickets'] and [k for k, v in ok.items() if v['kind']] == ['TEST wickets', 'TEST runs', 'ODI runs', 'T20 runs']
    w = {k: f[k]['next']['wickets'] for k in names}
    assert all(v['low'] <= 1 <= v['high'] for v in w.values())
    bar = lambda x, words, after='': f'<span{after}><i style="width:{100 * x / 3:.0f}%"></i><em>{words}</em></span>'
    rows = ''.join(f'<li><b>{names[k]}</b>{bar(v["before"], f"Before: {v['before']:.1f} times")}{bar(v["after"], f"After: {v['after']:.1f} times", ' class="is-after"')}</li>' for k, v in w.items())
    t = w['TEST']
    after = (f"In Tests, these {t['pairs']} pairs had seen {t['before']:.1f} times as many dismissals as expected. In the years that followed there were {t['got']}, and their records alone led us to expect "
             f"{t['due']:.0f}. Allowing for luck, the true figure in Tests is between {t['low']:.2f} and {t['high']:.2f} times what you’d expect.")
    men = [dict(f['before_balls'][0], out=f['before_balls'][0]['books'], fmt='TEST', years=[1994, 2001]), *f['famous']]
    for m in men:
        m['due'] = int(m['due'] + .5)
    table = '\n'.join(f'      <tr><th scope="row">{e(m["bat"])} and {e(m["bowl"])}<small>{names[m["fmt"]]}, {m["years"][0]}–{m["years"][1]}</small></th><td>{m["out"]}</td><td>{m["due"]}</td>'
                      f'<td>{"+" if m["out"] > m["due"] else "−" if m["out"] < m["due"] else ""}{abs(m["out"] - m["due"])}</td></tr>' for m in men)
    n = sum(v['balls'] for k, v in c.items() if k.endswith('runs'))
    test = (f"That was {n / 1e6:.1f} million balls. Using both men beat using either man alone for runs in every format, and for dismissals in Tests and T20s. In ODIs the bowler’s record didn’t clearly help with "
            "dismissals, so there we go by the batter.")
    for k, v in (('__NEXT__', f'<ul class="rv-next">{rows}</ul>\n    <p class="rv-small">Dismissals against what their records say: 1 is just as expected.</p>'), ('__AFTER__', after), ('__FAMOUS__', table), ('__TEST__', test)):
        body = body.replace(k, v)
    for asset in ('assets/theme.css', 'assets/find-man.js', 'assets/rivalry-core.js', 'assets/rivalry.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    of = hashlib.sha1(''.join(ver(p.replace(os.sep, '/')) for p in sorted(glob.glob('data/rivalry/*.json'))).encode()).hexdigest()[:8]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Rivalry Engine: any batter against any bowler</title>
<meta name="description" content="Pick any batter and any bowler from any era and see how it would probably go, with a range. And are bunnies real? We tested it.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.RIVALRY_DATA = {{v: '{of}'}};</script>
</head>
<body>
{nav_html('rivalry')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['rivalry'])}
</main>
</body>
</html>
"""


def ask_page(body, repo):
    """Ask Cricket: assets/ask.js reads the question and fetches only the files in data/ask/ it needs."""
    for asset in ('assets/theme.css', 'assets/find-man.js', 'assets/ask-core.js', 'assets/ask-read.js', 'assets/ask-say.js', 'assets/ask.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    of = hashlib.sha1(''.join(ver(p.replace(os.sep, '/')) for p in sorted(glob.glob('data/ask/*.json'))).encode()).hexdigest()[:8]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ask Cricket: type a question, get a count</title>
<meta name="description" content="Ask a cricket question in plain English. It's counted in your browser from every ball on record, with the sample, the range and how the question was read.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ASK_DATA = {{v: '{of}'}};</script>
</head>
<body>
{nav_html('ask')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['ask'])}
</main>
</body>
</html>
"""


def scout_page(body, repo):
    """The Scout: assets/scout.js runs it from one file, data/scout/scout.json."""
    for asset in ('assets/theme.css', 'assets/scout.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Scout: which newcomers will last?</title>
<meta name="description" content="The chance that each new Test and ODI player has a long career, with a range, and the same forecast in past years beside what happened.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.SCOUT_DATA = '../data/scout/scout.json?v={ver("data/scout/scout.json")}';</script>
</head>
<body>
{nav_html('scout')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['scout'])}
</main>
</body>
</html>
"""

def twins_page(body, repo):
    """Cricket Twins: assets/twins.js fetches one of four files of fingerprints at a time, and the record of the tests."""
    for asset in ('assets/theme.css', 'assets/twins.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../data/twins/{k}.json?v={ver(f"data/twins/{k}.json")}' for k in ('test-bat', 'test-bowl', 'odi-bat', 'odi-bowl', 'page')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cricket Twins: who does he play like?</title>
<meta name="description" content="Every Test and ODI cricketer's way of playing measured against his own time, and his nearest twins in any era.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.TWINS_DATA = {json.dumps(files)};</script>
</head>
<body>
{nav_html('twins')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['twins'])}
</main>
</body>
</html>
"""

def sides_page(body, repo):
    """Greatest Sides: assets/sides.js fetches the strength of every ODI and league side, and the record of the checks."""
    for asset in ('assets/theme.css', 'assets/sides-core.js', 'assets/sides.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = {k: f'../data/sides/{k}.json?v={ver(f"data/sides/{k}.json")}' for k in ('odi', 'leagues', 'check')}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Greatest Sides: the strongest cricket teams of their time</title>
<meta name="description" content="Every ODI side since 1971 and every T20 league side, rated match by match: the greatest peaks, longest reigns, biggest upsets and any two sides of the same time against each other.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.SIDES_DATA = {json.dumps(files)};</script>
</head>
<body>
{nav_html('sides')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['sides'])}
</main>
</body>
</html>
"""

def globe_page(body, repo):
    """Test Grounds: assets/globe.js fetches the grounds and the land, then three.js if the browser has WebGL."""
    for asset in ('assets/theme.css', 'assets/globe-core.js', 'assets/globe.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = dict(grounds='data/globe/globe.json', land='data/globe/land.json', three='assets/vendor/three.min.js', scene='assets/globe-scene.js')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Test Grounds: every men's Test on a globe</title>
<meta name="description" content="Every ground that has hosted a men's Test since 1877 on a 3D globe: where runs are hard to get, who wins at home and how the game spread.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.GLOBE_DATA = {json.dumps({k: f'../{f}?v={ver(f)}' for k, f in files.items()})};</script>
</head>
<body>
{nav_html('globe')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['globe'])}
</main>
</body>
</html>
"""

def museum_rooms(museum):
    """Everything on show in The Long Room, as a list to read. assets/museum.js copies its labels from here, so the words are in one place."""
    from html import escape
    count = lambda n, one: f'{n:,} {one}{"" if n == 1 else "s"}'

    def things(prefix, items):
        out = []
        for e in items:
            facts = ''.join(f'<div><dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd></div>' for k, v in e['facts'])
            out.append(f"""<article class="mu-thing" id="x-{prefix}-{e['id']}"><h4>{escape(e['title'])}</h4><p class="mu-label">{escape(e['label'])}</p><dl class="mu-facts">{facts}</dl><p class="mu-link"><a href="{escape(e['link'][0])}">{escape(e['link'][1])}</a></p><button type="button" class="mu-see" data-see="{prefix}-{e['id']}">See it in 3D</button></article>""")
        return '<div class="mu-list">\n' + '\n'.join(out) + '\n</div>'
    out, rooms = [], museum['rooms']
    for n, r in enumerate(rooms):
        for g in museum['gaps']:
            if g['before'] == n:
                out.append(f"""<p class="mu-gap" id="room-{g['id']}"><b>{g['title']}</b> {escape(g['label'])}</p>""")
        out.append(f"""<details class="mu-room" id="room-{r['id']}"><summary><h3>{r['years']}</h3> <span>Room {n + 1} of {len(rooms)}. {count(r['tests'], 'Test')}, {count(r['sides'], 'side')}, {count(r['debuts'], 'new player')}.</span></summary>
{things(r['id'], r['exhibits'])}
</details>""")
    records = museum['hall']['records']
    out.append(f"""<details class="mu-room" id="room-hall"><summary><h3>The unbroken</h3> <span id="mu-hall">{count(len(records), 'record')} that {'has' if len(records) == 1 else 'have'} stood for {museum['meta']['stood']} years or more. The glass roof is second place.</span></summary>
{things('hall', records)}
</details>""")
    return '\n'.join(out)

def myths_page(body, repo):
    """Myth Lab: assets/myths.js fetches the verdicts (scripts/myths.py); the counts and lists in the text come from the same file."""
    for asset in ('assets/theme.css', 'assets/myths-core.js', 'assets/myths.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    r = json.load(open('data/myths/results.json', encoding='utf-8'))
    say, n, balls = html.escape, r['counts'], sum(f['balls'] + f['look_balls'] for f in r['formats'].values())
    row = lambda k, f: (f"<li><b>{k}.</b> {f['matches'] + f['look_matches']:,} matches, {f['balls'] + f['look_balls']:,} balls of them on file ball by ball. "
                        f"A wicket costs {f['cost']:.0f} runs, and ten runs are worth {10 * f['swing']:.1f} points of win chance.</li>")
    words = dict(claims=len(r['claims']), trials=sum(n.values()), balls=f'{balls / 1e6:.1f}', true=n['true'] + n['true but tiny'], false=n['false'], back=n['backwards'], open=n["can't tell"],
                 cannot=''.join(f"<div><dt>{say(x['say'])}</dt><dd>{say(x['why'])}</dd></div>" for x in r['untestable']), changes=''.join(f'<li>{say(x)}</li>' for x in r['changes']),
                 formats=''.join(row(k, r['formats'][f]) for f, k in (('TEST', 'Tests'), ('ODI', 'ODIs'), ('T20', 'T20s'))), repo=repo)
    for k, v in words.items():
        body = body.replace('{{ML_%s}}' % k.upper(), str(v))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Myth Lab: cricket's sayings, put on trial</title>
<meta name="description" content="{words['claims']} things cricket people say, tested on millions of balls of Tests, ODIs and T20s. Guess first, then see which are true, false or backwards.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.MYTHS_DATA = {json.dumps('../data/myths/results.json?v=' + ver('data/myths/results.json'))};</script>
</head>
<body>
{nav_html('myths')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['myths'])}
</main>
</body>
</html>
"""


def museum_page(body, repo):
    """The Long Room: assets/museum.js fetches the rooms, then three.js, the shapes and the drawing if the browser has WebGL."""
    from datetime import date
    for asset in ('assets/theme.css', 'assets/museum-core.js', 'assets/museum.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    files = dict(museum='data/museum/museum.json', walls='data/museum/walls.json', three='assets/vendor/three.min.js', build='assets/museum-build.js', scene='assets/museum-scene.js')
    museum = json.load(open('data/museum/museum.json', encoding='utf-8'))
    m, day = museum['meta'], lambda d: f"{date.fromisoformat(d).day} {date.fromisoformat(d):%B %Y}"
    words = dict(wall=m['wall'], gap=m['gap'], series=m['series_gap'], measures=m['measures'], stood=m['stood'], tests=f"{m['tests']:,}", first=day(m['first']), last=day(m['last']),
                 missing=f" {m['missing']} recent Tests are in neither, so they are not here." if m['missing'] > 1 else ' One recent Test is in neither, so it is not here.' if m['missing'] else '')
    for k, v in words.items():
        body = body.replace('{{MU_%s}}' % k.upper(), str(v))
    body = body.replace('{{MUSEUM}}', museum_rooms(museum))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Long Room: walk through Test cricket since 1877</title>
<meta name="description" content="A 3D museum of men's Test cricket with a room for each era: giant bats, towers of runs, a star for every player, and the records nobody has broken.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.MUSEUM_DATA = {json.dumps({k: f'../{f}?v={ver(f)}' for k, f in files.items()})};</script>
</head>
<body>
{nav_html('museum')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['museum'])}
</main>
</body>
</html>
"""

def one_cricket_page(body, repo):
    """One Cricket: assets/one-cricket.js fetches the bowlers. The page quotes the tests saved by scripts/one_cricket_backtest.py."""
    for asset in ('assets/theme.css', 'assets/one-cricket-core.js', 'assets/one-cricket.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    data, tests = 'data/one-cricket/bowlers.json', {k: json.load(open(f'data/one-cricket/tests/{k}-final.json', encoding='utf-8')) for k in ('bowl-comp', 'bowl-phase', 'bat-comp')}
    meta = json.load(open(data, encoding='utf-8'))['meta']
    rows = [('How a bowler is scored off, new competition', 'bowl-comp', 'scoring', 'Passed'), ('The same, new part of the innings', 'bowl-phase', 'scoring', 'Passed'),
            ('A bowler’s total runs, new competition', 'bowl-comp', 'runs', 'Ahead of the newcomer; not proven against one rating'), ('A bowler’s wickets, new competition', 'bowl-comp', 'out', 'Failed'),
            ('A batter’s runs and dismissals, new competition', 'bat-comp', 'all four', 'Failed')]
    cells = lambda t, what: ''.join(f'<td>{tests[t]["loss"][what][k]:.2f}</td>' for k in ('newcomer', 'regression', 'model'))
    words = dict(scores='\n'.join(f'<tr><td>{name}<br><small>{tests[t]["debuts"]:,} first appearances</small></td>{cells(t, what)}<td>{said}</td></tr>' for name, t, what, said in rows),
                 bowlers=f'{meta["bowlers"]:,}', played=meta['played'], balls=f'{meta["balls"] / 1e6:.1f}', miss=tests['bowl-comp']['miss']['model'], miss1=tests['bowl-comp']['miss']['regression'], miss0=tests['bowl-comp']['miss']['newcomer'])
    for k, v in words.items():
        body = body.replace('{{OC_%s}}' % k.upper(), str(v))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>One Cricket: how any bowler would go in any format</title>
<meta name="description" content="How expensive would he be in a format he has never bowled in? One model of every ball in Tests, ODIs, T20Is and 11 T20 leagues.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.ONE_CRICKET_DATA = "../{data}?v={ver(data)}";</script>
</head>
<body>
{nav_html('one-cricket')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['one-cricket'])}
</main>
</body>
</html>
"""

def careers_page(body, repo):
    """Career Forecasts: assets/careers.js fetches one format at a time. The page quotes the tests saved by scripts/careers_test.py and careers_records.py."""
    for asset in ('assets/theme.css', 'assets/careers-core.js', 'assets/careers.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    read = lambda f: json.load(open(f'data/careers/{f}.json', encoding='utf-8'))
    files, tests = {k: f'data/careers/{k}.json' for k in ('test', 'odi', 't20i', 'records', 'past')}, {f: read(f'tests/{f}_final') for f in ('test', 'odi', 't20i')}
    records, past, meta = read('records')['records'], read('tests/records'), read('test')['meta']
    world = {r[0]: r for r in records if r[1] == 'World'}
    root, kohli = (next(m for m in world[f][6] if m[0] == n) for f, n in (('test', 'Joe Root'), ('odi', 'Virat Kohli')))
    home = [r for f in ('test', 'odi') for r in past[f]['records']['rows'] if r[1] != 'all']
    names, rows = {'test': 'Tests', 'odi': 'ODIs', 't20i': 'T20Is'}, []
    for what, word in (('runs', 'Runs'), ('w', 'Wickets')):
        for f, name in names.items():
            q = tests[f]['questions'][what]
            miss = lambda n: f'{q["miss"][n]:.0f}' if what == 'runs' else f'{q["miss"][n]:.1f}'
            rows.append(f'<tr><td>{word}, {name}</td><td>{miss("usual")}</td><td>{miss("share") if "share" in q["miss"] else "–"}</td><td>{miss("model")}</td><td>{100 * q["inside"]:.0f}%</td><td>{"Passed" if q["passed"] else "Failed"}</td></tr>')
    total = lambda f, what, k: sum(r[k] for r in tests[f]['by_cut'] if r['what'] == what)
    lean = lambda f: round(100 * (total(f, 'runs', 'forecast') / total(f, 'runs', 'real') - 1))
    words = dict(scores='\n'.join(rows), men=meta['men'], noage=meta['noage'], mark=f'{world["test"][3]:,}', odimark=f'{world["odi"][3]:,}', root=round(100 * root[1]), rootnow=f'{root[2]:,}', need=f'{world["test"][3] - root[2] + 1:,}',
                 kohli=round(100 * kohli[1]), world=round(100 * next(r[4] for r in past['test']['records']['rows'] if r[:2] == [2010, 'all'])), said=round(sum(r[4] for r in home)), fell=sum(r[5] for r in home), all=len(home),
                 hightest=lean('test'), highodi=lean('odi'), lowt20=-lean('t20i'), hun=f'{total("test", "h", "forecast"):,}', hunreal=f'{total("test", "h", "real"):,}')
    for k, v in words.items():
        body = body.replace('{{CF_%s}}' % k.upper(), str(v))
    addresses = json.dumps({k: f'../{f}?v={ver(f)}' for k, f in files.items()})
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Career Forecasts: how many runs has he got left?</title>
<meta name="description" content="Every active Test, ODI and T20I player's career played forward 4,000 times: likely final runs, the range, and which run records may fall.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.CAREERS_DATA = {addresses};</script>
</head>
<body>
{nav_html('careers')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['careers'])}
</main>
</body>
</html>
"""

def stat_machine_page(body, repo):
    """The Stat Machine: assets/stat-machine.js fetches the numbers (scripts/stat_machine_page.py); the counts in the text come from the same file."""
    for asset in ('assets/theme.css', 'assets/stat-machine-core.js', 'assets/stat-machine.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    at = 'data/stat-machine/'
    p = json.load(open(at + 'page.json', encoding='utf-8'))
    t, met = p['total'], p['pairs']['balls']
    out = sum(x[r]['n'] for x in p['law'] if x['name'].startswith(('Getting out', 'How he')) for r in ('bat', 'bowl'))
    words = dict(tried=f"{t['tried']:,}", balls=f"{t['balls'] / 1e6:.1f}", repeat=f"{t['repeat']:,}", beyond=f"{t['repeat'] - t['same']:,}", kept=t['confirmed'], compare=f"{t['pairs']:,}",
                 wkt=f'{out:,}', coins=f"{t['coins']['n']:,}", matches=f"{t['matches']:,}", rungs=t['rungs'], held=t['held'], repo=repo,
                 pair_balls=f"{met['TEST']} balls in Tests, {met['ODI']} in ODIs and {met['T20']} in T20s")
    for k, v in words.items():
        body = body.replace('{{SM_%s}}' % k.upper(), str(v))
    far = lambda f: f'../{at}{f}.json?v=' + ver(f'{at}{f}.json')
    data = dict(page=far('page'), map=far('map'), men={g: far(f'men-{g}') for g in p['groups']})
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Stat Machine: which cricket stats are real?</title>
<meta name="description" content="A program made up {words['tried']} cricket statistics and tried every one on {words['balls']} million balls. See which are about the player, which are luck, and where anyone stands on the {words['kept']} that survived.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.STAT_MACHINE_DATA = {json.dumps(data)};</script>
</head>
<body>
{nav_html('stat-machine')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['stat-machine'])}
</main>
</body>
</html>
"""

def skyline_page(body, repo):
    """Skyline: Change One Ball's data and engine, drawn with three.js, which assets/skyline.js imports itself."""
    for asset in ('assets/theme.css', 'assets/draft-engine.js', 'assets/replay-engine.js', 'assets/skyline-plan.js', 'assets/skyline.js'):
        body = body.replace(f'../{asset}"', f'../{asset}?v={ver(asset)}"')
    url = lambda name: f'../data/replay/{name}.json?v=' + ver(f'data/replay/{name}.json')
    script = lambda path: f'../{path}?v={ver(path)}'
    years = sorted(f[:-5] for f in os.listdir('data/replay') if f[:4].isdigit())
    data = dict(matches=url('matches'), seasons={y: url(y) for y in years}, three=script('assets/vendor/three.min.js'), scene=script('assets/skyline-scene.js'))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Skyline: any IPL match as a city at night</title>
<meta name="description" content="Pick any full IPL match since 2008 and watch it rise as a 3D city at night, one building for every ball.">
<link rel="stylesheet" href="../assets/site.css?v={ver("assets/site.css")}">
<script>window.SKYLINE_DATA = {json.dumps(data)};</script>
</head>
<body>
{nav_html('skyline')}
<main class="site-wrap">
{body}
{FOOT.format(repo=repo, page=PAGE_FACTS['skyline'])}
</main>
</body>
</html>
"""

if __name__ == '__main__':
    import sys
    repo = sys.argv[1]
    player_links.write(); player_file.write(); front.search_index()          # who is who, and what every page says of him: they follow every refresh
    packed.write_parts()                               # and the pages that need only part of a file
    known = facts()
    t = open('src/tests_page_v2.html', encoding='utf-8').read()
    w = open('src/white_ball_page_v2.html', encoding='utf-8').read()
    T = {'alltime': 'alltime_batting', 'era': 'era_par', 'xphases': 'x_phases', 'alltimebowl': 'alltime_bowling', 'ml': 'tests_matchlevel',
         'ridge': 'tests_ridge'}
    W = {'exp': 'wb_exp_table', 'levels': 'wb_levels', 'ml_IPL': 'wb_ml_IPL'}
    T_SRC = {k: f'../data/tests/{v}.json?v={ver(f"data/tests/{v}.json")}' for k, v in T.items()}
    # Ground names and 3rd/4th-innings splits (scripts/tests_meta.py) wait until a section that uses them is near.
    T_SRC['meta'] = {'url': '../data/tests/tests_meta.json?v=' + ver('data/tests/tests_meta.json'), 'lazy': True}
    # The All-Time Tests box-score layer (scripts/hist_tests.py), fetched by assets/tests-alltime.js: careers once the
    # group is near, the match-by-match file only when an era or team filter needs it.
    for k, f in (('hist_careers', 'hist_tests_careers'), ('hist_box', 'hist_tests_box')):
        T_SRC[k] = {'url': f'../data/tests/{f}.json?v=' + ver(f'data/tests/{f}.json'), 'lazy': True}
    open('tests/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(page('Who are the best Test players ever? Test cricket, adjusted', t, T_SRC, 'tests', repo), known))
    lazy = lambda f: {'url': f'../data/white-ball/{f}.json?v=' + ver(f'data/white-ball/{f}.json'), 'lazy': True}
    # IPL match rows load with the page; the other formats, every bowling-type file and the True Talent ratings
    # wait until asked for.
    W_SRC = dict({k: f'../data/white-ball/{v}.json?v={ver(f"data/white-ball/{v}.json")}' for k, v in W.items()},
                 ml_T20I=lazy('wb_ml_T20I'), ml_ODI=lazy('wb_ml_ODI'),
                 **{f'style_{f}': lazy(f'wb_style_{f}') for f in ('IPL', 'T20I', 'ODI')},
                 **{f'ridge_{f}': lazy(f'wb_ridge_{f}') for f in ('IPL', 'T20I', 'ODI')},
                 # IPL franchise stints (scripts/wb_ipl_stints.py): fetched by Player Lab's Franchise Stints card only.
                 ipl_stints=lazy('wb_ipl_stints'),
                 # The All-Time ODI box-score layer (scripts/hist_odi.py): fetched only in ODI mode, by assets/wb-alltime.js.
                 hist_careers=lazy('hist_odi_careers'), hist_box=lazy('hist_odi_box'),
                 # IPL Auction Value (scripts/ipl_value.py --json): fetched only in IPL mode, by assets/wb-auction.js.
                 ipl_value=lazy('wb_ipl_value'))
    open('white-ball/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(page('Who are the best one-day and T20 players? White-ball cricket, adjusted', w, W_SRC, 'white-ball', repo), known))
    # T20 Leagues (scripts/t20_global_ridge.py --export): the ladder and global ratings load with the page, each
    # league's file only when its pill is clicked.
    L = ('BBL', 'PSL', 'CPL', 'SA20', 'ILT20', 'MLC', 'BLAST', 'BPL', 'LPL', 'SMAT')
    lg_url = lambda f: f'../data/leagues/{f}.json?v=' + ver(f'data/leagues/{f}.json')
    L_SRC = {'global': lg_url('t20_global'), **{f'lg_{c}': {'url': lg_url(f'lg_{c}'), 'lazy': True} for c in L}}
    os.makedirs('leagues', exist_ok=True)
    lg = page('How strong is each T20 league? T20 leagues, adjusted', open('src/leagues_page.html', encoding='utf-8').read(), L_SRC, 'leagues', repo)
    open('leagues/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(lg, known))
    os.makedirs('draft', exist_ok=True)
    d = draft_page(open('src/draft_page.html', encoding='utf-8').read(), repo)
    open('draft/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(d, known))
    os.makedirs('replay', exist_ok=True)
    r = replay_page(open('src/replay_page.html', encoding='utf-8').read(), repo)
    open('replay/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(r, known))
    os.makedirs('timeless', exist_ok=True)
    m = timeless_page(open('src/timeless_page.html', encoding='utf-8').read(), repo)
    open('timeless/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(m, known))
    os.makedirs('eternal', exist_ok=True)
    y = eternal_page(open('src/eternal_page.html', encoding='utf-8').read(), repo)
    open('eternal/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('mystery', exist_ok=True)
    y = mystery_page(open('src/mystery_page.html', encoding='utf-8').read(), repo)
    open('mystery/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('long-game', exist_ok=True)
    q = long_game_page(open('src/long_game_page.html', encoding='utf-8').read(), repo)
    open('long-game/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(q, known))
    os.makedirs('records', exist_ok=True)
    b = records_page(open('src/records_page.html', encoding='utf-8').read(), repo)
    open('records/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(b, known))
    os.makedirs('arms-race', exist_ok=True)
    q = arms_page(open('src/arms_page.html', encoding='utf-8').read(), repo)
    open('arms-race/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(q, known))
    os.makedirs('selection', exist_ok=True)
    q = selection_page(open('src/selection_page.html', encoding='utf-8').read(), repo)
    open('selection/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(q, known))
    os.makedirs('captains-call', exist_ok=True)
    q = captains_page(open('src/captains_page.html', encoding='utf-8').read(), repo)
    open('captains-call/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(q, known))
    os.makedirs('rain', exist_ok=True)
    a = rain_page(open('src/rain_page.html', encoding='utf-8').read(), repo)
    open('rain/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(a, known))
    os.makedirs('selectors', exist_ok=True)
    q = selectors_page(open('src/selectors_page.html', encoding='utf-8').read(), repo)
    open('selectors/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(q, known))
    os.makedirs('last-over', exist_ok=True)
    o = last_over_page(open('src/last_over_page.html', encoding='utf-8').read(), repo)
    open('last-over/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(o, known))
    os.makedirs('galaxy', exist_ok=True)
    x = galaxy_page(open('src/galaxy_page.html', encoding='utf-8').read(), repo)
    open('galaxy/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(x, known))
    n = open('src/nerds_page.html', encoding='utf-8').read()
    os.makedirs('skyline', exist_ok=True)
    s = skyline_page(open('src/skyline_page.html', encoding='utf-8').read(), repo)
    open('skyline/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(s, known))
    os.makedirs('globe', exist_ok=True)
    g = globe_page(open('src/globe_page.html', encoding='utf-8').read(), repo)
    open('globe/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(g, known))
    os.makedirs('wins', exist_ok=True)
    v = wins_page(open('src/wins_page.html', encoding='utf-8').read(), repo)
    open('wins/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(v, known))
    os.makedirs('player', exist_ok=True)
    open('player/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(player_page(open('src/player_page.html', encoding='utf-8').read(), repo), known))
    os.makedirs('rivalry', exist_ok=True)
    open('rivalry/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(rivalry_page(open('src/rivalry_page.html', encoding='utf-8').read(), repo), known))
    os.makedirs('ask', exist_ok=True)
    open('ask/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(ask_page(open('src/ask_page.html', encoding='utf-8').read(), repo), known))
    os.makedirs('scout', exist_ok=True)
    open('scout/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(scout_page(open('src/scout_page.html', encoding='utf-8').read(), repo), known))
    os.makedirs('twins', exist_ok=True)
    open('twins/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(twins_page(open('src/twins_page.html', encoding='utf-8').read(), repo), known))
    os.makedirs('grounds', exist_ok=True)
    u = grounds_page(open('src/grounds_page.html', encoding='utf-8').read(), repo)
    open('grounds/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(u, known))
    os.makedirs('world-cup', exist_ok=True)
    y = world_cup_page(open('src/world_cup_page.html', encoding='utf-8').read(), repo)
    open('world-cup/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('wtc', exist_ok=True)
    y = wtc_page(open('src/wtc_page.html', encoding='utf-8').read(), repo)
    open('wtc/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('paper', exist_ok=True)
    y = paper_page(open('src/paper_page.html', encoding='utf-8').read(), repo)
    open('paper/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('watch', exist_ok=True)
    y = watch_page(open('src/watch_page.html', encoding='utf-8').read(), repo)
    open('watch/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('echoes', exist_ok=True)
    y = echoes_page(open('src/echoes_page.html', encoding='utf-8').read(), repo)
    open('echoes/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('beat', exist_ok=True)
    y = beat_page(open('src/beat_page.html', encoding='utf-8').read(), repo)
    open('beat/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('degrees', exist_ok=True)
    y = degrees_page(open('src/degrees_page.html', encoding='utf-8').read(), repo)
    open('degrees/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('higher', exist_ok=True)
    y = higher_page(open('src/higher_page.html', encoding='utf-8').read(), repo)
    open('higher/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('greatest', exist_ok=True)
    y = greatest_page(open('src/greatest_page.html', encoding='utf-8').read(), repo)
    open('greatest/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('turning', exist_ok=True)
    y = turning_page(open('src/turning_page.html', encoding='utf-8').read(), repo)
    open('turning/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('today', exist_ok=True)
    y = today_page(open('src/today_page.html', encoding='utf-8').read(), repo)
    open('today/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('150', exist_ok=True)
    y = one_fifty_page(open('src/one_fifty_page.html', encoding='utf-8').read(), repo)
    open('150/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('race', exist_ok=True)
    y = race_page(open('src/race_page.html', encoding='utf-8').read(), repo)
    open('race/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('reach', exist_ok=True)
    y = reach_page(open('src/reach_page.html', encoding='utf-8').read(), repo)
    open('reach/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('belt', exist_ok=True)
    y = belt_page(open('src/belt_page.html', encoding='utf-8').read(), repo)
    open('belt/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('pairs', exist_ok=True)
    y = pairs_page(open('src/pairs_page.html', encoding='utf-8').read(), repo)
    open('pairs/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('fortress', exist_ok=True)
    y = fortress_page(open('src/fortress_page.html', encoding='utf-8').read(), repo)
    open('fortress/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('unlucky', exist_ok=True)
    y = unlucky_page(open('src/unlucky_page.html', encoding='utf-8').read(), repo)
    open('unlucky/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('your-age', exist_ok=True)
    y = your_age_page(open('src/your_age_page.html', encoding='utf-8').read(), repo)
    open('your-age/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('unfinished', exist_ok=True)
    y = unfinished_page(open('src/unfinished_page.html', encoding='utf-8').read(), repo)
    open('unfinished/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('name-match', exist_ok=True)
    y = name_match_page(open('src/name_match_page.html', encoding='utf-8').read(), repo)
    open('name-match/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('grid', exist_ok=True)
    y = grid_page(open('src/grid_page.html', encoding='utf-8').read(), repo)
    open('grid/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('away', exist_ok=True)
    y = away_page(open('src/away_page.html', encoding='utf-8').read(), repo)
    open('away/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('against-all-odds', exist_ok=True)
    y = odds_page(open('src/odds_page.html', encoding='utf-8').read(), repo)
    open('against-all-odds/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('collapse', exist_ok=True)
    y = collapse_page(open('src/collapse_page.html', encoding='utf-8').read(), repo)
    open('collapse/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('ledger', exist_ok=True)
    y = ledger_page(open('src/ledger_page.html', encoding='utf-8').read(), repo)
    open('ledger/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('greatest-matches', exist_ok=True)
    y = greatest_matches_page(open('src/greatest_matches_page.html', encoding='utf-8').read(), repo)
    open('greatest-matches/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('lost-years', exist_ok=True)
    y = lost_years_page(open('src/lost_years_page.html', encoding='utf-8').read(), repo)
    open('lost-years/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(y, known))
    os.makedirs('sides', exist_ok=True)
    e = sides_page(open('src/sides_page.html', encoding='utf-8').read(), repo)
    open('sides/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(e, known))
    os.makedirs('getting-in', exist_ok=True)
    i = settle_page(open('src/settle_page.html', encoding='utf-8').read(), repo)
    open('getting-in/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(i, known))
    os.makedirs('museum', exist_ok=True)
    h = museum_page(open('src/museum_page.html', encoding='utf-8').read(), repo)
    open('museum/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(h, known))
    os.makedirs('myths', exist_ok=True)
    b = myths_page(open('src/myths_page.html', encoding='utf-8').read(), repo)
    open('myths/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(b, known))
    os.makedirs('careers', exist_ok=True)
    c = careers_page(open('src/careers_page.html', encoding='utf-8').read(), repo)
    open('careers/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(c, known))
    os.makedirs('one-cricket', exist_ok=True)
    c = one_cricket_page(open('src/one_cricket_page.html', encoding='utf-8').read(), repo)
    open('one-cricket/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(c, known))
    os.makedirs('stat-machine', exist_ok=True)
    a = stat_machine_page(open('src/stat_machine_page.html', encoding='utf-8').read(), repo)
    open('stat-machine/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(a, known))
    os.makedirs('nerds', exist_ok=True)
    open('nerds/index.html', 'w', encoding='utf-8', newline='\n').write(stamp(nerds_page(quote_check(n), repo), known))
    open('index.html', 'w', encoding='utf-8', newline='\n').write(stamp(home_page(open('src/home_page.html', encoding='utf-8').read()), known))
    for name in front.PAGES:
        front.finish(name, ver)
    for name in CARDS:
        add_share_tags(name)
    missing = open('src/404_page.html', encoding='utf-8').read()
    open('404.html', 'w', encoding='utf-8', newline='\n').write(missing)
    print('built; data through', known['all']['through'])
