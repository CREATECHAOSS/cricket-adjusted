"""Export innings and batting-style totals from the fitted Test model."""
import hashlib
import json

from bowler_styles import SUBTYPES, load_subtypes

INNINGS = ('inn12', 'inn34', 'inn4')
BAT_FIELDS = ['faced', 'r_bat', 's_out', 'xr', 'xo']
BOWL_FIELDS = ['faced', 'conceded', 'wkts', 'xc', 'xw']


def buckets(frame, keys, fields, group):
    groups = frame.groupby([*keys, group])[fields].sum()
    result = {}
    for (*key, bucket), (balls, runs, outs, xr, xo) in groups.iterrows():
        result.setdefault(tuple(key), {})[bucket] = [int(balls), int(runs), int(outs),
                                                    round(xr, 3), round(xo, 4)]
    return result


def innings_buckets(frame, keys, fields):
    splits = buckets(frame.assign(split=frame.inn.map({1: 'inn12', 2: 'inn12', 3: 'inn34', 4: 'inn34'})),
                     keys, fields, 'split')
    fourth = buckets(frame.loc[frame.inn.eq(4)].assign(split='inn4'), keys, fields, 'split')
    for key, totals in fourth.items():
        splits[key].update(totals)
    return splits


def pack(buckets_by_key, keys, columns):
    rows = []
    for key in keys:
        group = buckets_by_key.get(key, {})
        row = [group.get(column) for column in columns]
        while row and row[-1] is None:
            row.pop()
        rows.append(row)
    return rows


def write_splits(main_path, bat, bowl, bat_keys, bowl_keys, bat_order, bowl_order, bowler_ids):
    styles = bowler_ids.map(load_subtypes()).fillna('Unknown')
    coverage = styles.value_counts().reindex(SUBTYPES, fill_value=0)
    print('Bowling subtype coverage (Test balls faced):')
    for style, count in coverage.items():
        print(f'  {style}: {count:,}/{len(bat):,} ({100 * count / len(bat):.8f}%)')
    if coverage['Unknown'] > .05 * len(bat):
        unresolved = bat.loc[styles.eq('Unknown'), ['bowler']].copy()
        unresolved['id'] = bowler_ids.fillna('name:' + bat.bowler)
        top = unresolved.groupby('id').bowler.agg(balls='size', name=lambda s: s.value_counts().idxmax())
        print(top.sort_values(['balls', 'name'], ascending=[False, True]).head(10).to_string())

    batting = innings_buckets(bat, bat_keys, BAT_FIELDS)
    for key, totals in buckets(bat.assign(subtype=styles), bat_keys, BAT_FIELDS, 'subtype').items():
        batting[key].update(totals)
    # Runs conceded and their expectation include wides. The wicket model uses faced balls.
    bowling = innings_buckets(bowl.assign(wkts=bat.bw_wkt.reindex(bowl.index, fill_value=0),
                                          xw=bat.xw.reindex(bowl.index, fill_value=0)), bowl_keys, BOWL_FIELDS)
    output = dict(match_version=hashlib.sha1(main_path.read_bytes()).hexdigest()[:8],
                  bat_cols=INNINGS + SUBTYPES, bowl_cols=INNINGS,
                  bat=pack(batting, bat_order, INNINGS + SUBTYPES), bowl=pack(bowling, bowl_order, INNINGS),
                  coverage={style: int(count) for style, count in coverage.items()})
    path = main_path.with_name('tests_splits.json')
    path.write_text(json.dumps(output, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    print(f'{path.name}: {path.stat().st_size:,} bytes')
