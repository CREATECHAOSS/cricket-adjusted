"""The land on the globe page: dots, and a simplified coastline. Run by hand; the refresh doesn't need it.

    python scripts/globe_land.py UNITS COAST

UNITS and COAST are Natural Earth 5.1.2's ne_50m_admin_0_map_units.geojson and ne_50m_coastline.geojson (public domain,
https://github.com/nvkelso/natural-earth-vector/tree/v5.1.2/geojson). Needs numpy. Writes data/globe/land.json:

  fine       the same step and rows on a closer grid, for those countries only
  step       degrees between rows of dots; row r is at latitude -90 + (r + 0.5) x step and holds round(360 cos(lat) / step) dots
  countries  the countries of grounds.csv, whose dots light up when they host a Test
  rows       [r, first dot, how many, country (-1 for the rest), first dot, ...] for each row with land
  coast      lines of longitude and latitude in units of `unit` degrees: a start, then steps from point to point
Borders are Natural Earth's, which follow who holds the land; none are drawn.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from globe import ROOT, load_grounds  # noqa: E402

STEP, FINE, UNIT, SLACK, SMALL = 0.9, 0.3, 0.02, 0.06, 0.25          # SLACK: how far a line may stray; SMALL: islands under this are left out
CODES = {'ENG': 'England', 'WLS': 'Wales', 'NIR': 'Northern Ireland', 'IRL': 'Ireland', 'AUS': 'Australia', 'NZL': 'New Zealand',
         'IND': 'India', 'PAK': 'Pakistan', 'BGD': 'Bangladesh', 'LKA': 'Sri Lanka', 'ZAF': 'South Africa', 'ZWE': 'Zimbabwe',
         'ARE': 'United Arab Emirates', 'JAM': 'Jamaica', 'TTO': 'Trinidad', 'GUY': 'Guyana', 'BRB': 'Barbados', 'ACA': 'Antigua',
         'ACB': 'Antigua', 'GRD': 'Grenada', 'LCA': 'St Lucia', 'VCT': 'St Vincent', 'DMA': 'Dominica', 'KNA': 'St Kitts'}


def inside(ring, x, y):
    """Which points are inside a closed ring (even-odd rule)."""
    x1, y1, x2, y2 = ring[:-1, 0], ring[:-1, 1], ring[1:, 0], ring[1:, 1]
    hit = np.zeros(len(x), bool)
    for i in np.nonzero(y1 != y2)[0]:
        cross = (y1[i] > y) != (y2[i] > y)
        hit ^= cross & (x < (x2[i] - x1[i]) * (y - y1[i]) / (y2[i] - y1[i]) + x1[i])
    return hit


def dots(units, countries, step, hosts_only=False):
    rows = []
    for r in range(round(180 / step)):
        lat = -90 + (r + 0.5) * step
        if hosts_only and not -48 < lat < 60:
            continue
        n = max(1, round(360 * np.cos(np.radians(lat)) / step))
        rows += [(r, i, -180 + (i + 0.5) * 360 / n, lat) for i in range(n)]
    P = np.array(rows)
    owner = np.full(len(P), -2)
    for f in units['features']:
        g, c = f['geometry'], CODES.get(f['properties']['GU_A3'])
        c = countries.index(c) if c in countries else -1
        if hosts_only and c < 0:
            continue
        for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            rings = [np.array(q, float)[:, :2] for q in poly]
            lo, hi = rings[0].min(0), rings[0].max(0)
            near = np.nonzero((P[:, 2] >= lo[0]) & (P[:, 2] <= hi[0]) & (P[:, 3] >= lo[1]) & (P[:, 3] <= hi[1]) & (owner == -2))[0]
            if len(near):
                hit = inside(rings[0], P[near, 2], P[near, 3])
                for hole in rings[1:]:
                    hit &= ~inside(hole, P[near, 2], P[near, 3])
                owner[near[hit]] = c
    for g in load_grounds():                              # an island between the dots gets the free one nearest its ground
        c = countries.index(g['country'])
        if not (owner == c).any():
            off = np.hypot((P[:, 2] - g['lon']) * np.cos(np.radians(g['lat'])), P[:, 3] - g['lat'])
            owner[np.where(owner == -2, off, np.inf).argmin()] = c
    out = []
    for (r, i, _, _), c in zip(P.tolist(), owner.tolist()):
        if c == -2 or r < 10 / step:                      # the last 10 degrees to the South Pole are left dark
            continue
        r, i = int(r), int(i)
        if not out or out[-1][0] != r:
            out.append([r])
        row = out[-1]
        if len(row) > 1 and row[-3] + row[-2] == i and row[-1] == c:
            row[-2] += 1
        else:
            row += [i, 1, c]
    return out


def thin(p):
    """Douglas-Peucker: drop points that lie within SLACK of the line through their neighbours."""
    keep, todo = np.zeros(len(p), bool), [(0, len(p) - 1)]
    keep[[0, -1]] = True
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, q = p[b] - p[a], p[a + 1:b] - p[a]
        size = np.hypot(*d)
        off = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / size if size else np.hypot(q[:, 0], q[:, 1])
        k = int(off.argmax())
        if off[k] > SLACK:
            keep[a + 1 + k] = True
            todo += [(a, a + 1 + k), (a + 1 + k, b)]
    return p[keep]


def coast(lines):
    out = []
    for f in lines['features']:
        g = f['geometry']
        for line in (g['coordinates'] if g['type'] == 'MultiLineString' else [g['coordinates']]):
            p = np.array(line, float)[:, :2]
            if np.ptp(p, axis=0).max() < SMALL or p[:, 1].max() < -80:
                continue
            q = np.round(thin(p) / UNIT).astype(int)
            out.append(np.vstack([q[:1], np.diff(q, axis=0)]).ravel().tolist())
    return out


def main(units, lines):
    countries = sorted({g['country'] for g in load_grounds()})
    shapes = json.loads(Path(units).read_text(encoding='utf-8'))
    out = dict(source='Natural Earth 5.1.2, 1:50m (public domain)', step=STEP, unit=UNIT, countries=countries,
               rows=dots(shapes, countries, STEP),
               fine=dict(step=FINE, rows=dots(shapes, countries, FINE, True)),
               coast=coast(json.loads(Path(lines).read_text(encoding='utf-8'))))
    path = ROOT / 'data' / 'globe' / 'land.json'
    path.write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    n, m = (sum(sum(r[2::3]) for r in k['rows']) for k in (out, out['fine']))
    print(f"{n:,} dots and {m:,} fine ones, {sum(len(c) for c in out['coast']) // 2:,} coast points, {path.stat().st_size / 1024:.0f} KB")


if __name__ == '__main__':
    main(*sys.argv[1:3])
