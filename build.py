"""Wrap the two dashboard pages into standalone HTML pages for GitHub Pages."""
import json, re

FOOT = """<footer class="site-foot">
  Ball-by-ball data from <a href="https://cricsheet.org">Cricsheet</a> (Open Data Commons Attribution licence).
  Career figures from ESPNcricinfo Statsguru. Models, data files and the scripts that made them are in
  <a href="https://github.com/{repo}">the GitHub repo</a> (<code>data/</code> and <code>scripts/</code>). Data to early December 2026.
</footer>"""

NAV = """<nav class="site-nav">
  <a class="brand" href="{root}">Cricket, adjusted</a>
  <a class="nav" href="{root}tests/"{t}>Tests</a>
  <a class="nav" href="{root}white-ball/"{w}>IPL, T20Is and ODIs</a>
</nav>"""

def page(title, body, sources, which, repo):
    body = re.sub(r'<meta name="dash-[^"]+"(?: content="[^"]*")?>\n', '', body)
    body = body.replace('Both scripts and their inputs are in Sources beside the page.',
                        'Both scripts and their inputs are in the GitHub repo (scripts/ and data/).')
    body = body.replace('The model script and its inputs are in Sources beside the page.',
                        'The model script and its inputs are in the GitHub repo (scripts/ and data/).')
    nav = NAV.format(root='../', t=' aria-current="page"' if which == 't' else '', w=' aria-current="page"' if which == 'w' else '')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="../assets/site.css">
<script src="../assets/d3.min.js"></script>
<script>window.DASH_SOURCES = {json.dumps(sources)};</script>
<script src="../assets/dash.js"></script>
</head>
<body>
{nav}
<main class="site-wrap">
<div id="dash-root">
{body}
</div>
{FOOT.format(repo=repo)}
</main>
</body>
</html>
"""

if __name__ == '__main__':
    import sys
    repo = sys.argv[1]
    t = open('src/tests_page.html').read()
    w = open('src/white_ball_page.html').read()
    T = {'alltime': 'alltime_batting', 'era': 'era_par', 'xbat': 'x_batting', 'xbowl': 'x_bowling', 'xyears': 'x_batting_years',
         'xbowlyears': 'x_bowling_years', 'xphases': 'x_phases', 'alltimebowl': 'alltime_bowling'}
    W = {'bat': 'wb_batting', 'bowl': 'wb_bowling', 'batyears': 'wb_bat_years', 'bowlyears': 'wb_bowl_years', 'exp': 'wb_exp_table', 'levels': 'wb_levels'}
    open('tests/index.html', 'w').write(page('Test cricket, adjusted', t, {k: f'../data/tests/{v}.json' for k, v in T.items()}, 't', repo))
    open('white-ball/index.html', 'w').write(page('White-ball cricket, adjusted', w, {k: f'../data/white-ball/{v}.json' for k, v in W.items()}, 'w', repo))
    print('built')
