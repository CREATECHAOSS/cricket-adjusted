"""Light metadata for the Tests page, joined from files that already exist. No model is refitted.

Run: python scripts/tests_meta.py [path/to/tests_json.zip]   (default raw/tests_json.zip)
Needs only the standard library. Reads the Cricsheet Tests ZIP, data/tests/tests_matchlevel.json,
data/tests/tests_ridge.json and data/bowler_styles.csv. Run it again after xmodel.py or ridge_model.py.

Writes:
  data/tests/tests_ridge.json  each row gains
      teams       the player's Test sides in the ball-by-ball data, most Tests first (ICC World XI left out)
      bat_role    where they batted most, by balls faced: 'Opener (1–2)', 'Top order (3–4)', 'Middle (5–7)' or
                  'Lower order (8–11)' (the same labels as the white-ball True Talent files)
      bowl_style  'Pace', 'Spin' or 'Unknown', from data/bowler_styles.csv
      bowl_type   'RAP', 'LAP', 'Off', 'Leg', 'SLA' or 'Unknown'
  data/tests/tests_meta.json   one extra row per player per Test in tests_matchlevel.json, same p and m indexes:
      grounds     ground names; match_ground[m] indexes it
      bat         [p, m, pos, b34, r34, o34]  batting position (lowest in the match) and balls, runs off the bat and
                  dismissals in the match's 3rd and 4th innings
      bowl        [p, m, b34, w34, c34]       legal balls, bowler-credited wickets and runs conceded (bat, wides,
                  no-balls) in the 3rd and 4th innings
Figures follow xmodel.py: a legal ball is one that isn't a wide, a dismissal is the striker's (retirements and
non-striker run outs aren't counted).
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import matches  # noqa: E402
import packed  # noqa: E402
from bowler_styles import load_styles, load_subtypes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RETIRED = {'retired hurt', 'retired not out'}
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}

# One name per ground. Cricsheet writes "Ground, City" or just "Ground", and some grounds were renamed or sponsored.
GROUND = {
    'Brisbane Cricket Ground': 'The Gabba', 'Woolloongabba': 'The Gabba',
    'Kennington Oval': 'The Oval', 'The Oval': 'The Oval',
    'MA Chidambaram Stadium': 'Chepauk', 'M.A. Chidambaram Stadium': 'Chepauk', 'M. A. Chidambaram Stadium': 'Chepauk',
    'Sardar Patel Stadium': 'Narendra Modi Stadium', 'Narendra Modi Stadium': 'Narendra Modi Stadium',
    'Feroz Shah Kotla': 'Arun Jaitley Stadium', 'Arun Jaitley Stadium': 'Arun Jaitley Stadium',
    'Punjab Cricket Association Stadium': 'PCA Stadium, Mohali', 'Punjab Cricket Association IS Bindra Stadium': 'PCA Stadium, Mohali',
    'Rose Bowl': 'Rose Bowl', 'The Rose Bowl': 'Rose Bowl', 'Ageas Bowl': 'Rose Bowl', 'Utilita Bowl': 'Rose Bowl',
    'Bellerive Oval': 'Bellerive Oval', 'Blundstone Arena': 'Bellerive Oval', 'Ninja Stadium': 'Bellerive Oval',
    'Perth Stadium': 'Perth Stadium', 'Optus Stadium': 'Perth Stadium', 'W.A.C.A. Ground': 'WACA', 'WACA Ground': 'WACA',
    'New Wanderers Stadium': 'Wanderers', 'Wanderers Stadium': 'Wanderers', 'The Wanderers Stadium': 'Wanderers',
    'Sheikh Zayed Stadium': 'Zayed Stadium, Abu Dhabi', 'Zayed Cricket Stadium': 'Zayed Stadium, Abu Dhabi',
    'R Premadasa Stadium': 'R Premadasa Stadium', 'R.Premadasa Stadium': 'R Premadasa Stadium',
    'Sinhalese Sports Club Ground': 'SSC, Colombo', 'Sinhalese Sports Club': 'SSC, Colombo',
    'P Sara Oval': 'P Sara Oval', 'P Saravanamuttu Stadium': 'P Sara Oval', 'Paikiasothy Saravanamuttu Stadium': 'P Sara Oval',
    'Beausejour Stadium': 'Daren Sammy Stadium', 'Daren Sammy National Cricket Stadium': 'Daren Sammy Stadium',
    'Darren Sammy National Cricket Stadium': 'Daren Sammy Stadium',
    'Sir Vivian Richards Stadium': 'Sir Vivian Richards Stadium', 'Antigua Recreation Ground': 'Antigua Recreation Ground',
    # Chattogram's main ground has had three names; the older Chittagong Stadium (MA Aziz) is a different ground.
    'Zahur Ahmed Chowdhury Stadium': 'Zahur Ahmed Chowdhury Stadium, Chattogram',
    'Bir Shrestha Shahid Ruhul Amin Stadium': 'Zahur Ahmed Chowdhury Stadium, Chattogram',
    'Bir Sreshtho Flight Lieutenant Matiur Rahman Stadium': 'Zahur Ahmed Chowdhury Stadium, Chattogram',
    'Shere Bangla National Stadium': 'Shere Bangla, Mirpur',
    'Vidarbha Cricket Association Stadium': 'VCA Stadium, Nagpur',
    'Maharashtra Cricket Association Stadium': 'MCA Stadium, Pune',
    'Saurashtra Cricket Association Stadium': 'SCA Stadium, Rajkot',
    'Himachal Pradesh Cricket Association Stadium': 'HPCA Stadium, Dharamsala',
    'JSCA International Stadium Complex': 'JSCA Stadium, Ranchi',
    'Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium': 'ACA-VDCA Stadium, Visakhapatnam',
    'Andhra Cricket Association-Visakhapatnam District Cricket Association Stadium': 'ACA-VDCA Stadium, Visakhapatnam',
    'Rajiv Gandhi International Stadium': 'Rajiv Gandhi Stadium, Hyderabad',
    'M Chinnaswamy Stadium': 'Chinnaswamy', 'M.Chinnaswamy Stadium': 'Chinnaswamy',
    'Dubai International Cricket Stadium': 'Dubai International Stadium',
    'National Stadium': 'National Stadium, Karachi',
}


def ground_name(venue, city):
    head = venue.split(',')[0].strip()
    if head in GROUND:
        return GROUND[head]
    return head or city or 'Unknown'


ROLES = ('Opener (1–2)', 'Top order (3–4)', 'Middle (5–7)', 'Lower order (8–11)')


def role_of(pos):
    return ROLES[0] if pos <= 2 else ROLES[1] if pos <= 4 else ROLES[2] if pos <= 7 else ROLES[3]


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'raw' / 'tests_json.zip'
    ml_path, ridge_path = ROOT / 'data/tests/tests_matchlevel.json', ROOT / 'data/tests/tests_ridge.json'
    ml = packed.load(ml_path)
    mc = {c: i for i, c in enumerate(ml['match_cols'])}
    pidx = {p: i for i, p in enumerate(ml['players'])}
    key_of = {(m[mc['date']], ml['teams'][m[mc['t1']]], ml['teams'][m[mc['t2']]]): i for i, m in enumerate(ml['matches'])}
    assert len(key_of) == len(ml['matches']), 'two Tests share a date and teams'

    grounds, ground_idx = [], {}
    match_ground = [None] * len(ml['matches'])
    bat = {}     # (p, m) -> [pos, b34, r34, o34]
    bowl = {}    # (p, m) -> [b34, w34, c34]
    pos_balls = defaultdict(Counter)   # player name -> role -> balls faced
    seen = 0
    for _, match in matches(str(src)):
        info = match['info']
        if info.get('gender') != 'male':
            continue
        key = (info['dates'][0], info['teams'][0], info['teams'][1])
        m = key_of.get(key)
        if m is None:
            continue
        seen += 1
        g = ground_name(info.get('venue', ''), info.get('city', ''))
        if g not in ground_idx:
            ground_idx[g] = len(grounds)
            grounds.append(g)
        match_ground[m] = ground_idx[g]
        for n, inn in enumerate(match.get('innings', []), start=1):
            if inn.get('super_over'):
                continue
            late = n >= 3
            order = {}
            for over in inn.get('overs', []):
                for d in over['deliveries']:
                    for who in (d['batter'], d['non_striker']):
                        if who not in order:
                            order[who] = len(order) + 1
                    ex = d.get('extras', {})
                    legal = 'wides' not in ex
                    striker, bowler = d['batter'], d['bowler']
                    if striker not in pidx:
                        continue
                    pos = order[striker]
                    k = (pidx[striker], m)
                    row = bat.setdefault(k, [99, 0, 0, 0])
                    row[0] = min(row[0], pos)
                    s_out = any(w['player_out'] == striker and w['kind'] not in RETIRED for w in d.get('wickets', []))
                    if legal:
                        pos_balls[striker][role_of(pos)] += 1
                    if late and legal:
                        row[1] += 1
                        row[2] += d['runs']['batter']
                        row[3] += int(s_out)
                    if late and bowler in pidx:
                        b = bowl.setdefault((pidx[bowler], m), [0, 0, 0])
                        b[0] += int(legal)
                        b[1] += sum(1 for w in d.get('wickets', []) if w['kind'] in BOWLER_KINDS)
                        b[2] += d['runs']['batter'] + ex.get('wides', 0) + ex.get('noballs', 0)
            # a batter out first ball of a later innings (or a non-striker run out) still has a position
            for who, pos in order.items():
                if who in pidx:
                    row = bat.setdefault((pidx[who], m), [99, 0, 0, 0])
                    row[0] = min(row[0], pos)

    missing = [i for i, g in enumerate(match_ground) if g is None]
    print(f'Tests matched: {seen} of {len(ml["matches"])}; missing {len(missing)}')
    assert not missing, missing[:5]
    counts = Counter(grounds[g] for g in match_ground)
    print('Grounds with 8+ Tests:', sum(1 for c in counts.values() if c >= 8), 'of', len(counts))
    for g, c in counts.most_common():
        print(f'  {c:3d}  {g}')

    # Only rows that match a row of tests_matchlevel.json (same player and Test).
    bc, wc = {c: i for i, c in enumerate(ml['bat_cols'])}, {c: i for i, c in enumerate(ml['bowl_cols'])}
    ml_bat = {(r[bc['p']], r[bc['m']]) for r in ml['bat']}
    ml_bowl = {(r[wc['p']], r[wc['m']]) for r in ml['bowl']}
    bat_rows = [[p, m, (v[0] if v[0] < 99 else 0), *v[1:]] for (p, m), v in sorted(bat.items()) if (p, m) in ml_bat]
    bowl_rows = [[p, m, *v] for (p, m), v in sorted(bowl.items()) if (p, m) in ml_bowl and v[0] > 0]
    print('bat rows', len(bat_rows), 'of', len(ml_bat), '· bowl rows with 3rd/4th-innings balls', len(bowl_rows))
    meta = [{'label': 'tests_meta.py', 'value': __doc__, 'type': 'code', 'lang': 'python'}]
    out = dict(meta=meta, grounds=grounds, match_ground=match_ground,
               bat_cols=['p', 'm', 'pos', 'b34', 'r34', 'o34'], bat=bat_rows, bowl_cols=['p', 'm', 'b34', 'w34', 'c34'], bowl=bowl_rows)
    with open(ROOT / 'data/tests/tests_meta.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, separators=(',', ':'))

    # ---- ridge rows ----
    teams = defaultdict(Counter)
    for rows, c in ((ml['bat'], bc), (ml['bowl'], wc)):
        for r in rows:
            t = ml['teams'][r[c['t']]]
            if t != 'ICC World XI':
                teams[ml['players'][r[c['p']]]][r[c['m']], t] += 1
    tests_by_team = {p: Counter(t for (_, t) in v) for p, v in teams.items()}
    styles, subtypes = load_styles(), load_subtypes()
    ridge = json.load(open(ridge_path, encoding='utf-8'))
    unknown = []
    for row in ridge['rows']:
        name = row['name']
        row['teams'] = [t for t, _ in sorted(tests_by_team.get(name, {}).items(), key=lambda kv: (-kv[1], kv[0]))]
        balls = pos_balls.get(name)
        row['bat_role'] = max(ROLES, key=lambda k: balls[k]) if balls else None
        row['bowl_style'] = styles.get(row['id'], 'Unknown')
        row['bowl_type'] = subtypes.get(row['id'], 'Unknown')
        if row['role'] == 'bowl' and row['bowl_type'] == 'Unknown':
            unknown.append(name)
    print('ridge rows without teams:', [r['name'] for r in ridge['rows'] if not r['teams']])
    print('ridge rows without a batting role:', [r['name'] for r in ridge['rows'] if not r['bat_role']])
    print('ridge bowlers with unknown type:', unknown)
    print('batting roles:', Counter(r['bat_role'] for r in ridge['rows'] if r['role'] == 'bat'))
    print('bowling types:', Counter(r['bowl_type'] for r in ridge['rows'] if r['role'] == 'bowl'))
    with open(ridge_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(ridge, f, separators=(',', ':'))


if __name__ == '__main__':
    main()
