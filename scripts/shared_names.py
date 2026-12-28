"""Names Cricsheet prints for more than one man, so links between pages can leave them alone. Needs raw/every_ball (scripts/every_ball.py).

    python scripts/heavy.py --need 2 scripts/shared_names.py        # writes data/players/shared_names.json

Not part of the weekly refresh: a new namesake is rare, and scripts/player_links.py also drops any name the site's own files share."""
import json, sys
from collections import defaultdict
from pathlib import Path
import pyarrow.parquet as pq
sys.path.insert(0, str(Path(__file__).parent))
from every_ball import root

ids = defaultdict(set)
for f in sorted((root() / 'every_ball').glob('*.parquet')):
    for who in ('striker', 'bowler'):
        t = pq.read_table(f, columns=[who, who + '_id'], memory_map=True)
        for r in t.group_by([who, who + '_id']).aggregate([]).to_pylist():
            if r[who] and r[who + '_id']:
                ids[r[who]].add(r[who + '_id'])
shared = sorted(n for n, i in ids.items() if len(i) > 1)
out = Path(__file__).resolve().parents[1] / 'data/players/shared_names.json'
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(shared, ensure_ascii=False), encoding='utf-8')
print(len(ids), 'names,', len(shared), 'shared:', shared[:60])
