# Cricket, adjusted

Nerdy cricket numbers that try to compare players fairly across eras, pitches and match situations.

- **Tests** (`tests/`): era-adjusted averages for every Test batter (20+ innings) and bowler (50+ wickets) since 1877; an expected-runs / expected-wickets model (Bat+, Bowl+, Survival+, Scoring+) on ball-by-ball Tests since 2001; Kimber-style match factors.
- **IPL, T20Is and ODIs** (`white-ball/`): Runs Added, valuing every ball by run expectancy (balls left × wickets in hand, scaled to each match), with phase splits, match factors and season trends. Men's cricket; T20Is and ODIs between ICC full members.

Data runs to early December 2026.

## Local preview

Run `python preview.py` from the project folder. It starts a local server and opens the site in your browser. Keep the terminal open while you use the preview. The dashboards fetch their datasets over HTTP.

## Filters

Every table built from ball-by-ball data (Tests since 2001, and all IPL, T20I and ODI pages) can be filtered by team, opposition,
home / away / neutral, host country, years, series type and series name, with minimum balls, runs, wickets or matches per table.
Leaderboards, scatter charts and the season-by-season charts all recompute from one-row-per-player-per-match files
(`data/tests/tests_matchlevel.json`, `data/white-ball/wb_ml_*.json`). The all-time era tables come from career totals,
so they filter by team, era and minimums only.

## How it's built

`scripts/` holds the Python that produced every file in `data/`:

| Script | Makes |
|---|---|
| `parse.py`, `innings.py` | ball and innings tables from Cricsheet Test JSON |
| `alltime.py` | `data/tests/alltime_batting.json`, `era_par.json` |
| `alltime_bowl2.py` (+ `parse_statsguru.py`) | `data/tests/alltime_bowling.json` |
| `xmodel.py` | `data/tests/x_*.json` |
| `parse_wb.py`, `wb_model.py` | `data/white-ball/*.json` |
| `match_info.py`, `venues.py` | match details, host countries, home/away and series type for the filters |

Each JSON file is `{rows, meta}`; `meta` carries the script text that made it.

The pages are plain HTML + [d3](https://d3js.org). `assets/dash.js` is a small loader that fetches the JSON and draws the charts and tables.

## Sources

- Ball-by-ball data: [Cricsheet](https://cricsheet.org), under the Open Data Commons Attribution License.
- Career batting to Dec 2019 and career bowling (50+ wickets, to 9 Dec 2026): ESPNcricinfo Statsguru.

## Limits

No public ball-tracking exists, so "expected" means *an average player on the same balls in the same match*, not line-and-length xR/xW. Cricsheet's Test coverage is patchy before 2006 and its ODI coverage starts in 2002. The white-ball model values chases on the runs scale, not win probability.
