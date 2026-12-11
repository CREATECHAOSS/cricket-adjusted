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

### Bowling styles

`data/bowler_styles.csv` covers bowlers in the men's matches in the local Test, IPL, ODI and T20I archives. Both ball parsers carry `bowler_id` from the match registry. The Test model uses that ID to load the lookup, group its existing ball-level expectations and report coverage over balls faced (wides excluded, no-balls included). A mixed pace/spin profile, an ambiguous style or a missing profile is `Unknown`. The profile describes a bowler's documented style. Cricsheet delivers no style tag for individual balls.

Regenerate the lookup from the [Cricsheet People Register](https://cricsheet.org/register/) and the [cricketdata player metadata](https://robjhyndman.r-universe.dev/cricketdata/doc/manual.html#player_meta) sourced from ESPNcricinfo. The join requires the Cricsheet identifier and an ESPNcricinfo identifier to agree. The output records the granular source style and links to matched player profiles.

```sh
python scripts/bowler_styles.py people.csv player_meta.csv raw/tests_json.zip raw/ipl_json.zip raw/odis_json.zip raw/t20s_json.zip
```

Input snapshots used for the current lookup:

| Input | SHA-256 |
| --- | --- |
| [Cricsheet people.csv](https://cricsheet.org/register/people.csv) | `87dba94f98bff6f18202a79f95b1558ac2e1d25b22e78c5b062db0731a0820b6` |
| [cricketdata player_meta.csv](https://robjhyndman.r-universe.dev/cricketdata/data/player_meta/csv) | `e3488fc62bc02a740a3afd0618d751b71920fe8cf9023631a37b923283056718` |

To rebuild the Tests match-level export, extract the raw archives, install `pandas`, `numpy` and `pyarrow`, and run the following with an existing scratch output directory:

```sh
python scripts/parse.py extracted/tests scratch
python scripts/innings.py scratch
python scripts/match_info.py extracted/tests extracted/ipl extracted/t20s extracted/odis scratch/match_info.csv
python scripts/xmodel.py scratch
```

Copy `scratch/tests_matchlevel.json` and `scratch/tests_splits.json` together to `data/tests/`, then rebuild the site. The main batting rows append Pace, Spin and Unknown buckets. The companion rows align with the main batting and bowling rows and carry innings totals for both disciplines and subtype totals for batting. Batting buckets use `[balls, runs, outs, xr, xo]` and bowling buckets use `[balls, conceded, wickets, xc, xw]`. Empty buckets are omitted at the end of a row and represented by `null` before a populated bucket. The dashboard pools the totals after applying the global match filters.

## Sources

- Ball-by-ball data: [Cricsheet](https://cricsheet.org), under the Open Data Commons Attribution License.
- Career batting to Dec 2019 and career bowling (50+ wickets, to 9 Dec 2026): ESPNcricinfo Statsguru.

## Limits

No public ball-tracking exists, so "expected" means *an average player on the same balls in the same match*, not line-and-length xR/xW. Cricsheet's Test coverage is patchy before 2006 and its ODI coverage starts in 2002. The white-ball model values chases on the runs scale, not win probability.
