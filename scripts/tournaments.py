"""Which tournament a men's international belonged to, and its knock-out round: names for The Selectors, nothing a model reads.

Cricsheet's files give an event, and a stage for knock-outs. For matches from before its files, or without an event there, BEFORE has each
tournament's dates and the days of its knock-outs; test_selectors.py holds them against the scorecards (the number of matches, and winners going on).
Cricsheet withholds Afghanistan's matches, so one of theirs against an entrant while a tournament was on is counted in, with no stage.
"""
import datetime
import re

NAMES = [('ODI', "(icc )?(men.s )?(cricket )?world cup", 'World Cup'), ('T20I', "(icc )?(men.s )?(t20 world cup|world t20|world twenty20)", 'T20 World Cup'),
         ('ODI', '(icc )?(men.s )?champions trophy', 'Champions Trophy'), ('ODI', '(men.s )?asia cup', 'Asia Cup'), ('T20I', '(men.s )?(t20 )?asia cup', 'Asia Cup'),
         ('TEST', '(icc )?world test championship', 'World Test Championship')]        # whole names: qualifiers and leagues for them are other events
STAGES = {'final': 'final', 'semi final': 'semi-final', 'quarter final': 'quarter-final', '3rd place play-off': 'third-place play-off'}
BEFORE = {   # first day, last day, sides (None: everybody who played an ODI in those days), {round: its days}. The Champions Trophies of 1998 and 2000 were called the ICC KnockOut
    'Asia Cup 1990–91': ('1990-12-25', '1991-01-04', {'India', 'Sri Lanka', 'Bangladesh'}, {'final': ['1991-01-04']}),
    'World Cup 1992': ('1992-02-22', '1992-03-25', None, {'semi-final': ['1992-03-21', '1992-03-22'], 'final': ['1992-03-25']}),
    'Asia Cup 1995': ('1995-04-05', '1995-04-14', None, {'final': ['1995-04-14']}),
    'World Cup 1996': ('1996-02-14', '1996-03-17', None, {'quarter-final': ['1996-03-09', '1996-03-11'], 'semi-final': ['1996-03-13', '1996-03-14'], 'final': ['1996-03-17']}),
    'Asia Cup 1997': ('1997-07-14', '1997-07-26', None, {'final': ['1997-07-26']}),
    'Champions Trophy 1998': ('1998-10-24', '1998-11-01', None, {'quarter-final': ['1998-10-25', '1998-10-26', '1998-10-28', '1998-10-29'], 'semi-final': ['1998-10-30', '1998-10-31'], 'final': ['1998-11-01']}),
    'World Cup 1999': ('1999-05-14', '1999-06-20', None, {'semi-final': ['1999-06-16', '1999-06-17'], 'final': ['1999-06-20']}),
    'Asia Cup 2000': ('2000-05-29', '2000-06-07', None, {'final': ['2000-06-07']}),
    'Champions Trophy 2000': ('2000-10-03', '2000-10-15', None, {'quarter-final': ['2000-10-07', '2000-10-08', '2000-10-09', '2000-10-10'], 'semi-final': ['2000-10-11', '2000-10-13'], 'final': ['2000-10-15']}),
    'Champions Trophy 2002': ('2002-09-12', '2002-09-30', None, {'semi-final': ['2002-09-25', '2002-09-27'], 'final': ['2002-09-29', '2002-09-30']}),       # rained off, and played again the next day
}
ALIAS = {'U.A.E.': 'United Arab Emirates', 'U.S.A.': 'United States of America', 'P.N.G.': 'Papua New Guinea'}
day = datetime.date.fromisoformat


def tournament(fmt, event, stage):
    """'World Cup' for 'ICC Cricket World Cup', None for a bilateral series or a qualifier. Only the final of the Test championship is a match of its own."""
    name = next((n for f, p, n in NAMES if f == fmt and re.fullmatch(p, (event or '').strip().lower())), None)
    return None if fmt == 'TEST' and stage != 'Final' else name


def labeller(events):
    """events: (format, date, side, side, event, stage) for every match with a file. Returns a function: format, date, side, side -> (tournament, round), either None."""
    held, spans = {}, {}
    for fmt, date, a, b, event, stage in events:
        name = tournament(fmt, event, stage)
        name = name and f'{name} {date[:4]}'
        held.setdefault((fmt, frozenset((a, b))), []).append((date, name, STAGES.get((stage or '').lower())))
        if name:
            s = spans.setdefault((fmt, name), [date, date, set()])
            s[0], s[1] = min(s[0], date), max(s[1], date)
            s[2] |= {a, b}

    def label(fmt, date, a, b):
        a, b = ALIAS.get(a, a), ALIAS.get(b, b)
        if fmt == 'ODI':
            for name, (first, last, sides, rounds) in BEFORE.items():
                if first <= date <= last and (sides is None or {a, b} <= sides):
                    return name, next((r for r, days in rounds.items() if date in days), None)
        near = [(abs((day(d) - day(date)).days), name, stage) for d, name, stage in held.get((fmt, frozenset((a, b))), []) if d[:3] == date[:3]]
        near = min(near, key=lambda n: n[0], default=(9,))
        if near[0] <= 1:                                                     # the two sources can differ by a day
            return near[1], near[2] if near[1] else None
        for (f, name), (first, last, sides) in spans.items():
            if f == fmt and fmt != 'TEST' and (day(first) - day(date)).days <= 1 and (day(date) - day(last)).days <= 0 and {a, b} <= sides | {'Afghanistan'}:
                return name, None
        return None, None
    return label
