"""Match table for filters: date, teams, venue, city, event/series name, match type, for Tests, IPL, T20I, ODI."""
import json, glob, sys
from pathlib import Path
import pandas as pd
rows = []
for fmt, src in [('Test', sys.argv[1]), ('IPL', sys.argv[2]), ('T20I', sys.argv[3]), ('ODI', sys.argv[4])]:
    for f in glob.glob(src + '/*.json'):
        with open(f, encoding='utf-8') as source:
            i = json.load(source)['info']
        if i.get('gender') != 'male':
            continue
        ev = i.get('event', {})
        rows.append(dict(fmt=fmt, file=Path(f).stem, date=i['dates'][0], team1=i['teams'][0], team2=i['teams'][1],
                         venue=i.get('venue', ''), city=i.get('city', ''), event=ev.get('name', '') if isinstance(ev, dict) else str(ev),
                         match_number=ev.get('match_number') if isinstance(ev, dict) else None, season=str(i.get('season', ''))))
d = pd.DataFrame(rows)
d.to_csv(sys.argv[5], index=False)
print(d.groupby('fmt').size())
print(d.city.nunique(), d[d.city == ''].venue.nunique())
