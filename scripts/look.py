"""Opens the site in Chromium, uses it a little and saves pictures: what a reader sees on a computer and on a phone.

    python scripts/look.py --out .refresh/look [--device phone] [--only home,globe]

Runs on GitHub when asked (.github/workflows/check-pages.yml, by hand), which keeps the pictures for three days. There 3D is drawn
without a graphics card, so the pictures are right but the speed says nothing about a real device. Fails on a script error, a file
that doesn't load, a page wider than its screen, or a step that can't be done.
"""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refresh_all import ROOT  # noqa: E402
from verify_refresh import Quiet  # noqa: E402

DEVICES = {
    'computer': dict(viewport=dict(width=1280, height=800)),
    'phone': dict(viewport=dict(width=390, height=780), is_mobile=True, has_touch=True, device_scale_factor=2),
}
CLIPPED = "[...document.querySelectorAll('.df-fit, .df-pool table, .df-years table')].filter((t) => t.offsetWidth > t.parentElement.clientWidth + 1).map((t) => t.querySelector('th').textContent + ' ' + t.className)"
WIDE = 'document.documentElement.scrollWidth - document.documentElement.clientWidth'
TALL = 7000                                 # Chromium repeats a picture from the top after 16,384 dots, so longer pages are saved in parts
# Tables that keep the name in place (assets/phone-tables.js) and hide the column they are sorted by.
UNSEEN = '''[...document.querySelectorAll('.tc-table th[aria-sort]')].filter((th) => {
  const t = th.closest('table'), w = (t.closest('.tc-wrap') || t.parentElement).getBoundingClientRect(), r = th.getBoundingClientRect();
  return /pin-/.test(t.className) && w.width && r.width && (r.right > w.right + 1 || r.left < w.left - 1);
}).map((th) => th.textContent.trim())'''
# Search boxes too narrow to show what they are for.
NARROW = '''[...document.querySelectorAll('input[type=search], input[type=text], input:not([type])')].filter((i) => { const w = i.getBoundingClientRect().width; return w > 1 && w < 110; })
  .map((i) => i.placeholder || i.getAttribute('aria-label') || i.name)'''


def press(page, name, wait=0):
    page.get_by_role('button', name=name).first.click()
    page.wait_for_timeout(wait * 1000)


def home(page, shot):
    shot('top')
    page.locator('#site-q').fill('kohli v anderson')
    page.get_by_text('Virat Kohli facing James Anderson').wait_for()
    shot('find')
    page.locator('#site-q').fill('')
    menus = page.locator('.nav-more')
    for i in range(menus.count()):
        menus.nth(i).locator('summary').click()         # opening one shuts the last
        assert page.locator('.nav-more[open]').count() == 1
        box, size = menus.nth(i).locator('> div').bounding_box(), page.viewport_size
        assert box['x'] >= 0 and box['x'] + box['width'] <= size['width'] and box['y'] + box['height'] <= size['height'], f'menu {i + 1} runs off the screen: {box}'
        shot(f'menu{i + 1}')
    page.keyboard.press('Escape')
    assert page.locator('.nav-more[open]').count() == 0
    page.evaluate(SCROLL)                   # pictures load as they come near the screen
    page.wait_for_timeout(1500)
    shot('all', full_page=True)
    press(page, 'Watch a last ball in 3D')
    page.locator('#hero canvas').wait_for(timeout=60_000)
    for i in range(4):
        page.wait_for_timeout(3000)
        shot(f'ball{i}')
    page.reload()                                            # the box makes way for a ball in 3D
    page.locator('#site-q').fill('rain')                     # from page to page by the box alone
    page.keyboard.press('Enter')
    page.wait_for_url('**/rain/')
    page.locator('#site-q').fill('draws')
    page.locator('#site-hits li').first.wait_for()
    shot('bar')
    page.keyboard.press('Enter')
    page.wait_for_url('**/long-game/')
    page.locator('.sisters a', has_text='Echoes').click()
    page.wait_for_url('**/echoes/')
    page.locator('#site-q').fill('most ducks in tests?')
    page.locator('#site-hits li').first.click()
    page.wait_for_url('**/ask/#*')


def poster(page, shot, what, name='Make a poster'):
    press(page, name)
    page.locator('.po img').wait_for()
    page.wait_for_timeout(500)
    page.locator('.po').scroll_into_view_if_needed()
    shot(what)


def play_out(page):
    """The Draft: from anywhere in a season to its last page."""
    for _ in range(12):
        if page.locator('.df-front').count():
            break
        for name in ('Skip to the end', 'Skip to', 'Simulate it', 'Play this round', 'Keep my squad'):
            b = page.get_by_role('button', name=name)
            if b.count() and b.first.is_enabled():
                b.first.click()
                page.wait_for_timeout(800)
                break
    page.locator('.df-front').wait_for()
    page.wait_for_timeout(2500)             # the race draws itself


def reload(page):
    """It takes a tenth of a second. When 3D sends its frames faster than they can be drawn, the reload waits for all of them (see pacer() in
    assets/stadium.mjs). That is a fault in the page, so there is no second go."""
    page.reload(timeout=10_000)


def draft(page, shot):
    shot('start', full_page=True)
    press(page, 'Start the draft', 1)
    shot('pick')
    page.goto(page.url.split('#')[0] + '#auction')
    reload(page)
    press(page, 'Open the auction', 1)
    shot('auction')
    page.wait_for_timeout(2500)
    page.locator('.df-raise').click()
    shot('bid')
    page.wait_for_timeout(5000)
    shot('auction-later', full_page=True)
    press(page, 'Buy the rest for me', 2)
    shot('season', full_page=True)
    press(page, 'Play it ball by ball', 1)
    shot('toss')
    reload(page)
    press(page, 'Carry on with your season', 2)
    play_out(page)
    shot('season-end', full_page=True)
    page.evaluate('''() => {                // the same season, had the final gone the reader's way
      const v = JSON.parse(localStorage.getItem('draft-season')), c = v.owner ? v : Object.values(v).find((x) => x && x.owner), f = c.season.finals[3];
      window.name = JSON.stringify(v);
      if (f.a) f.h = 0; else f.a = 0;
      f.won = 0;
      localStorage.setItem('draft-season', JSON.stringify(v));
    }''')
    reload(page)
    press(page, 'Carry on with your season', 1)
    page.locator('.cup3d canvas').wait_for()
    page.locator('.cup3d').scroll_into_view_if_needed()
    for i in range(4):                      # the lift, then the cup by itself. Without a graphics card it runs slowly
        page.wait_for_timeout(5000)
        shot(f'champions{i}')
    shot('champions-page', full_page=True)  # a tall page with the cup still turning, and then a reload: this once took 19 seconds
    reload(page)
    page.evaluate("localStorage.setItem('draft-season', window.name)")
    page.evaluate('''() => {
      const v = JSON.parse(localStorage.getItem('draft-season')), c = v.owner ? v : Object.values(v).find((x) => x && x.owner);
      Object.assign(c.owner, {trust: 0, terms: 2, sacked: true});
      localStorage.setItem('draft-season', JSON.stringify(v));
    }''')
    reload(page)
    press(page, 'Carry on with your season', 1)
    page.locator('.df-jobs').scroll_into_view_if_needed()
    shot('sacked')
    page.evaluate("localStorage.setItem('draft-season', window.name)")
    reload(page)
    press(page, 'Carry on with your season', 1)
    for year in (2, 3):
        press(page, 'Take charge of' if page.locator('.df-jobs').count() else 'Next season', 1)      # the seasons are played at random, and a bad one gets him sacked
        for _ in range(5):                  # two trips each to the first two, one to the third
            press(page, 'Scout ')
        if year == 2:
            shot('new-blood', full_page=True)
        press(page, 'Go to the auction', 1)
        if year == 2:
            press(page, 'Stop the clock', 1)
            press(page, 'Skip to my next marked', 1)
            page.locator('.df-gavel').scroll_into_view_if_needed()
            shot('youngster', full_page=True)
        press(page, 'Buy the rest for me', 2)
        play_out(page)
    shot('third-season', full_page=True)
    page.goto(page.url.split('#')[0] + '#ipl')
    reload(page)
    page.get_by_text('Royal Challengers Bengaluru').first.click()
    shot('ipl-clubs', full_page=True)
    press(page, 'Start the season', 1)
    press(page, 'Skip to half-way', 2)
    shot('ipl', full_page=True)


def replay(page, shot):
    page.locator('.co-game').first.wait_for()
    shot('list')
    page.locator('.co-game').first.click()
    page.wait_for_timeout(1500)
    press(page, 'Watch it in 3D')
    page.locator('.st canvas').wait_for(timeout=60_000)
    for i in range(3):
        page.wait_for_timeout(2500)
        shot(f'ball{i}')


def eternal(page, shot):
    page.locator('.ec-tie').first.wait_for()
    shot('draw', full_page=True)
    press(page, 'Play the round of 32', 1)
    shot('round')
    press(page, 'Play to the end', 1)
    shot('winner')
    press(page, 'Play another cup', 1)
    press(page, 'Predict every match', 1)
    press(page, 'Fill it with favourites', 1)
    shot('bracket')
    page.locator('.ec-list summary').first.click()
    page.locator('#ec-chances').scroll_into_view_if_needed()
    shot('chances')


def timeless(page, shot):
    page.get_by_text('times in 100').first.wait_for()
    page.wait_for_timeout(6000)
    shot('sides')
    shot('all', full_page=True)
    poster(page, shot, 'poster')
    page.locator('.tt-swap').first.click()
    page.locator('.tt-find input').fill('tendulkar')
    page.locator('.tt-find button').first.click()
    page.wait_for_timeout(3000)
    press(page, 'Play one Test', 1)
    press(page, 'Next wicket', 1)
    shot('match')
    press(page, 'To the end', 2)
    shot('result', full_page=True)
    press(page, 'Watch the last wickets in 3D')
    page.locator('.st canvas').wait_for(timeout=60_000)
    page.wait_for_timeout(3000)
    shot('ball')
    press(page, 'Back to the elevens', 1)
    press(page, 'Enter the Timeless Cup', 5)
    shot('cup')
    for step in ('Play the round of sixteen', 'Play the quarter-finals', 'Play the semi-finals', 'Play the final'):
        press(page, step, 1)
    page.locator('.cup3d canvas').wait_for(timeout=60_000)
    page.wait_for_timeout(15_000)
    shot('cup-won', full_page=True)
    poster(page, shot, 'cup-poster')


# Hits the ball, or lets go of it, when the marker on the bar is this far along; 78 is the right moment with the bat and 86 with the ball.
SWING = """(spot) => new Promise((ok) => {
  const mark = document.querySelector('.lo-mark'), go = document.querySelector('.lo-go'), began = performance.now(), ask = go.textContent;
  const look = () => {
    if (go.textContent !== ask) return ok('decided: ' + go.textContent);
    if (parseFloat(mark.style.left) >= spot) { go.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, cancelable: true})); return ok('swung'); }
    if (performance.now() - began > 40000) return ok('never came');
    requestAnimationFrame(look);
  };
  look();
})"""


def last_over(page, shot):
    page.locator('.lo-pick').first.wait_for()
    shot('list', full_page=True)
    page.locator('#lo-q').fill('dhoni 2010')
    page.locator('.lo-picks').last.locator('.lo-pick').first.wait_for()
    shot('found')
    for way, where in (('3d', '?m=981005&s=20'), ('flat', '?m=1359487&s=3&r=12'), ('day', '?day')):
        if way == 'flat':
            page.evaluate("localStorage.setItem('last-over', JSON.stringify({flat: true}))")
        page.goto(page.url.split('?')[0] + where)
        go = page.locator('.lo-go:enabled')
        go.wait_for(timeout=90_000)
        if way == '3d' and not page.locator('.lo-field canvas').count():
            raise AssertionError('the 3D ground did not open')
        page.wait_for_timeout(1500)                                    # the first picture of the ground takes a moment here
        shot(f'{way}-ready')
        for ball in range(12):
            for name in ('Leg' if ball % 2 else 'Off', 'In the air' if ball % 3 else 'Along the ground'):
                page.locator('.lo-shots').get_by_role('button', name=name, exact=True).click()
            go.click()
            said = page.evaluate(SWING, 76 if ball % 4 else 70)
            if said == 'never came':
                raise AssertionError('the ball never came')
            page.wait_for_timeout(250)
            shot(f'{way}-hit{ball}')
            page.locator('.lo-go:enabled, .lo-end').first.wait_for(timeout=90_000)
            if ball < 3:
                shot(f'{way}-after{ball}')
            if page.locator('.lo-end').count():
                break
        page.wait_for_timeout(1500)
        shot(f'{way}-end', full_page=True)
    press(page, 'Back')
    page.locator('.lo-pick').first.wait_for()
    shot('list-after', full_page=True)


def last_over_bowl(page, shot):
    page.locator('.lo-pick').first.wait_for()
    shot('list', full_page=True)
    for way, where in (('3d', '?bowl&m=981005&s=20'), ('flat', '?bowl&m=1359487&s=3&r=12')):
        if way == 'flat':
            page.evaluate("localStorage.setItem('last-over', JSON.stringify({flat: true}))")
        page.goto(page.url.split('?')[0] + where)
        go = page.locator('.lo-go:enabled')
        go.wait_for(timeout=90_000)
        if way == '3d' and not page.locator('.lo-field canvas').count():
            raise AssertionError('the 3D ground did not open')
        page.wait_for_timeout(1500)
        shot(f'{way}-ready')
        for ball in range(12):
            for title, n in (('Ball', ball % 4), ('Line', ball % 3), ('Field', ball % 3)):
                page.locator(f'.lo-shots [aria-label="{title}"] button').nth(n).click()
            go.click()
            if ball == 0:
                page.wait_for_timeout(700)
                shot(f'{way}-run-up')
            said = page.evaluate(SWING, 86 if ball % 4 else 70)
            if said == 'never came':
                raise AssertionError('the run-up never ended')
            page.wait_for_timeout(700)
            shot(f'{way}-ball{ball}')
            page.locator('.lo-go:enabled, .lo-end').first.wait_for(timeout=90_000)
            if ball < 3:
                shot(f'{way}-after{ball}')
            if page.locator('.lo-end').count():
                break
        page.wait_for_timeout(1500)
        shot(f'{way}-end', full_page=True)
    press(page, 'All the chases')
    page.locator('.lo-pick').first.wait_for()
    shot('list-after', full_page=True)


def skyline(page, shot):
    page.wait_for_timeout(9000)
    shot('city')
    page.locator('#sk-play').click()
    page.wait_for_timeout(6000)
    shot('play')
    shot('all', full_page=True)


def galaxy(page, shot):
    page.wait_for_timeout(4000)
    shot('all')
    page.locator('#gx-q').fill('bradman')
    page.keyboard.press('Enter')
    page.wait_for_timeout(6000)
    shot('bradman')


def globe(page, shot):
    page.wait_for_timeout(5000)
    shot('globe')
    page.locator('#gl-q').fill('lord')
    page.keyboard.press('Enter')
    page.wait_for_timeout(5000)
    shot('lords')
    shot('page', full_page=True)


def museum(page, shot):
    state = lambda what, wait=90_000: page.wait_for_function(f'(() => {{ const s = window.MUSEUM && MUSEUM.state(); return s && ({what}); }})()', timeout=wait)

    def see(where, name, bare=False):
        frames = page.evaluate('MUSEUM.state().frames')
        page.evaluate('(to) => MUSEUM.jump(to)', where)
        state(f's.frames > {frames} && !s.moving')
        page.locator('#mu-app').evaluate('(e) => e.scrollIntoView()')
        page.wait_for_timeout(1500 if bare else 200)
        shot(name, **(dict(clip=page.locator('#mu-canvas').bounding_box()) if bare else {}))
    state('s.ready', 180_000)
    shot('door')
    page.locator('#mu-on').click()                                     # one real walk; the rest are jumps, as every step is slow here
    state('s.at === "1877" && !s.moving', 180_000)
    shot('walked-in')
    rooms = page.evaluate("fetch(MUSEUM_DATA.museum).then((r) => r.json()).then((m) => m.rooms.map((r) => r.id))")
    kinds = ['bat', 'scales', 'floor', 'batter', 'bowler', 'tower', 'balls', 'stars', 'studs', 'board']
    for n, room in enumerate(rooms):
        see(room, f'room{n + 1}')
        see(f'{room}-own', f'room{n + 1}-own')
        for kind in kinds[n::len(rooms)]:
            see(f'{room}-{kind}', f'room{n + 1}-{kind}')
    see('gap-1914', 'gap')
    see('hall', 'hall')
    see('hall-batting-average', 'hall-column')
    if page.viewport_size['width'] > 900:                              # the home page's picture is cut from one of these
        page.set_viewport_size(dict(width=1280, height=980))
        page.add_style_tag(content='.mu-when, .mu-tags { visibility: hidden }')
        for where in ('1877', '1920', '1996'):
            see(where, f'picture{where}', bare=True)
        page.set_viewport_size(DEVICES['computer']['viewport'])
    page.locator('.mu-room summary').first.click()
    shot('page', full_page=True)


SCROLL = '''async () => {
  for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * .8) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); }
  scrollTo(0, 0);
}'''


def plain(page, shot):
    page.wait_for_timeout(1500)
    shot('top')
    tabs = page.locator('.tc-tab[data-tab]')
    names = [tabs.nth(i).get_attribute('data-tab') for i in range(tabs.count())]
    for name in names or ['']:
        if name:
            page.locator(f'.tc-tab[data-tab="{name}"]').click()
        page.evaluate(SCROLL)               # charts are drawn as they come near the screen
        page.wait_for_timeout(1500)
        shot(name or 'all', full_page=True)


def degrees(page, shot):
    page.locator('.dg-switch').wait_for()
    shot('any', full_page=True)
    page.locator('.dg-switch input').check()
    page.locator('.dg-pick input').first.fill('tendul')
    page.wait_for_timeout(300)
    shot('typing')
    page.locator('.dg-list li').first.click()
    shot('opponents')
    page.locator('#dg-today').click()
    page.locator('.dg-pick input').fill('kohli')
    page.locator('.dg-list li').first.click()
    shot('puzzle')
    for _ in range(9):
        if page.locator('.dg-end').count():
            break
        page.get_by_role('button', name='Give me the next man').click()
    shot('end', full_page=True)


def higher(page, shot):
    page.locator('.hl-card').first.wait_for()
    shot('ask')
    for i in range(10):
        page.locator('.hl-card').first.click()
        page.wait_for_timeout(500)
        if i == 0:
            shot('answer', full_page=True)
        page.locator('.hl-after button').click()
        if page.locator('.hl-end').count():
            break
    shot('end', full_page=True)
    page.locator('#hl-endless').click()
    page.locator('.hl-card').first.wait_for()
    page.locator('.hl-card').last.click()
    page.wait_for_timeout(500)
    shot('endless')


def mystery(page, shot):
    page.locator('#my-name').wait_for()
    for name in ('tendulkar', 'warne', 'ian botham', 'bradman', 'root'):
        if page.locator('#my-name').count():
            page.locator('#my-name').fill(name)
            page.locator('.my-list button').first.click()
            page.wait_for_timeout(1500)
    if page.get_by_text('Give me a hint').count():
        press(page, 'Give me a hint', 1)
    shot('guesses', full_page=True)
    for name in ('hadlee', 'kallis', 'akram', 'gavaskar'):
        if page.locator('#my-name').count():
            page.locator('#my-name').fill(name)
            page.locator('.my-list button').first.click()
    page.wait_for_timeout(1500)
    shot('end', full_page=True)


def selectors(page, shot):
    page.locator('#sl-man circle').first.wait_for()
    page.locator('.sl-sides li').first.wait_for()
    shot('all', full_page=True)
    page.get_by_role('button', name='ODIs', exact=True).click()
    page.locator('#sl-find').fill('samson')
    page.locator('#sl-hits button').first.wait_for()
    page.locator('#sl-find').scroll_into_view_if_needed()
    shot('search')
    page.locator('#sl-hits button').first.click()
    page.locator('#sl-man').get_by_text('SV Samson').wait_for()
    page.get_by_label('Tournament').select_option('World Cup 2019')
    page.locator('.sl-cup').get_by_text('World Cup final 2019').wait_for()
    page.locator('#sl-choose').scroll_into_view_if_needed()
    shot('world-cup')
    page.get_by_role('button', name='Tests', exact=True).click()
    page.locator('#sl-choose select').first.select_option('England')
    page.locator('#sl-match h3').get_by_text('England v').wait_for()
    page.locator('details.tc-card summary').click()
    shot('tests', full_page=True)


def wins(page, shot):
    page.locator('#wn-rows button').first.wait_for()
    shot('tests', full_page=True)
    press(page, 'All three')
    page.get_by_role('button', name='Best 5 years').click()
    page.locator('#wn-rows button').first.click()
    page.wait_for_timeout(900)
    shot('without')
    press(page, 'T20Is')
    shot('t20is', full_page=True)


def grounds(page, shot):
    page.locator('#gr-rows button').first.wait_for()
    page.wait_for_timeout(400)
    shot('t20', full_page=True)
    page.locator('#gr-other').select_option('dubai')
    page.get_by_role('button', name='Scoring speed').click()
    page.locator('#ground').scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    shot('against')
    press(page, 'Tests')
    page.get_by_role('button', name='Bat first and win').click()
    page.wait_for_timeout(300)
    shot('tests', full_page=True)


def world_cup(page, shot):
    page.locator('#wc-rows .wc-bar').first.wait_for()
    page.get_by_role('button', name='Play the World Cup').click()
    page.get_by_role('button', name='Make the change').click()
    page.locator('#wc-moved table').wait_for(timeout=60000)
    page.wait_for_timeout(200)
    shot('2027', full_page=True)
    page.locator('#wc-which').select_option('1999')
    page.get_by_role('button', name='Play 1999 again').click()
    page.get_by_role('button', name='1983', exact=True).click()
    page.wait_for_timeout(200)
    shot('past', full_page=True)


def player(page, shot):
    page.locator('.pf-fact').first.wait_for()
    page.locator('#pf-story svg').wait_for()
    page.wait_for_timeout(400)
    shot('kohli', full_page=True)
    page.locator('#pf-q').fill('bradman')
    page.locator('#pf-hits [data-i]').first.wait_for()
    shot('find')
    page.locator('#pf-q').press('Enter')
    page.get_by_role('heading', name='Donald Bradman').wait_for()
    shot('bradman', full_page=True)
    page.locator('#pf-q2').fill('joe root')
    page.locator('#pf-hits2 [data-i]').first.wait_for()
    page.locator('#pf-q2').press('Enter')
    page.locator('.pf-two').first.wait_for()
    shot('two', full_page=True)
    page.goto(page.url.split('#')[0] + '#virat-kohli+joe-root')
    page.get_by_role('heading', name='Virat Kohli and Joe Root').wait_for()
    shot('kohli-root', full_page=True)
    page.goto(page.url.split('#')[0] + '#jg-bethell')
    page.get_by_role('heading', name='JG Bethell').wait_for()
    shot('bethell', full_page=True)


def scout(page, shot):
    page.locator('#sc-today [data-m]').first.wait_for()
    page.wait_for_timeout(400)
    shot('rahul', full_page=True)
    page.get_by_role('button', name='Age not on file').click()
    page.locator('#sc-q').fill('bethell')
    page.locator('#sc-hits [data-i]').first.wait_for()
    page.locator('#sc-q').press('Enter')
    page.wait_for_timeout(400)
    shot('bethell', full_page=True)


def twins(page, shot):
    page.locator('#tw-lists [data-t]').first.wait_for()
    page.locator('#tw-next td').first.wait_for()
    page.wait_for_timeout(400)
    shot('tests', full_page=True)
    page.locator('#tw-lists [data-k="ball"]').first.click()
    page.wait_for_timeout(200)
    shot('balls')
    press(page, 'ODIs')
    press(page, 'Bowling')
    page.locator('#tw-q').fill('mcgrath')
    page.locator('#tw-hits [data-i]').first.wait_for()
    page.locator('#tw-q').press('Enter')
    page.wait_for_timeout(400)
    shot('mcgrath', full_page=True)


def sides(page, shot):
    page.locator('#gs-best button').first.wait_for()
    shot('odis', full_page=True)
    page.get_by_role('button', name='Reigns').click()
    page.get_by_role('button', name='Most surprising').click()
    page.locator('#gs-chart svg').hover()
    page.wait_for_timeout(400)
    shot('hover')
    press(page, 'T20 leagues')
    page.wait_for_timeout(400)
    shot('leagues', full_page=True)


def rain(page, shot):
    page.locator('.rr-rules').wait_for()
    shot('top')
    page.get_by_role('button', name='Kolkata cut short, 2011').click()
    page.locator('#rr-more').click()
    page.wait_for_timeout(300)
    shot('second-break')
    page.get_by_role('button', name='India’s tie in Napier, 2022').click()
    page.wait_for_timeout(300)
    shot('all', full_page=True)


def arms_race(page, shot):
    page.locator('#ar-grid svg').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#ar-measure button').nth(5).click()
    page.wait_for_timeout(200)
    shot('totals')
    page.locator('#ar-style button').nth(1).click()
    page.locator('#ar-q').fill('gayle')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    page.wait_for_timeout(200)
    page.locator('#ar-man').scroll_into_view_if_needed()
    shot('man')


def selection(page, shot):
    page.locator('#sr-in button').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#sr-in button').nth(4).click()
    page.wait_for_timeout(300)
    shot('dropped')
    page.locator('#sr-out button').last.click()
    page.wait_for_timeout(300)
    page.locator('#sr-in').scroll_into_view_if_needed()
    shot('added')
    page.locator('#sr-comp button').nth(1).click()
    page.wait_for_timeout(300)
    shot('trophy')


def captains_call(page, shot):
    page.locator('#cc-choose button').first.wait_for()
    page.locator('#cc-cost button').first.wait_for()
    shot('top')
    page.locator('#cc-choose button').nth(1).click()
    page.wait_for_timeout(300)
    shot('answer')
    shot('all', full_page=True)
    page.locator('#cc-q').fill('clarke')
    page.wait_for_timeout(200)
    shot('search')
    page.keyboard.press('Enter')
    page.wait_for_timeout(500)
    shot('call')


def getting_in(page, shot):
    page.locator('#gi-man').wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#gi-q').fill('narine')
    page.wait_for_timeout(200)
    shot('search')
    page.keyboard.press('Enter')
    page.locator('#gi-over').fill('6')
    press(page, '6 and 7')
    page.wait_for_timeout(300)
    shot('narine', full_page=True)


def records(page, shot):
    page.locator('#records-app[data-ready]').wait_for()
    shot('top')
    shot('all', full_page=True)
    tab = lambda name: page.locator('#rb-formats button', has_text=name).first.click()
    for name in ('ODIs', 'T20Is', 'IPL'):
        tab(name)
        page.locator('#all').scroll_into_view_if_needed()
        shot(name.lower())
    tab('Tests')
    press(page, 'Likeliest to fall first')
    page.locator('#rb-list button').first.click()
    page.wait_for_timeout(900)
    shot('one')
    press(page, 'Replay history')
    page.locator('#rb-again').scroll_into_view_if_needed()
    shot('replay')


def long_game(page, shot):
    page.locator('.lg-stars li').first.wait_for()
    page.locator('.lg-seg button').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    for name in ('Escapes', 'Biggest spells', 'Players', 'Wildest rides'):
        press(page, name)
        page.locator('#lists').scroll_into_view_if_needed()
        shot(name.lower().replace(' ', '-'))
    press(page, 'Escapes')
    page.locator('.lg-list button').first.click()
    page.wait_for_timeout(1200)
    shot('escape')
    page.locator('#lg-q').fill('india australia 2020')
    page.wait_for_timeout(300)
    shot('found')
    page.locator('#lg-found button').first.click()
    page.wait_for_timeout(1200)
    shot('picked')
    page.get_by_role('button', name='Bat out the last day').click()
    page.locator('#try').scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    shot('try')


def one_cricket(page, shot):
    page.locator('#oc-body').wait_for()
    page.wait_for_timeout(1000)
    shot('top')
    shot('all', full_page=True)
    page.locator('#oc-q').fill('narine')
    page.keyboard.press('Enter')
    press(page, 'By part of the innings')
    page.locator('#oc-comp').select_option(label='IPL')
    page.wait_for_timeout(500)
    shot('narine', full_page=True)


def myths(page, shot):
    page.locator('.ml-card').first.wait_for()
    shot('all', full_page=True)
    page.locator('#guess').scroll_into_view_if_needed()
    for i in range(10):
        page.locator('#guess .ml-votes button').nth(i % 3).click()
        if i < 2:
            page.locator('#guess').scroll_into_view_if_needed()
            page.locator('#guess').screenshot(path=shot.path(f'guess{i}'), type='jpeg', quality=80, scale='css')
        press(page, 'Next saying' if i < 9 else 'See your score')
    page.locator('#guess').scroll_into_view_if_needed()
    shot('score')
    page.locator('.ml-chips [data-v="backwards"]').click()
    page.locator('#wall').scroll_into_view_if_needed()
    shot('wall')
    for what in ('second new ball', 'dot balls', 'bunny', 'review with', 'eighty', 'just click'):
        if page.locator('.ml-chips [aria-pressed="true"]').count():
            page.locator('.ml-chips [aria-pressed="true"]').click()
        page.locator('.ml-tools input').fill(what)
        page.locator('.ml-card').first.click()
        page.locator('.ml-dialog[open]').wait_for()
        shot(what.replace(' ', '-'))
        page.locator('.ml-dialog').evaluate('(d) => { d.scrollTop = 520; }')
        shot(what.replace(' ', '-') + '-down')
        press(page, 'Close')


def careers(page, shot):
    page.locator('#cf-extra').wait_for()
    page.wait_for_timeout(1000)
    shot('top')
    shot('all', full_page=True)
    page.locator('#cf-format button').nth(1).click()
    page.wait_for_timeout(800)
    page.locator('#cf-q').fill('gill')
    page.keyboard.press('Enter')
    page.locator('#cf-when button').nth(1).click()
    page.wait_for_timeout(500)
    shot('gill', full_page=True)
    page.locator('.more-him a', has_text='Matches he won').click()          # follow him to another page, and on to a third
    page.locator('.wn-name', has_text='Shubman Gill').wait_for()
    page.locator('.more-him').scroll_into_view_if_needed()
    page.wait_for_timeout(800)
    shot('gill-wins')
    page.locator('.more-him a', has_text='His Tests').click()
    page.locator('.viz-spotlight-name', has_text='Shubman Gill').wait_for()
    page.locator('.more-him').scroll_into_view_if_needed()
    shot('gill-tests')


def stat_machine(page, shot):
    page.locator('.sm-row').first.wait_for()
    page.locator('#sm-map canvas').wait_for()
    shot('all', full_page=True)
    page.get_by_role('button', name='Tests', exact=True).click()
    page.locator('#sm-find').fill('pant')
    page.locator('#sm-hits button').first.wait_for()
    page.locator('#sm-find').scroll_into_view_if_needed()
    shot('search')
    page.locator('#sm-hits button').first.click()
    page.locator('#sm-man').get_by_text('RR Pant').wait_for()
    page.locator('#sm-h-man').scroll_into_view_if_needed()
    shot('pant')
    page.get_by_role('button', name='Bowlers', exact=True).click()
    page.locator('#sm-man').get_by_text('Test bowlers', exact=False).wait_for()
    page.locator('#sm-map canvas').scroll_into_view_if_needed()
    box = page.locator('#sm-map canvas').bounding_box()
    page.mouse.move(box['x'] + box['width'] * .45, box['y'] + box['height'] - 12)
    shot('map')
    page.locator('details.tc-card summary').click()
    shot('bowlers', full_page=True)



def greatest_matches(page, shot):
    page.locator('#gm-cursor').wait_for(state='attached')
    page.wait_for_timeout(500)
    shot('top')
    shot('all', full_page=True)
    page.locator('#gm-event').select_option(label='World Cup 2011')
    page.locator('#gm-sort button').nth(1).click()
    page.locator('#gm-lists').scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    shot('worldcup')
    page.goto(page.url.split('?')[0] + '?m=TEST-1336043')
    page.locator('#gm-cursor').wait_for(state='attached')
    page.locator('#gm-big button').first.click()
    page.wait_for_timeout(300)
    shot('test')
    page.locator('#gm-ball-list button').first.click()
    page.wait_for_timeout(1200)
    shot('ball')
    page.locator('#gm-trial button').nth(2).click()
    page.locator('#gm-nerve').scroll_into_view_if_needed()
    shot('nerve')


def collapse(page, shot):
    page.locator('#co-chart svg').wait_for()
    page.locator('#co-sides svg').wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#co-which').select_option(index=20)
    page.locator('#co-ball').fill('40')
    page.locator('#co-watch').scroll_into_view_if_needed()
    shot('odi')
    page.locator('#co-side').select_option('Pakistan')
    page.locator('#co-side').scroll_into_view_if_needed()
    shot('pakistan')
def one_fifty(page, shot):
    page.locator('#of-svg .dec').first.wait_for()
    page.locator('#of-year').fill('1989')
    page.wait_for_timeout(300)
    assert '1989' not in page.url, page.url
    shot('top')
    for d in (1880, 1910, 1960, 2000):
        page.evaluate("d => window.scrollTo(0, document.getElementById('d' + d).getBoundingClientRect().top + scrollY - (innerWidth < 861 ? 330 : 90))", d)
        page.wait_for_timeout(900)
        shot(str(d))
    page.locator('.know summary').click()
    page.locator('.of-next').scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    shot('end')
    shot('all', full_page=True)


def reach(page, shot):
    page.locator('#wr-list li').first.wait_for()
    shot('all', full_page=True)
    page.locator('#wr-side').select_option('India')
    shot('india', full_page=True)


def race(page, shot):
    page.locator('#rc-top tr').first.wait_for()
    page.wait_for_timeout(400)
    shot('all', full_page=True)
    page.locator('#rc-fights button', has_text='Warne').click()
    page.wait_for_timeout(600)
    page.locator('#rc-back').click()
    shot('murali-warne')
    page.goto(page.url.split('?')[0] + '?list=TEST-runs&by=age&men=joe-root,steven-smith,virat-kohli,kane-williamson,sachin-tendulkar,donald-bradman')
    page.locator('#rc-top tr').first.wait_for()
    page.locator('#rc-play').click()
    page.wait_for_timeout(9000)
    page.locator('#rc-play').click()
    shot('six-by-age', full_page=True)


def belt(page, shot):
    page.locator('#bt-days tr').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#bt-formats button').nth(2).click()
    page.locator('#bt-side').select_option('Scotland')
    page.locator('#bt-side-rows button').first.click()
    page.wait_for_timeout(400)
    shot('scotland')


def fortress(page, shot):
    page.locator('#ft-runs tr').first.wait_for()
    shot('top')
    page.locator('#ft-formats button').nth(1).click()
    page.locator('#ft-orders button').nth(1).click()
    page.wait_for_timeout(400)
    shot('all', full_page=True)


def unfinished(page, shot):
    page.locator('#ub-stolen button').first.wait_for()
    shot('top')
    page.locator('#ub-q').fill('england australia 1960s')
    page.locator('#ub-q').fill('england lords')
    shot('search')
    page.locator('#ub-hits button').first.click()
    page.wait_for_timeout(700)
    shot('found')
    page.locator('#ub-kinds button').nth(1).click()
    page.locator('#ub-more').click()
    shot('all', full_page=True)


def today(page, shot):
    page.locator('.td-lead').first.wait_for()
    shot('top')
    page.locator('#td-birth').fill('1989-11-15')
    page.locator('#td-form button').click()
    page.locator('#td-born li').first.wait_for()
    assert '1989' not in page.url, page.url
    page.locator('#td-all summary').click()
    page.wait_for_timeout(500)
    shot('born', full_page=True)


def odds(page, shot):
    page.locator('#ao-top li').first.wait_for()
    page.wait_for_function("document.getElementById('ao-odds').textContent")
    shot('top')
    page.locator('#ao-q').fill('botham')
    page.locator('#ao-hits button').first.click()
    page.wait_for_function("document.getElementById('ao-who').textContent.startsWith('Ian Botham')")
    shot('found')
    page.locator('#ao-forms button').nth(1).click()
    page.locator('#ao-jobs button').nth(1).click()
    page.locator('#ao-more').click()
    shot('lists', full_page=True)


def name_match(page, shot):
    page.locator('.nm-fig svg').wait_for()
    shot('today', full_page=True)
    page.locator('#nm-side-0').select_option('Ireland')
    page.locator('#nm-side-1').select_option('Zimbabwe')
    page.locator('#nm-year').select_option('2003')
    page.locator('.nm-form button').click()
    shot('clue', full_page=True)
    page.locator('#nm-endless').click()
    page.get_by_role('button', name='Give up').click()
    shot('answer', full_page=True)


def grid(page, shot):
    page.locator('.gr-board').wait_for()
    shot('today', full_page=True)
    page.locator('#gr-cell-0').click()
    page.locator('.gr-pick input').fill('tendulk')
    shot('typing')
    page.locator('.gr-list li').first.click()
    shot('guess')
    page.get_by_role('button', name='Give up').click()      # the answers name a man who fits: start again and put him in
    fits = page.locator('.gr-list9 li').first.locator('a').first.inner_text()
    page.evaluate('localStorage.clear()')
    page.reload()
    page.locator('#gr-cell-0').click()
    page.locator('.gr-pick input').fill(fits)
    page.locator('.gr-list li').first.click()
    page.locator('.is-got').first.wait_for()
    shot('filled')
    page.locator('#gr-endless').click()
    page.get_by_role('button', name='Give up').click()
    shot('answers', full_page=True)


def away(page, shot):
    page.wait_for_function("document.getElementById('aw-avg').textContent")
    shot('top')
    page.locator('#aw-q').fill('bumrah')
    page.locator('#aw-hits button').first.click()
    page.wait_for_function("document.getElementById('aw-who').textContent.includes('Bumrah')")
    page.locator('#aw-lands button', has_text='England').click()
    shot('found')
    page.locator('#aw-jobs button').last.click()
    shot('all', full_page=True)


def turning(page, shot):
    page.locator('#tp-bars li').first.wait_for()
    page.locator('#tp-list button').first.wait_for()
    shot('top')
    page.locator('#tp-change').scroll_into_view_if_needed()
    shot('all', full_page=True)
    page.locator('#tp-famous button').nth(2).click()
    page.locator('#tp-ends button').last.click()
    page.locator('#tp-panel').scroll_into_view_if_needed()
    shot('misbah')
    page.locator('#tp-list button').nth(4).click()
    page.wait_for_timeout(900)
    shot('from-the-list')
    page.locator('#tp-cup').select_option(index=3)
    page.locator('#tp-one').select_option(index=5)
    page.locator('#tp-one').scroll_into_view_if_needed()
    shot('one-cup')


def pairs(page, shot):
    page.locator('#pr-stands tr').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#pr-q').fill('tendulkar')
    page.locator('#pr-hits [data-i]').first.click()
    page.locator('#pr-story', has_text='He batted with').wait_for()
    shot('one-man')
    page.locator('#pr-q2').fill('dravid')
    page.locator('#pr-hits2 [data-i]').first.click()
    page.locator('#pr-against', has_text='ogether').wait_for()
    page.locator('#pr-by button').nth(2).click()
    page.locator('#pr-how button').nth(1).click()
    shot('two', full_page=True)


def unlucky(page, shot):
    page.locator('#ul-never tr').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#ul-formats button').nth(1).click()
    page.locator('#ul-q').fill('tendulkar')
    page.locator('#ul-hits [data-i]').first.click()
    page.wait_for_timeout(400)
    page.locator('#ul-man').scroll_into_view_if_needed()
    shot('tendulkar')


def your_age(page, shot):
    page.locator('#ya-dob').wait_for()
    shot('top')
    for n, y in enumerate((14, 35, 70)):
        page.locator('#ya-try button').nth(n).click()
        page.locator('#ya-greats li').first.wait_for()
        shot(f'at-{y}', full_page=True)


def greatest(page, shot):
    page.locator('#gy-list li').first.wait_for()
    page.locator('#gy-many tr').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#gy-chips button').nth(3).click()
    page.locator('#gy-side').scroll_into_view_if_needed()
    page.locator('#gy-era').scroll_into_view_if_needed()
    shot('batting')
    page.locator('#gy-names button').nth(2).click()
    page.locator('#gy-need').scroll_into_view_if_needed()
    shot('kallis')
    page.locator('#gy-names button').nth(1).click()
    page.locator('#gy-need [data-way]').click()
    page.wait_for_timeout(900)
    page.locator('#gy-list').scroll_into_view_if_needed()
    shot('sobers-first')
    assert page.locator('#gy-list li b').first.inner_text().startswith('Garry Sobers')


def wtc(page, shot):
    page.locator('#wt-now tr').first.wait_for()
    page.locator('#wt-chart svg').wait_for()
    shot('top')
    shot('all', full_page=True)
    for i in (0, 5):                                       # two results set by hand
        page.locator('.wt-test').nth(i).locator('button').nth(2).click()
    page.wait_for_timeout(1200)
    page.locator('#wt-if').scroll_into_view_if_needed()
    page.locator('.wt-test').nth(3).scroll_into_view_if_needed()
    shot('what-if')


def paper(page, shot):
    page.locator('.pp-s').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#pp-pick').select_option(index=3)        # a back issue, made afterwards
    page.locator('#pp-after').wait_for()
    shot('back', full_page=True)


def watch(page, shot):
    page.locator('#wa-form').wait_for()
    shot('form', full_page=True)
    page.locator('#wa-eg').click()
    page.locator('#wa-echo-one a, #wa-echo-one b').first.wait_for()
    shot('chase')
    shot('chase-all', full_page=True)
    for k in ('W', '1', '2', '1', '0'):
        page.locator(f'#wa-keys [data-k="{k}"]').click()
    assert page.locator('#wa-score').text_content() == '151/5', page.locator('#wa-score').text_content()
    page.reload()
    page.locator('#wa-echo-one b').first.wait_for()                     # it kept its place
    assert page.locator('#wa-score').text_content() == '151/5'
    page.once('dialog', lambda d: d.accept())
    page.locator('#wa-new').click()
    page.locator('#wa-f [data-v="TEST"]').click()
    page.locator('#wa-a').fill('England')
    page.locator('#wa-b').fill('Australia')
    page.locator('#wa-inn [data-v="3"]').click()
    for k, v in (('r', '180'), ('w', '5'), ('lead', '0'), ('gone', '12')):
        page.locator(f'#wa-{k}').fill(v)
    page.locator('#wa-day').select_option('4')
    page.locator('#wa-go').click()
    assert page.locator('#wa-err').is_visible()
    shot('error')
    page.locator('#wa-lead').fill('120')
    page.locator('#wa-go').click()
    page.locator('.wa-odds').wait_for()
    for k in '0140W00412m':
        page.locator(f'#wa-keys [data-k="{k}"]').click()
    shot('test')
    shot('test-all', full_page=True)
    page.locator('.know summary').click()
    shot('know', full_page=True)


def echoes(page, shot):
    page.locator('#ec-rows tr').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#ec-try button').nth(3).click()
    page.wait_for_function("document.getElementById('ec-heard').textContent.includes('ODI')")
    page.locator('#ec-more').click()
    shot('odi', full_page=True)
    page.locator('#ec-in').fill('87/4')
    page.locator('#ec-go').click()
    shot('error')


def ledger(page, shot):
    page.locator('#lg-men-rows tr').first.wait_for()
    shot('top')
    shot('all', full_page=True)
    page.locator('#lg-group button').nth(2).click()
    page.locator('#lg-match').scroll_into_view_if_needed()
    shot('league')
    page.locator('#lg-q').fill('root')
    page.locator('#lg-men').scroll_into_view_if_needed()
    shot('root')

    def later(route):                                      # how it will look once there are marks: made-up ones, shown nowhere else
        d = route.fetch().json()
        for e in d['entries']:
            if e['kind'] == 'matches':
                e.update(settled=212, closer=121, chance=[.58, .54], void=9, unknown=6)
            if e['kind'] == 'men':
                e.update(settled=793, closer=460, held=641, ranges=793, miss=dict(runs=[78.2, 90.1], wkts=[3.8, 4.5]))
        d.update(settled=1005, closer=581, bins=[[10 * i, 40, .05 + .1 * i, [1, 7, 9, 15, 17, 22, 27, 29, 35, 39][i]] for i in range(10)],
                 misses=[dict(id='2027Q1-matches', what='Example A v Example B', when='2027-02-03', said=.06 + .02 * i, guess=.2, result='Example A won') for i in range(12)],
                 ranges=[dict(id='2027Q1-men', of='runs', what='An Example', when='2027-03-31', low=10, middle=90, high=200, guess=80, real=640)])
        route.fulfill(json=d)
    page.route('**/ledger/ledger.json*', later)
    page.reload()
    page.locator('#lg-miss-list li').first.wait_for()
    page.locator('#lg-men-rows tr').first.wait_for()
    shot('later', full_page=True)


def beat(page, shot):
    page.locator('#bm-q').wait_for()
    page.locator('#bm-mine, #bm-make').nth(1).wait_for(state='attached')
    shot('top')
    page.locator('#bm-kind').select_option('mid-tests')
    page.wait_for_timeout(400)
    page.locator('#bm-dial input').nth(1).fill('70')
    page.locator('#bm-q').scroll_into_view_if_needed()
    shot('part-way')
    page.locator('#bm-lock').click()
    page.locator('#bm-result').wait_for()
    shot('result')
    for i in range(34):                                    # enough for a verdict
        page.locator('#bm-another').click()
        page.locator('#bm-lock').wait_for()
        page.locator('#bm-dial input').nth(1).fill(str((37 * i + 20) % 101))
        page.locator('#bm-lock').click()
        page.locator('#bm-result').wait_for()
    page.locator('#bm-fix-list button').first.click()
    page.locator('#bm-save').click()
    page.locator('#bm-mine-list li').wait_for()
    shot('all', full_page=True)


def lost_years(page, shot):
    page.locator('#ly-test tr').first.wait_for()
    page.wait_for_timeout(500)
    shot('top')
    shot('all', full_page=True)
    page.locator('#ly-q').fill('graeme pol')
    page.wait_for_timeout(200)
    shot('find')
    page.keyboard.press('Enter')
    page.wait_for_timeout(500)
    shot('pollock')
    page.locator('#ly-q').fill('alderman')
    page.keyboard.press('Enter')
    page.wait_for_timeout(300)
    shot('refused')
    page.locator('#ly-kind button').nth(2).click()
    page.locator('#ly-most').scroll_into_view_if_needed()
    shot('bans')


def rivalry(page, shot):
    page.locator('.rv-bars').wait_for(timeout=60000)
    shot('top')
    shot('all', full_page=True)
    page.locator('#rv-bat').fill('Kohli')
    page.locator('#rv-bat-hits li').first.click()
    page.locator('#rv-bowl').fill('James Anderson')
    page.locator('#rv-bowl-hits li').first.click()
    page.locator('#rv-year').select_option('2018')
    page.get_by_text('Virat Kohli faced').wait_for(timeout=60000)
    shot('met', full_page=True)
    page.get_by_role('link', name='Bradman v Warne').click()
    page.get_by_text('never played at the same time').wait_for(timeout=60000)
    page.locator('#rv-fmt').select_option('T20')              # before T20s were thought of
    page.get_by_text('Not enough to go on').wait_for(timeout=60000)
    shot('none')


def ask(page, shot):
    page.locator('#ask-out .ask-t').first.wait_for(timeout=60000)
    page.wait_for_timeout(300)
    shot('top', full_page=True)
    for name, words in (('kohli', 'Kohli against left-arm spin in ODI chases'), ('apart', 'Tendulkar v McGrath'), ('stands', 'highest opening partnerships in Tests'), ('pair', 'Kohli or Babar average in ODIs since 2019')):
        page.locator('#ask-q').fill(words)
        page.locator('#ask-q').press('Enter')
        page.wait_for_timeout(200)
        page.locator('.ask-since').wait_for(timeout=60000)
        shot(name, full_page=True)
    page.locator('#ask-q').fill('most catches in Tests by Rahul Dravid')
    page.locator('#ask-q').press('Enter')
    page.locator('.ask-cant').wait_for()
    shot('cant')
    page.goto(page.url.split('#')[0] + '#what=wkts&fmt=TEST&kind=spin&in=Asia')
    page.reload()
    page.locator('.ask-since').wait_for(timeout=60000)
    page.locator('#ask-picks select[data-k="by"], #ask-picks select[data-k="+"]').last.select_option('by')
    page.locator('.ask-since').wait_for(timeout=60000)
    shot('choices', full_page=True)


PAGES = {'home': ('', home), 'rivalry': ('rivalry/', rivalry), 'ask': ('ask/', ask), 'last-over': ('last-over/', last_over), 'bowl': ('last-over/?bowl', last_over_bowl), 'draft': ('draft/', draft), 'replay': ('replay/', replay), 'timeless': ('timeless/', timeless), 'eternal': ('eternal/', eternal), 'mystery': ('mystery/', mystery), 'skyline': ('skyline/', skyline), 'galaxy': ('galaxy/', galaxy),
         'globe': ('globe/', globe), 'museum': ('museum/', museum), 'myths': ('myths/', myths), 'unfinished': ('unfinished/', unfinished), '150': ('150/', one_fifty), 'today': ('today/', today), 'belt': ('belt/', belt), 'fortress': ('fortress/', fortress), 'race': ('race/', race), 'reach': ('reach/', reach), 'against-all-odds': ('against-all-odds/', odds), 'away': ('away/', away), 'grid': ('grid/', grid), 'name-match': ('name-match/', name_match), 'turning': ('turning/', turning), 'greatest': ('greatest/', greatest), 'your-age': ('your-age/', your_age), 'unlucky': ('unlucky/', unlucky), 'pairs': ('pairs/', pairs), 'higher': ('higher/', higher), 'degrees': ('degrees/', degrees), 'wins': ('wins/', wins), 'arms-race': ('arms-race/', arms_race), 'selection': ('selection/', selection), 'captains-call': ('captains-call/', captains_call), 'grounds': ('grounds/', grounds), 'world-cup': ('world-cup/', world_cup), 'twins': ('twins/', twins), 'scout': ('scout/', scout), 'player': ('player/', player), 'sides': ('sides/', sides), 'collapse': ('collapse/', collapse), 'watch': ('watch/', watch), 'echoes': ('echoes/', echoes), 'ledger': ('ledger/', ledger), 'beat': ('beat/', beat), 'wtc': ('wtc/', wtc), 'paper': ('paper/', paper), 'lost-years': ('lost-years/', lost_years), 'greatest-matches': ('greatest-matches/', greatest_matches), 'getting-in': ('getting-in/', getting_in), 'one-cricket': ('one-cricket/', one_cricket), 'careers': ('careers/', careers), 'long-game': ('long-game/', long_game), 'records': ('records/', records), 'rain': ('rain/', rain), 'stat-machine': ('stat-machine/', stat_machine), 'selectors': ('selectors/', selectors), 'tests': ('tests/', plain), 'white-ball': ('white-ball/', plain), 'leagues': ('leagues/', plain), 'nerds': ('nerds/', plain), 'missing': ('404.html', plain)}


def first(page, shot):
    """What somebody sees who was sent the link: the first screen, and the one below it."""
    page.wait_for_timeout(2500)
    shot('first', full_page=True, clip=dict(x=0, y=0, width=page.viewport_size['width'], height=2 * page.viewport_size['height']))


def main():
    from playwright.sync_api import sync_playwright
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, default=ROOT / '.refresh' / 'look')
    ap.add_argument('--device', choices=DEVICES, action='append')
    ap.add_argument('--only', default=','.join(PAGES))
    a = ap.parse_args()
    if a.only == 'first':                                   # every page's first two screens, and nothing else: about three minutes
        PAGES.update({k: (f'{k}/' if k else '', first) for k in ['', *sorted(d.parent.name for d in ROOT.glob('*/index.html'))]})
        a.only = ','.join(k for k, (_, steps) in PAGES.items() if steps is first)
    a.out.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer.request_queue_size = 128            # Python's own 5 is less than one page asks for at once
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    bad = []
    try:
        with sync_playwright() as p:
            for device in a.device or DEVICES:
                for name in a.only.split(','):
                    folder, steps = PAGES[name]
                    errors, began, waiting = [], time.perf_counter(), {}
                    browser = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
                    try:
                        page = browser.new_context(**DEVICES[device]).new_page()
                        page.set_default_timeout(45_000)
                        page.on('console', lambda m, e=errors: m.type == 'error' and e.append(f'console: {m.text[:400]}'))
                        page.on('pageerror', lambda x, e=errors: e.append(f'script error: {x}'))
                        page.on('response', lambda r, e=errors: r.status >= 400 and e.append(f'HTTP {r.status}: {r.url}'))
                        page.on('request', lambda r, w=waiting: w.update({r: time.perf_counter()}))
                        for done in ('requestfinished', 'requestfailed'):
                            page.on(done, lambda r, w=waiting: w.pop(r, None))
                        page.goto(f'http://127.0.0.1:{server.server_port}/{folder}', wait_until='load')

                        def shot(what, **more):
                            tall = page.evaluate('document.documentElement.scrollHeight') if more.get('full_page') and 'clip' not in more else 0
                            for n, y in enumerate(range(0, max(tall, 1), TALL)):
                                part = dict(more, clip=dict(x=0, y=y, width=DEVICES[device]['viewport']['width'], height=min(TALL, tall - y))) if tall > TALL else more
                                page.screenshot(path=a.out / f'{name}-{what}{f"-{n + 1}" if n else ""}-{device}.jpg', type='jpeg', quality=80, scale='css', **part)
                            if device == 'phone' and (cut := page.evaluate(UNSEEN)):
                                errors.append(f'{what}: a table hides the column it is sorted by: {", ".join(cut)}')
                            if device == 'phone' and (thin := page.evaluate(NARROW)):
                                errors.append(f'{what}: a search box too narrow to read: {", ".join(thin)}')
                            if device == 'phone' and page.evaluate("(() => { const a = document.querySelector('.site-nav .brand'), b = document.querySelector('.nav-nerds'); return !!a && !!b && b.offsetHeight > 0 && b.offsetTop > a.offsetTop + a.offsetHeight; })()"):
                                errors.append(f'{what}: For Nerds has dropped to a line of its own')
                            if clipped := page.evaluate(CLIPPED):
                                errors.append(f'{what}: a table is wider than its card: {", ".join(clipped)}')
                            if (over := page.evaluate(WIDE)) > 1:
                                errors.append(f'{what}: the page is {over}px wider than the screen')
                        shot.path = lambda what: a.out / f'{name}-{what}-{device}.jpg'
                        try:
                            steps(page, shot)
                        except Exception as e:
                            errors.append(' '.join(str(e).split())[:400])
                            errors += [f'still waiting for {r.url.split("/", 3)[3]} after {time.perf_counter() - t:.0f}s' for r, t in waiting.items() if time.perf_counter() - t > 5]
                            shot('stuck')
                    except Exception as e:
                        errors.append(' '.join(str(e).split())[:400])
                    finally:
                        browser.close()
                    print(f'{device:9}{name:11}{"ok" if not errors else "PROBLEM":8}{time.perf_counter() - began:4.0f}s', flush=True)
                    for e in dict.fromkeys(errors):
                        print(f'    {e}', flush=True)
                        bad.append(e)
    finally:
        server.shutdown()
        server.server_close()
    return int(bool(bad))


if __name__ == '__main__':
    sys.exit(main())
