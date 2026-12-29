"""Refresh every data file and page from Cricsheet: download, rebuild what changed, stamp the dates.

    python scripts/refresh_all.py              # download, then rebuild whatever has new matches
    python scripts/refresh_all.py --dry-run    # download and compare only; nothing in the repo changes
    python scripts/refresh_all.py --local raw  # use ZIPs already on disk (tests_json.zip ..., leagues/bbl_male_json.zip ...)
    python scripts/verify_refresh.py           # afterwards, before committing

Needs no files outside the repo: whatever Cricsheet doesn't hold is frozen in data/baselines/ (scripts/freeze_baselines.py).
Downloads, scratch files and logs go to .refresh/ (git-ignored). Peak memory is about 4 GB (wb_model.py).

data/refresh.json is the record of the last refresh. `facts` (counts and last day of play) fills the {{...}} tokens in src/ when
build.py runs. `groups` holds a hash of each group's matches, scripts and baselines: a group whose hash hasn't moved is skipped.
A failed run puts the data files and pages back as they were.

EXTRAS are the player pages built from every ball: rebuilt after the groups, with settings that were chosen and tested long ago and are never
chosen again here. Each stands alone. If one can't be rebuilt, or its own tests fail on the new numbers, its old files go back, its page keeps
its old date, and everything else is still published. Pages that report a finished experiment (Myth Lab, The Rain Rule, The Stat Machine, The Long Game, Career Forecasts) are
not rebuilt at all: their verdicts belong to the matches they were tested on, and each shows the day its data ends.
"""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import datetime
from email.utils import formatdate, parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from zipfile import ZIP_DEFLATED, ZipFile, is_zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from bowler_styles import load_styles  # noqa: E402
from cricsheet_io import eligible, matches  # noqa: E402
import faults  # noqa: E402
import packed  # noqa: E402
from venues import CITY_COUNTRY  # noqa: E402

URL = 'https://cricsheet.org/downloads/'
MAIN = {'Tests': 'tests_json.zip', 'ODIs': 'odis_json.zip', 'T20Is': 't20s_json.zip', 'IPL': 'ipl_json.zip'}
LEAGUES = {'BBL': 'bbl', 'PSL': 'psl', 'CPL': 'cpl', 'SA20': 'sat', 'ILT20': 'ilt', 'MLC': 'mlc', 'BLAST': 'ntb', 'BPL': 'bpl',
           'LPL': 'lpl', 'SMAT': 'sma'}
ARCHIVES = {**MAIN, **{k: f'leagues/{v}_male_json.zip' for k, v in LEAGUES.items()}}
MANIFEST = ROOT / 'data' / 'refresh.json'
PAGES = ('index.html', 'rivalry/index.html', 'ask/index.html', 'turning/index.html', 'unfinished/index.html', '150/index.html', 'today/index.html', 'belt/index.html', 'fortress/index.html', 'race/index.html', 'reach/index.html', 'away/index.html', 'grid/index.html', 'name-match/index.html', 'against-all-odds/index.html', 'greatest/index.html', 'your-age/index.html', 'unlucky/index.html', 'pairs/index.html', 'tests/index.html', 'white-ball/index.html', 'leagues/index.html', 'draft/index.html', 'replay/index.html', 'timeless/index.html', 'eternal/index.html', 'mystery/index.html', 'higher/index.html', 'degrees/index.html', 'last-over/index.html', 'skyline/index.html', 'galaxy/index.html', 'globe/index.html', 'museum/index.html', 'watch/index.html', 'long-game/index.html', 'collapse/index.html', 'arms-race/index.html', 'selection/index.html', 'captains-call/index.html', 'ledger/index.html', 'beat/index.html', 'wtc/index.html', 'paper/index.html', 'records/index.html', 'myths/index.html', 'wins/index.html', 'sides/index.html', 'twins/index.html', 'scout/index.html', 'player/index.html', 'lost-years/index.html', 'greatest-matches/index.html', 'echoes/index.html', 'grounds/index.html', 'world-cup/index.html', 'getting-in/index.html', 'one-cricket/index.html', 'careers/index.html', 'rain/index.html', 'stat-machine/index.html', 'selectors/index.html', 'nerds/index.html')
SHARED = ['scripts/cricsheet_io.py', 'scripts/bowler_styles.py', 'scripts/venues.py', 'scripts/match_info.py', 'data/bowler_styles.csv', 'scripts/who_is_who.py', 'data/players/who_is_who.json', 'scripts/put_right.py', 'data/matches/put_right.json']
GROUPS = {   # what each group is made from; any change here rebuilds it
    'tests': dict(archives=['Tests'], files=SHARED + [f'scripts/{s}.py' for s in (
        'parse', 'innings', 'alltime', 'alltime_bowl2', 'hist_tests', 'xmodel', 'ridge_model', 'tests_meta', 'galaxy_data', 'globe', 'timeless', 'museum')] + ['data/globe/grounds.csv'] + [
        f'data/baselines/{f}' for f in ('kaggle_tests.zip', 'test_batting_2019.csv', 'test_bowling_50w.csv', 'test_people.csv', 'test_idle.csv')]),
    'white-ball': dict(archives=['IPL', 'T20Is', 'ODIs'], files=SHARED + [f'scripts/{s}.py' for s in (
        'parse_wb', 'wb_model', 'wb_wpa', 'wb_ridge_model', 'wb_ipl_stints', 'ipl_value', 'hist_odi')] + [
        'data/ipl_salary_overrides.csv'] + [f'data/baselines/{f}' for f in (
            'kaggle_odis.zip', 'ipl_salaries.csv', 'supplemental/odis_json.zip', 'supplemental/t20s_json.zip')]),
    'leagues': dict(archives=['IPL', *LEAGUES], files=SHARED + [
        'scripts/wb_ridge_model.py', 'scripts/t20_global_ridge.py', 'scripts/t20_forecast_freeze.py', 'scripts/draft_profiles.py', 'scripts/draft_ages.py',
        'scripts/ball_matches.py', 'scripts/last_over.py', 'scripts/wb_wpa.py']),
}
BALLS = ['scripts/every_ball.py']
LONGEST = 1500                     # seconds a step may take
# Steps in order (a list is run side by side); tests to pass; files they write; scratch they leave; anything they are made from besides the groups.
# Pages are made `--jobs` at a time, then the site once, then each page's tests. page: its tests read the built page. needs: another page whose scratch it reads; if that one fails, so does this.
# after: another page whose published file it reads. last: once all the others are done and tested. every: days that must pass before it's rebuilt again, for a page that is big or slow and hardly moves.
EXTRAS = {
    'wins': dict(steps=['scripts/wins_data.py', 'scripts/wins.py'], tests='scripts/test_wins.py', scratch='.refresh/wins',
                 writes=['data/wins/players.json', 'data/wins/years.json'], files=['data/baselines/wins_field.zip', 'data/baselines/supplemental/t20s_json.zip']),
    'sides': dict(steps=['scripts/sides_data.py odi', 'scripts/sides_data.py t20', 'scripts/sides.py'], tests='scripts/test_sides.py', scratch='.refresh/sides',
                  writes=['data/sides/odi.json', 'data/sides/leagues.json'], files=['scripts/wins.py', 'scripts/wins_data.py', 'data/baselines/wins_field.zip', 'data/sides/check.json'],
                  needs='wins'),                                         # reads the Test tables wins_data.py leaves in its scratch
    'your-way': dict(steps=['scripts/greatest_data.py'], tests='scripts/test_greatest.py', scratch='.refresh/greatest', needs='wins',                    # weighs its figures, so they must be the same week's
                     writes=['data/greatest/*.json', 'data/home/greatest.svg'], files=['scripts/greatest_mixes.js', 'assets/greatest-core.js'], page=True),
    'unlucky': dict(steps=['scripts/unlucky.py', 'scripts/unlucky_check.py'], tests='scripts/test_unlucky.py', scratch='.refresh/unlucky', needs='wins',      # reads its tables, and checks itself against its totals. A new World Cup: TITLES, by hand
                    writes=['data/unlucky/*.json', 'data/home/unlucky.svg'], files=['assets/unlucky.js'], page=True),
    'pairs': dict(steps=['scripts/stands.py', 'scripts/stands_check.py'], tests='scripts/test_stands.py', scratch='.refresh/stands', needs='wins', after='selectors',      # takes who is who from wins_data.py's scratch, and links to The Player File. The old scorecards' stands: stands.py cards, by hand
                  writes=['data/stands/page.json', 'data/stands/men.json', 'data/stands/??.json', 'data/home/pairs.svg'], files=['assets/pairs.js', 'scripts/player_links.py', 'scripts/who_is_who.py', 'data/baselines/stands.zip', 'data/baselines/kaggle_tests.zip', 'data/baselines/kaggle_odis.zip'], page=True),
    'your-age': dict(steps=['scripts/your_age.py', 'scripts/your_age_check.py'], tests='scripts/test_your_age.py', scratch='.refresh/your-age', needs='wins',      # reads its tables and names the men worth most
                     writes=['data/your-age/*.json', 'data/home/your-age.svg'], files=['assets/your-age.js', 'scripts/your_age_try.js', 'data/baselines/selectors_people.zip', 'data/scout/ages.csv'], page=True),
    'grounds': dict(steps=['scripts/grounds_data.py', 'scripts/grounds.py read', 'scripts/grounds_build.py'], tests='scripts/test_grounds.py', scratch='.refresh/grounds',
                    writes=['data/grounds/grounds.json', 'data/grounds/men.json'], files=['scripts/wins_data.py', 'data/grounds/settings.json', 'data/grounds/check.json'],
                    needs='wins'),                                       # takes the players' names from wins_data.py's scratch
    'one-cricket': dict(steps=['scripts/one_cricket.py cache', 'scripts/one_cricket_tables.py all', 'scripts/one_cricket_page.py'],
                        tests='scripts/test_one_cricket.py', scratch='.refresh/raw/one_cricket',
                        writes=['data/one-cricket/bowlers.json', 'data/home/one-cricket.svg'], files=['scripts/one_cricket_backtest.py']),
    'selectors': dict(steps=['scripts/selectors_data.py', 'scripts/selectors_picks.py build', 'scripts/selectors_page.py'],
                      tests='scripts/test_selectors.py', scratch='.refresh/selectors',
                      writes=['data/selectors/*-*.json', 'data/selectors/page.json', 'data/selectors/players.json', 'data/home/selectors.svg'],
                      files=['scripts/tournaments.py', 'scripts/selectors_model.py', 'scripts/selectors_judge.py', 'data/baselines/selectors_people.zip']),
    'ask': dict(steps=['scripts/ask_data.py'], tests='scripts/test_ask.py', scratch='.refresh/ask', needs='selectors',              # who is who comes from The Selectors' scratch
                writes=['data/ask/balls-*.json', 'data/ask/cards-*.json', 'data/ask/who.json', 'data/ask/words.json'], files=['assets/ask-core.js', 'assets/ask-read.js', 'data/ask/questions.txt', 'data/ask/test.json']),
    'getting-in': dict(steps=['scripts/settle_data.py T20 .refresh/settle', 'scripts/settle_build.py .refresh/settle', 'scripts/settle_build.py picture'],
                       tests='scripts/test_settle.py', scratch='.refresh/settle',
                       writes=['data/settle/settle.json', 'data/settle/fixture.json', 'data/home/settle.svg'],
                       files=['scripts/settle_model.py', 'scripts/settle_test.py']),
    'rain': dict(steps=['scripts/rain_data.py .refresh/rain', 'scripts/rain_real.py .refresh/rain .refresh/rain/real.json', 'scripts/rain_build.py .refresh/rain'],
                 tests='scripts/test_rain.py', scratch='.refresh/rain', writes=['data/rain/rain.json', 'data/home/rain.svg'],
                 files=['scripts/rain_rule.py', 'scripts/rain_dl.py', 'scripts/rain_test.py']),
    'long-game': dict(steps=['scripts/long_game.py states', ['scripts/one_clock.py start', 'scripts/long_page.py people'], 'scripts/long_page.py new', 'scripts/long_page.py write'],      # new: only the years with something new, unless a Test was corrected
                      tests='scripts/test_long_game.py', scratch='.refresh/long', writes=['data/long-game/20*.json', 'data/long-game/index.json', 'data/long-game/table.json', 'data/long-game/start.json'], needs='sides',      # starts from The Ledger's odds
                      files=['scripts/long_model.py', 'scripts/one_clock.py', 'scripts/captain_model.py', 'scripts/ledger_model.py', 'data/long-game/clock.json', 'scripts/great_tests.py', 'scripts/great_model.py', 'scripts/rain_rule.py', 'data/long-game/frozen.json', 'data/long-game/check.json'], page=True),
    'captains-call': dict(steps=['scripts/captain_page.py new'], tests='scripts/test_captains.py', scratch='.refresh/captain', needs='long-game',      # only the years since the last Test it has: the rest keep
                          writes=['data/captains-call/calls.json', 'data/home/captains-call.svg'],
                          files=['scripts/captain_model.py', 'scripts/captain_judge.py', 'scripts/one_clock.py', 'data/long-game/clock.json', 'scripts/long_model.py', 'data/captains-call/frozen.json', 'data/captains-call/names.json', 'data/captains-call/check.json'], page=True),
    'greatest': dict(steps=['scripts/great_model.py states', ['scripts/great_model.py T20 new', 'scripts/great_model.py ODI new'], 'scripts/great_tests.py', 'scripts/great_build.py new'],
                     tests='scripts/test_great.py', scratch='.refresh/great', needs='long-game',                    # only new matches: every other chance would move a hair each week, 12 MB of them
                     writes=['data/greatest-matches/*-*.json', 'data/greatest-matches/index.json', 'data/home/greatest-matches.svg'],
                     files=['scripts/rain_rule.py', 'scripts/great_nerve.py', 'scripts/tournaments.py']),
    'echoes': dict(steps=['scripts/echoes_build.py'], tests='scripts/test_echoes.py', scratch='.refresh/echoes', needs='greatest',                    # links to its matches; the test and its weights: echoes_test.py, by hand
                   writes=['data/echoes/T20.json', 'data/echoes/ODI.json', 'data/home/echoes.svg'], page=True,
                   files=['scripts/echoes_test.py', 'data/echoes/weights.json', 'data/echoes/result.json', 'assets/echoes-core.js']),
    'arms-race': dict(steps=['scripts/arms_page.py new'], tests='scripts/test_arms.py', scratch='.refresh/arms',                    # before the Ledger, which marks its forecast by seasons.json
                      writes=['data/arms-race/seasons.json', 'data/arms-race/race.json', 'data/home/arms-race.svg'],
                      files=['scripts/arms_data.py', 'scripts/arms_why.py', 'scripts/arms_model.py', 'scripts/arms_test.py', 'data/arms-race/check.json', 'data/bowler_styles.csv'], page=True),
    'selection': dict(steps=['scripts/sel_page.py weekly'], tests='scripts/test_selection.py', scratch='.refresh/selection', needs=('one-cricket', 'sides'),      # every man's figures; what they're worth: sel_page.py rating, by hand
                      writes=['data/selection/men.json', 'data/home/selection.svg'], page=True,
                      files=['scripts/sel_model.py', 'scripts/one_cricket_backtest.py', 'scripts/selection_best.js', 'assets/selection-core.js', 'data/selection/rating.json', 'data/draft/ipl_2027_squads.csv']),
    'ledger': dict(steps=['scripts/ledger.py weekly'], tests='scripts/test_ledger.py', scratch='.refresh/ledger', needs='sides', after='arms-race',      # freezes the next quarter when it's time, and marks what has settled
                   writes=['data/ledger/**/*.json'], files=['data/arms-race/seasons.json', 'scripts/ledger_model.py', 'scripts/sides.py']),
    'reach': dict(steps=['scripts/reach.py', 'scripts/reach_check.py'], tests='scripts/test_reach.py', scratch='.refresh/reach', needs=('ask', 'race', 'belt'), writes=['data/reach/page.json', 'data/home/reach.svg'], page=True,
                  files=['assets/reach.js', 'scripts/belt.py', 'data/belt/added.json', 'data/baselines/wins_field.zip', 'data/baselines/kaggle_tests.zip', 'data/baselines/kaggle_odis.zip']),      # matches our files lack: added.json, by hand
    'race': dict(steps=['scripts/race.py', 'scripts/race_check.py'], tests='scripts/test_race.py', scratch='.refresh/race', needs='ask', writes=['data/race/*.json', 'data/home/race.svg'], page=True,
                 files=['assets/race.js', 'scripts/race_try.js', 'data/baselines/selectors_people.zip', 'data/scout/ages.csv']),
    'belt': dict(steps=['scripts/belt.py', 'scripts/belt_check.py'], tests='scripts/test_belt.py', scratch='.refresh/belt', writes=['data/belt/page.json', 'data/home/belt.svg'], page=True,      # matches our files lack: added.json, by hand
                 files=['assets/belt.js', 'data/belt/added.json', 'data/baselines/kaggle_tests.zip', 'data/baselines/kaggle_odis.zip', 'data/wtc/cycles.json']),
    'fortress': dict(steps=['scripts/fortress.py', 'scripts/fortress_check.py'], tests='scripts/test_fortress.py', scratch='.refresh/fortress', needs='sides',      # the odds. Where the matches our files lack were played: places.json, by hand
                     writes=['data/fortress/TEST.json', 'data/fortress/ODI.json', 'data/fortress/T20I.json', 'data/fortress/LEAGUES.json', 'data/fortress/page.json', 'data/fortress/twice.json'], page=True,
                     files=['assets/fortress.js', 'scripts/belt.py', 'scripts/sides.py', 'scripts/grounds_data.py', 'data/globe/grounds.csv', 'data/fortress/places.json', 'data/belt/added.json', 'data/baselines/kaggle_tests.zip', 'data/baselines/kaggle_odis.zip',
                            'data/baselines/supplemental/odis_json.zip', 'data/baselines/supplemental/t20s_json.zip']),
    'stories': dict(steps=['scripts/stories.py'], tests='scripts/test_stories.py', scratch='.refresh/stories', needs='wins', after=('selectors', 'greatest', 'grounds', 'getting-in'), writes=['data/stories/??.json', 'data/stories/through.json'],      # the rule and its test: story_form.py, by hand
                    files=['scripts/story_form.py', 'scripts/story_rule.py', 'scripts/player_file.py', 'scripts/player_links.py', 'data/stories/form.json', 'data/bowler_styles.csv', 'assets/story-core.js']),
    'wtc': dict(steps=['scripts/wtc.py weekly'], tests='scripts/test_wtc.py', scratch='.refresh/wtc', needs='sides', writes=['data/wtc/live.json'],      # fixtures and points docked: cycles.json, by hand
                files=['scripts/wtc_model.py', 'scripts/wtc_play.js', 'assets/wtc-core.js', 'scripts/ledger_model.py', 'scripts/sides.py', 'data/wtc/cycles.json']),
    'today': dict(steps=['scripts/today.py'], tests='scripts/test_today.py', scratch='.refresh/today', last=True, page=True, writes=['data/today/*.json'],      # after The Greatest Matches and Match Winners: it quotes them. The home page's card too
                  files=['assets/today.js', 'data/collapse/page.json', 'data/collapse/innings.json', 'data/turning/page.json', 'data/turning/balls.json', 'data/baselines/wins_field.zip', 'data/baselines/supplemental/odis_json.zip', 'data/baselines/supplemental/t20s_json.zip', 'data/baselines/kaggle_tests.zip', 'data/baselines/kaggle_odis.zip']),
    '150': dict(steps=['scripts/one_fifty.py'], tests='scripts/test_one_fifty.py', scratch='.refresh/one-fifty', last=True, page=True, writes=['data/one-fifty/page.json'],      # it quotes Match Winners, The Greatest Matches and The Long Room
                files=['assets/one-fifty.js', 'data/records/records.json', 'data/records/check.json', 'data/baselines/kaggle_tests.zip']),
    'paper': dict(steps=['scripts/paper.py weekly', 'scripts/paper_check.py'], tests='scripts/test_paper.py', scratch='.refresh/paper', last=True,      # it quotes the pages above, old figures or new
                  writes=['data/paper/*.json'], files=['scripts/player_links.py', 'scripts/records_gen.py', 'data/scout/scout.json', 'data/stat-machine/page.json', 'data/records/records.json'], page=True),
    'degrees': dict(steps=['scripts/degrees_data.py', 'scripts/degrees.py', 'scripts/degrees_check.py'], tests='scripts/test_degrees.py', scratch='.refresh/degrees', after=('wins', 'selectors'),      # names come from their lists
                    writes=['data/degrees/web.bin', 'data/degrees/*.json'], files=['scripts/degrees_words.py', 'scripts/degrees_find.js', 'scripts/degrees_chains.js', 'assets/degrees-core.js', 'scripts/player_links.py', 'data/baselines/wins_field.zip'], page=True),
    'grid': dict(steps=['scripts/grid.py', 'scripts/grid_check.py'], tests='scripts/test_grid.py', scratch='.refresh/grid', needs='degrees', after=('wins', 'selectors'), writes=['data/grid/men.json', 'data/grid/days.json', 'data/grid/twice.json'],      # the check draws the new days, by grid_days.js, once every fact agrees. A new World Cup final: CUPS and finals.json, by hand
                 files=['scripts/degrees_data.py', 'scripts/grid_days.js', 'assets/grid-core.js', 'scripts/player_links.py', 'data/grid/finals.json', 'data/mystery/answers.json', 'data/baselines/kaggle_tests.zip', 'data/baselines/kaggle_odis.zip', 'data/baselines/ipl_salaries.csv', 'data/draft/ipl_2027_squads.csv'], page=True),
    'higher': dict(steps=['scripts/higher.py'], tests='scripts/test_higher.py', scratch='.refresh/higher', last=True, writes=['data/higher/*.json'],      # after everything: its questions are the pages' own figures. Days that have begun stay as they were
                   files=['scripts/higher_echoes.js', 'assets/echoes-core.js', 'assets/higher-core.js', 'scripts/player_links.py', 'data/myths/results.json', 'data/collapse/page.json', 'data/greatest/page.json'], page=True),
}


# ---- what is published ------------------------------------------------------------------------------------------------

def published(read):
    """{name: (count, last match date or None)} from the exported files. `read(path)` returns a parsed file, or None when it
    doesn't exist; verify_refresh.py calls this on the working tree and on the last commit."""
    out = {}
    tables = [('Tests', 'data/tests/tests_matchlevel.json'), ('Tests (scorecards)', 'data/tests/hist_tests_box.json'),
              ('ODIs (scorecards)', 'data/white-ball/hist_odi_box.json')]
    tables += [(name, f'data/white-ball/wb_ml_{fmt}.json') for name, fmt in (('ODIs', 'ODI'), ('T20Is', 'T20I'), ('IPL', 'IPL'))]
    for name, path in tables:
        d = read(path)
        if d:
            col = d['match_cols'].index('date')
            out[name] = (len(d['matches']), max(m[col] for m in d['matches']))
    for code in LEAGUES:
        d = read(f'data/leagues/lg_{code}.json')
        if d:
            out[code] = (d['meta']['matches'], d['meta']['last'])
    for name, path in (('All-time batters', 'data/tests/alltime_batting.json'), ('All-time bowlers', 'data/tests/alltime_bowling.json')):
        d = read(path)
        if d:
            out[name] = (len(d['rows']), None)
    return out


def read_disk(path):
    p = ROOT / path
    return packed.load(p) if p.exists() else None


# ---- download ---------------------------------------------------------------------------------------------------------

PAUSE = 5                          # seconds between two requests: Cricsheet is a free service
AWAY = ('Stopped, nothing changed: Cricsheet {}. It may be checking for automated visitors, so nothing more was asked of it. The site stays as it was. '
        'Wait for the next Monday, or fetch the files in a browser and run this by hand (README, "If Cricsheet says no").')


def refused(status, kind):
    """What to say when the answer is a refusal, not a file. A refusal is never asked again, or got round."""
    if status in (401, 403, 429, 503):
        return f'refused (HTTP {status})'
    return 'answered with a web page instead of a file' if 'html' in str(kind) else None


def fetch(name, raw):
    """One request for one archive, which is sent only if it's newer than the copy in `raw`. True when a new one came."""
    dest = raw / ARCHIVES[name]
    have = dest.stat() if dest.exists() else None
    ask = urllib.request.Request(URL + dest.name, headers={'User-Agent': 'cricket-data-refresh/1.0', **({'If-Modified-Since': formatdate(have.st_mtime, usegmt=True)} if have else {})})
    part = dest.with_suffix('.part')
    for last in (False, True):                       # a second try for a line that dropped, never for a refusal
        try:
            with urllib.request.urlopen(ask, timeout=120) as r:
                kind, size, stamp = r.headers['Content-Type'], r.headers['Content-Length'], r.headers['Last-Modified']      # Cricsheet leaves the last two out of some replies
                if no := refused(None, kind):
                    sys.exit(AWAY.format(no))
                stamp = parsedate_to_datetime(stamp).timestamp() if stamp else None
                if have and stamp and size and int(size) == have.st_size and abs(stamp - have.st_mtime) < 2:
                    return False
                dest.parent.mkdir(parents=True, exist_ok=True)
                with open(part, 'wb') as f:
                    shutil.copyfileobj(r, f, 1 << 20)
            got = part.stat().st_size
            if size and got != int(size):
                raise IOError(f'got {got:,} of {int(size):,} bytes')
            if not is_zipfile(part):                 # a cut-off file fails here too: a ZIP's index is at its end
                raise IOError(f'not a complete ZIP ({got:,} bytes, {kind})')
            with ZipFile(part) as z:
                bad = z.testzip()                    # reads every entry against its CRC
            if bad:
                raise IOError(f'{bad} is corrupt')
            break
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return False
            if no := refused(e.code, (e.headers or {}).get('Content-Type')):
                sys.exit(AWAY.format(no))
            wrong = e
        except OSError as e:
            wrong = e
        if last:
            raise RuntimeError(f'downloading {dest.name}: {wrong}') from wrong
        time.sleep(60)
    os.replace(part, dest)
    if stamp:
        os.utime(dest, (stamp, stamp))
    return True


# ---- inventory -------------------------------------------------------------------------------------------------------

def crcs(path):
    with ZipFile(path) as z:
        return {Path(i.filename).stem: i.CRC for i in z.infolist()}


def wanted(name, info):
    """(does a rebuild read this match, does it count as one of the format's modelled matches)"""
    if info.get('gender') != 'male' or len(info.get('teams', [])) != 2:
        return False, False
    if name == 'Tests':
        return (info.get('match_type') == 'Test',) * 2
    if name == 'ODIs':                 # hist_odi.py reads every men's ODI, the models only the eligible ones
        odi = info.get('match_type') == 'ODI'
        return odi, odi and eligible(info, 'ODI')
    if name == 'T20Is':
        return (info.get('match_type') == 'T20' and eligible(info, 'T20I'),) * 2
    return True, True


def prune_supplemental(raw, keys):
    """Copy the frozen Afghanistan ZIPs beside the downloads, without any match Cricsheet itself now has (a day's slip allowed)."""
    dropped = 0
    (raw / 'supplemental').mkdir(parents=True, exist_ok=True)
    for name in ('ODIs', 'T20Is'):
        have = keys[name]
        with ZipFile(ROOT / 'data' / 'baselines' / 'supplemental' / MAIN[name]) as src, \
                ZipFile(raw / 'supplemental' / MAIN[name], 'w', ZIP_DEFLATED) as dest:
            for item in src.infolist():
                if item.filename.endswith('.json'):
                    info = json.loads(src.read(item))['info']
                    day = datetime.date.fromisoformat(info['dates'][0])
                    if any(((day + datetime.timedelta(k)).isoformat(), tuple(sorted(info['teams']))) in have for k in (-1, 0, 1)):
                        dropped += 1
                        continue
                dest.writestr(item, src.read(item))
    return dropped


def take_stock(raw, sweep=None):
    """Read every archive once: match counts, last day of play, content hashes and bowlers without a style. sweep: faults.Sweep, which looks at each match on the way."""
    styles, stock, unlisted, keys = load_styles(), {}, {}, {}
    today = datetime.date.today().isoformat()

    def add(name, entry, match, crc):
        info = match['info']
        if sweep:
            sweep.add(name, crc.split(':')[0], match)
        used, counted = wanted(name, info)
        if not used:
            return
        keys[name].add((info['dates'][0], tuple(sorted(info['teams']))))
        entry['hash'].append(crc)
        if not counted:
            return
        entry['n'] += 1
        entry['last'] = max(entry['last'], min(info['dates'][-1], today))
        entry['matches'].append((info['dates'][0], ' v '.join(info['teams']), info.get('city') or info.get('venue', '')))
        people = info.get('registry', {}).get('people', {})
        for innings in match.get('innings', []):
            if innings.get('super_over'):
                continue
            for over in innings.get('overs', []):
                for ball in over['deliveries']:
                    extras = ball.get('extras', {})
                    entry['balls'] += not ('wides' in extras or 'noballs' in extras)
                    pid = people.get(ball['bowler'], ball['bowler'])
                    if pid not in styles:
                        who = unlisted.setdefault(pid, dict(name=ball['bowler'], balls={}))
                        who['balls'][name] = who['balls'].get(name, 0) + 1

    for name, file in ARCHIVES.items():
        crc, entry = crcs(raw / file), dict(n=0, last='', balls=0, hash=[], matches=[])
        keys[name] = set()
        stock[name] = entry
        for stem, match in matches(raw / file, supplemental=False):
            add(name, entry, match, f'{stem}:{crc[stem]}')
    dropped = prune_supplemental(raw, keys)
    for name in ('ODIs', 'T20Is'):
        crc = crcs(raw / 'supplemental' / MAIN[name])
        for stem, match in matches(raw / 'supplemental' / MAIN[name], supplemental=False):
            add(name, stock[name], match, f'{stem}:{crc[stem]}')
    for entry in stock.values():
        entry['hash'] = hashlib.sha256('\n'.join(sorted(entry['hash'])).encode()).hexdigest()[:16]
    return stock, unlisted, dropped


def group_hash(group, stock):
    return digest([f'{name}={stock[name]["hash"]}' for name in GROUPS[group]['archives']], GROUPS[group]['files'])


def extra_hash(name, groups):
    x = EXTRAS[name]
    return digest([f'{g}={groups[g]}' for g in sorted(groups)], BALLS + scripts_of(x) + [x['tests']] + x['files'])


def wants(name, key='needs'):
    n = EXTRAS[name].get(key) or ()                                            # one name, or several
    return (n,) if isinstance(n, str) else tuple(n)


def scripts_of(x):
    return list(dict.fromkeys(s.split()[0] for step in x['steps'] for s in ([step] if isinstance(step, str) else step)))


def due_extras(hashes, was, when, today, force=False):
    """The player pages to rebuild: what they are made from has changed and their time has come round, and any page those need."""
    def ready(x):
        last = when.get(x)
        return not last or (today - datetime.date.fromisoformat(last)).days >= EXTRAS[x].get('every', 0)
    due = {x for x in EXTRAS if force or hashes[x] != was.get(x) and ready(x)}
    ask = list(due)
    while ask:
        n = wants(ask.pop())
        ask += n
        due.update(n)
    return [x for x in EXTRAS if x in due]


def digest(lines, files):
    h = hashlib.sha256()
    for line in lines:
        h.update(f'{line}\n'.encode())
    for file in files:
        body = (ROOT / file).read_bytes()
        h.update(file.encode() + (body if file.endswith('.zip') else body.replace(b'\r\n', b'\n')))   # same hash on Windows and Linux
    return h.hexdigest()[:16]


# ---- rebuild ---------------------------------------------------------------------------------------------------------

def look():
    """Every data file with its size and time, to see what a step has written."""
    return {p: (s.st_size, s.st_mtime_ns) for p in (ROOT / 'data').rglob('*') if p.is_file() for s in [p.stat()]}


def last_line(error):
    return str(error).strip().splitlines()[-1][:300]


class Runner:
    def __init__(self, work, repo=(), jobs=1):
        self.repo, self.logs, self.jobs, self.free = repo, work / 'logs', jobs, threading.Semaphore(jobs)      # never more than `jobs` steps at once
        self.logs.mkdir(parents=True, exist_ok=True)
        self.times = []
        # Fixed thread and hash settings, so the same matches always give the same files.
        self.env = dict(os.environ, PYTHONUTF8='1', PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1',
                        OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')

    def together(self, steps):
        """Steps that don't wait for each other, side by side."""
        with ThreadPoolExecutor(len(steps)) as pool:
            for job in [pool.submit(self, *s.split(), name=f'{Path(s.split()[0]).stem}-{i}') for i, s in enumerate(steps)]:
                job.result()

    def __call__(self, script, *args, name=None):
        name = name or Path(script).stem
        log = self.logs / f'{name}.log'
        with self.free, open(log, 'w', encoding='utf-8') as out:
            t = time.perf_counter()
            try:
                code = subprocess.run([sys.executable, str(ROOT / script), *map(str, args)], cwd=ROOT, env=self.env, stdout=out,
                                      stderr=subprocess.STDOUT, timeout=LONGEST).returncode
            except subprocess.TimeoutExpired:                             # a step that hangs mustn't use up the month's minutes
                code = f'stopped after {LONGEST // 60} minutes'
            took = time.perf_counter() - t
        self.times.append((name, took))
        print(f'  {name:18} {took:6.0f}s' + ('' if code == 0 else f'   FAILED (exit {code})'), flush=True)
        if code:
            tail = '\n'.join(log.read_text(encoding='utf-8', errors='replace').splitlines()[-30:])
            raise RuntimeError(f'{script} failed (exit {code}). End of {log}:\n{tail}')

    def extras(self, todo, raw):
        """Rebuild the pages made from every ball, each on its own. Returns the ones that worked and a line for each that didn't."""
        self.env['CRICKET_RAW'] = str(raw)
        if todo:
            try:
                self(*BALLS)
            except RuntimeError as e:
                return [], [f'{", ".join(todo)} not rebuilt, so still on the old matches: {last_line(e)}']
        why, notes = {}, []
        for last in (False, True):
            stage = [x for x in todo if bool(EXTRAS[x].get('last')) == last]
            if stage:
                self.stage(stage, why, notes)
        return [x for x in todo if x not in why], [f'{x} not rebuilt, so still on the old matches: {why[x]}' for x in todo if x in why] + notes

    def stage(self, names, why, notes):
        """Every page's steps, `jobs` pages at a time, longest chain first; then the site once; then each page's tests. why: {page: what went wrong}, filled here."""
        old, before = {}, look()

        def back(name, error):
            x, why[name] = EXTRAS[name], last_line(error)
            for p in {q for w in x['writes'] for q in ROOT.glob(w)} - set(old.get(name, {})):
                p.unlink()
            for p, body in old.get(name, {}).items():
                p.write_bytes(body)
            shutil.rmtree(ROOT / x['scratch'], ignore_errors=True)         # some tests look here, and would set new tables against the old files

        def steps(name):
            x = EXTRAS[name]
            shutil.rmtree(ROOT / x['scratch'], ignore_errors=True)         # nothing left over from another day's matches
            (ROOT / x['scratch']).mkdir(parents=True)
            for step in x['steps']:
                self(*step.split()) if isinstance(step, str) else self.together(step)

        def lost(name):
            return next((f'it needs {n}, which was not rebuilt' for n in wants(name) if n in why), None)

        def behind(name):                                                  # how many pages wait in line for this one
            return max((1 + behind(n) for n in names if name in wants(n) + wants(n, 'after')), default=0)

        waiting, running, done = sorted(names, key=lambda n: -behind(n)), {}, set()
        with ThreadPoolExecutor(self.jobs) as pool:
            while waiting or running:
                for name in list(waiting):
                    if any(n in names and n not in done for n in wants(name) + wants(name, 'after')) or not lost(name) and len(running) >= self.jobs:
                        continue
                    waiting.remove(name)
                    old[name] = {p: p.read_bytes() for w in EXTRAS[name]['writes'] for p in sorted(ROOT.glob(w))}
                    if lost(name):
                        back(name, lost(name))
                        done.add(name)
                    else:
                        running[pool.submit(steps, name)] = name
                for job in wait(running, return_when=FIRST_COMPLETED).done if running else ():
                    name = running.pop(job)
                    done.add(name)
                    if isinstance(job.exception(), RuntimeError):
                        back(name, job.exception())
                    else:
                        job.result()
        stray = {p for p, v in look().items() if before.get(p) != v} - {p for n in names for w in EXTRAS[n]['writes'] for p in ROOT.glob(w)}
        if stray:                                                          # it would not go back if its page failed
            notes.append(f'A page\'s steps also wrote what EXTRAS doesn\'t list: {", ".join(sorted(p.name for p in stray))}')
        site = None
        if any(EXTRAS[n].get('page') and n not in why for n in names):
            try:
                self('build.py', *self.repo)
            except RuntimeError as e:
                site = e
        with ThreadPoolExecutor(self.jobs) as pool:
            tests = {n: pool.submit(self, EXTRAS[n]['tests']) for n in names if n not in why and not (site and EXTRAS[n].get('page'))}
        for name in names:                                                 # a page before those that need it
            if name not in why:
                wrong = lost(name) or (tests[name].exception() if name in tests else site)
                if wrong and not isinstance(wrong, (str, RuntimeError)):
                    raise wrong
                if wrong:
                    back(name, wrong)

    def notes(self):
        return [line.strip() for name, _ in self.times for line in
                (self.logs / f'{name}.log').read_text(encoding='utf-8', errors='replace').splitlines() if line.startswith('note:')]


def rebuild(todo, raw, scratch, run, jobs, extras=()):
    base, tests, wb = ROOT / 'data' / 'baselines', ROOT / 'data' / 'tests', ROOT / 'data' / 'white-ball'
    balls, inns = scratch / 'balls.parquet', scratch / 'inns.parquet'

    def do_tests():
        run('scripts/parse.py', raw / 'tests_json.zip', scratch)
        run('scripts/innings.py', scratch)
        run('scripts/alltime.py', base / 'test_batting_2019.csv', inns, tests)
        run('scripts/hist_tests.py', '--raw', raw)
        run('scripts/alltime_bowl2.py', base / 'test_bowling_50w.csv', balls, tests)   # reads hist_tests' careers
        run('scripts/xmodel.py', scratch)
        for f in ('x_batting', 'x_batting_years', 'x_bowling', 'x_bowling_years', 'x_phases', 'tests_matchlevel'):
            shutil.copyfile(scratch / f'{f}.json', tests / f'{f}.json')
        run('scripts/ridge_model.py', '--raw-dir', raw)
        run('scripts/tests_meta.py', raw / 'tests_json.zip')                           # joins xmodel's and ridge_model's files
        run('scripts/galaxy_data.py')                                                  # hist_tests' careers, for the galaxy page
        run('scripts/globe.py')                                                        # hist_tests' matches, by ground
        run('scripts/timeless.py')                                                     # hist_tests' scorecards, and ridge_model's roles
        run('scripts/museum.py')                                                       # hist_tests, with globe's grounds and galaxy_data's stars

    def do_white_ball():
        run('scripts/parse_wb.py', raw / 'ipl_json.zip', raw / 't20s_json.zip', raw / 'odis_json.zip', scratch)
        run('scripts/wb_model.py', scratch, wb)
        run('scripts/wb_wpa.py', '--raw', raw, '--no-check', '--export', wb, '--keep', scratch / 'ipl_wpa.pickle')           # adds WPA to wb_model's files
        run('scripts/wb_ridge_model.py', '--raw-dir', raw)
        run('scripts/wb_ipl_stints.py')
        run('scripts/ipl_value.py', '--raw', raw, '--json')
        run('scripts/hist_odi.py', '--raw', raw)                                       # calibrated on wb_ml_ODI.json

    def do_leagues():
        shutil.rmtree(scratch / 'leagues', ignore_errors=True)
        cache = '--cache-dir', scratch / 'leagues'                                     # all three read every league's archive
        run('scripts/t20_global_ridge.py', '--raw-dir', raw, '--workers', 2, '--export', *cache)   # checked against wb_ml_IPL.json
        run('scripts/draft_profiles.py', '--raw-dir', raw, '--model', scratch / 'draft.pickle', *cache)      # checked against t20_global.json
        run('scripts/ball_matches.py', '--raw-dir', raw, '--model', scratch / 'draft.pickle', *cache, *(('--wpa', scratch / 'ipl_wpa.pickle') if 'white-ball' in todo else ()))
        run('scripts/last_over.py')                                                    # ball_matches' matches

    def white_then_leagues():
        if 'white-ball' in todo:
            do_white_ball()
        if 'leagues' in todo:
            do_leagues()

    if {'tests', 'white-ball'} & set(todo):
        run('scripts/match_info.py', *(raw / MAIN[k] for k in ('Tests', 'IPL', 'T20Is', 'ODIs')), scratch / 'match_info.csv')
    chains = ([do_tests] if 'tests' in todo else []) + [white_then_leagues]
    with ThreadPoolExecutor(jobs) as pool:
        for done in [pool.submit(c) for c in chains]:
            done.result()
    made = run.extras(extras, raw)                                                     # after the groups: they read hist_tests' and hist_odi's files
    run('scripts/draft_ages.py')                                                       # birth years and first seasons, from all three
    run('scripts/number_pictures.py')                                                  # reads all three groups, for the home page
    return made


def make_facts(stock, now):
    """The numbers the pages print. Every count comes from an exported file; the dates are last days of play."""
    white = {'IPL': 'IPL', 'T20I': 'T20Is', 'ODI': 'ODIs'}
    facts = {'tests': dict(n=now['Tests'][0], last=stock['Tests']['last'], balls=stock['Tests']['balls'])}
    facts.update({k: dict(n=now[v][0], last=stock[v]['last']) for k, v in white.items()})
    facts['white_ball'] = dict(last=max(stock[v]['last'] for v in white.values()))
    facts['leagues'] = dict(n=now['IPL'][0] + sum(now[c][0] for c in LEAGUES), last=max(stock[c]['last'] for c in ('IPL', *LEAGUES)))
    facts['all'] = dict(last=max(s['last'] for s in stock.values()))
    facts['box_tests'] = dict(n=now['Tests (scorecards)'][0])
    facts['box_odis'] = dict(n=now['ODIs (scorecards)'][0])
    facts['alltime'] = dict(batters=now['All-time batters'][0], bowlers=now['All-time bowlers'][0])
    return facts


# ---- summary --------------------------------------------------------------------------------------------------------

def summary(stock, before, unlisted, known_unlisted, dropped, notes):
    lines, added = ['| | Matches | New | Last day of play |', '|---|---:|---:|---|'], 0
    for name, s in stock.items():
        new = s['n'] - before.get(name, (0,))[0]
        added += max(new, 0)
        lines.append(f'| {name} | {s["n"]:,} | {f"{new:+,}" if new else "0"} | {s["last"]} |')
    fresh = [(d, t, place) for d, t, place in sorted(stock['Tests']['matches']) if d > before.get('Tests', (0, ''))[1]]
    if fresh:
        lines += ['', 'New Tests: ' + '; '.join(f'{t}, {place} ({d})' for d, t, place in fresh) + '.']
    places = sorted({p for name in ('Tests', 'ODIs', 'T20Is') for d, _, p in stock[name]['matches']
                     if d > before.get(name, (0, ''))[1] and p not in CITY_COUNTRY})
    if places:
        lines += ['', 'New grounds missing from `scripts/venues.py` (shown as "Other", neutral): ' + ', '.join(places) + '.']
    new_ids = [pid for pid in unlisted if pid not in known_unlisted]
    if new_ids:
        new_ids.sort(key=lambda p: -sum(unlisted[p]['balls'].values()))
        major = [p for p in new_ids if set(unlisted[p]['balls']) & set(MAIN)]
        show = (major + [p for p in new_ids if p not in major])[:max(25, len(major))]
        lines += ['', f'{len(new_ids)} bowlers missing from `data/bowler_styles.csv` for the first time ({len(major)} in Tests, '
                  'internationals or the IPL). They are rated, but their bowling type counts as unknown until a row is added:', '']
        lines += [f'- {unlisted[p]["name"]} (`{p}`): ' + ', '.join(f'{k} {v} balls' for k, v in unlisted[p]['balls'].items()) for p in show]
        if len(new_ids) > len(show):
            lines.append(f'- and {len(new_ids) - len(show)} more, in domestic leagues only')
    else:
        lines += ['', f'No new bowlers missing from `data/bowler_styles.csv` ({len(unlisted)} known ones, in domestic leagues).']
    if dropped:
        lines += ['', f'{dropped} supplemental Afghanistan matches left out: Cricsheet has them now.']
    lines += [f'\n{n[:1].upper() + n[1:]}' for n in notes]
    return added, '\n'.join(lines) + '\n'


def publish_summary(work, title, body):
    text = f'{title}\n\n{body}'
    (work / 'summary.md').write_text(text, encoding='utf-8', newline='\n')      # the workflow's commit message
    print('\n' + text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write(f'## {title}\n\n{body}\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true', help='download and compare, print the plan, change nothing in the repo')
    ap.add_argument('--local', type=Path, metavar='DIR', help='use the ZIPs in DIR instead of downloading')
    ap.add_argument('--force', action='store_true', help='rebuild every group even if nothing changed')
    ap.add_argument('--allow-fewer', action='store_true', help='go on when an archive holds fewer matches than are published')
    ap.add_argument('--jobs', type=int, default=1, choices=(1, 2), help='steps at once. 2 needs about 6 GB free')
    ap.add_argument('--workdir', type=Path, default=ROOT / '.refresh')
    ap.add_argument('--repo', default=os.environ.get('GITHUB_REPOSITORY', 'CREATECHAOSS/cricket-adjusted'), help='owner/name for page links')
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)      # show progress as it happens, also in a log file
    t0 = time.perf_counter()
    work = a.workdir.resolve()
    raw, scratch = work / 'raw', work / 'scratch'
    for d in (raw / 'leagues', scratch):
        d.mkdir(parents=True, exist_ok=True)
    old = read_disk('data/refresh.json') or {}
    before = published(read_disk)

    if a.local:
        print(f'Using the ZIPs in {a.local}')
        for file in ARCHIVES.values():
            shutil.copy2(a.local / file, raw / file)
    else:
        fetched = []
        for name in ARCHIVES:
            if fetched:
                time.sleep(PAUSE)
            fetched.append(fetch(name, raw))
        print(f'Downloaded {sum(fetched)} of {len(ARCHIVES)} archives ({len(fetched) - sum(fetched)} already here) '
              f'in {time.perf_counter() - t0:.0f}s')

    t = time.perf_counter()
    sweep = faults.Sweep()
    stock, unlisted, dropped = take_stock(raw, sweep)
    sound = faults.words(sweep.new())                # it only says so: somebody else's slip mustn't stop the refresh
    print(f'Read {sum(s["n"] for s in stock.values()):,} matches in {time.perf_counter() - t:.0f}s')
    short = [f'{k}: {s["n"]:,} matches, {before[k][0]:,} published' for k, s in stock.items() if k in before and s['n'] < before[k][0]]
    if short and not a.allow_fewer:
        sys.exit('Stopped, nothing changed: archives with fewer matches than are published.\n  ' + '\n  '.join(short)
                 + '\nIf Cricsheet really withdrew them, run again with --allow-fewer.')

    hashes = {g: group_hash(g, stock) for g in GROUPS}
    todo = [g for g in GROUPS if a.force or hashes[g] != old.get('groups', {}).get(g)]
    was = old.get('extras', {})
    extra_hashes = {x: extra_hash(x, hashes) for x in EXTRAS}
    when, today = old.get('extras_on', {}), datetime.datetime.now(datetime.timezone.utc).date()
    due = due_extras(extra_hashes, was, when, today, a.force)
    known = set(old.get('unlisted_bowlers', []))
    print('Rebuild: ' + (', '.join(todo + due) or 'nothing, everything is up to date'))
    if a.dry_run or not todo + due:
        added, body = summary(stock, before, unlisted, known, dropped, [sound])
        publish_summary(work, f'Dry run: {added} new matches' if a.dry_run else 'No new matches', body)
        return

    backup = work / 'backup'
    keep = [p for ext in ('*.json', '*.svg') for p in (ROOT / 'data').rglob(ext)] + [ROOT / p for p in PAGES]
    for p in keep:
        (backup / p.relative_to(ROOT)).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, backup / p.relative_to(ROOT))
    run = Runner(work, [a.repo], a.jobs)
    try:
        good, failed = rebuild(todo, raw, scratch, run, a.jobs, due)
        (work / 'left.json').write_text(json.dumps([EXTRAS[x]['tests'] for x in due if x not in good]))      # verify_refresh.py passes these over
        now = published(read_disk)
        wrong = [f'{k}: {now[k][0]:,} exported, {s["n"]:,} in the archive' for k, s in stock.items() if now[k][0] != s['n']]
        if wrong:
            raise RuntimeError('Exported match counts disagree with the archives:\n  ' + '\n  '.join(wrong))
        manifest = dict(
            note='Written by scripts/refresh_all.py. facts: what the pages print. groups: hash of matches + scripts + baselines.',
            facts=make_facts(stock, now), groups=hashes,
            extras={x: extra_hashes[x] if x in good or x not in due else was.get(x, '') for x in EXTRAS},      # one that failed is tried again next time
            extras_on={**{x: d for x, d in when.items() if x in EXTRAS}, **{x: str(today) for x in good if 'every' in EXTRAS[x]}},
            archives={k: dict(matches=s['n'], last=s['last'], content=s['hash']) for k, s in stock.items()},
            unlisted_bowlers=sorted(unlisted))
        MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
        run('build.py', a.repo)
    except BaseException:
        for p in keep:
            shutil.copy2(backup / p.relative_to(ROOT), p)
        if not old:
            MANIFEST.unlink(missing_ok=True)
        print('Failed: data files and pages put back as they were.', file=sys.stderr)
        raise
    added, body = summary(stock, before, unlisted, known, dropped, [sound] + run.notes() + failed)
    through = manifest['facts']['all']['last']
    publish_summary(work, f'Data refresh: {added} new matches, through {through}' if added else f'Data refresh: rebuilt, through {through}', body)
    print(f'Total {(time.perf_counter() - t0) / 60:.1f} min. Next: python scripts/verify_refresh.py')


if __name__ == '__main__':
    main()
