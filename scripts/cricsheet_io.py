"""Read Cricsheet match JSON from an extracted folder or straight from the downloaded ZIP archive.

Two things every white-ball script shares live here so they cannot drift apart:

* `eligible(info, fmt)`: which men's matches the white-ball models use. IPL: all. T20Is and ODIs: both sides ICC full members,
  or any match of an ICC (men's) World Cup, whoever played.
* `matches(src)`: for a ZIP it also reads the ZIP's twin in a `supplemental` folder beside it (written by
  `load_supplemental.py`: the Afghanistan internationals Cricsheet withholds), so every script sees the same matches.
"""
import glob
import json
from pathlib import Path
from zipfile import ZipFile

FULL_MEMBERS = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan',
                'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
# Cricsheet's names for the men's World Cup finals tournaments (not qualifiers, regional finals or League 2).
ICC_WORLD_CUP_EVENTS = {'ICC Cricket World Cup', 'ICC World Cup', 'World Cup',
                        "ICC Men's T20 World Cup", 'ICC World Twenty20', 'World T20'}


def event_name(info):
    event = info.get('event')
    return (event.get('name', '') if isinstance(event, dict) else str(event or '')).strip()


def eligible(info, fmt):
    """True when a men's match belongs in the white-ball models of `fmt` ('IPL', 'T20I' or 'ODI'). Gender and the T20/ODI
    match type are checked by the caller."""
    if fmt == 'IPL':
        return True
    teams = info.get('teams', [])
    return len(teams) == 2 and ((teams[0] in FULL_MEMBERS and teams[1] in FULL_MEMBERS) or event_name(info) in ICC_WORLD_CUP_EVENTS)


def _zip_matches(path):
    with ZipFile(path) as archive:
        for name in sorted(n for n in archive.namelist() if n.endswith('.json')):
            yield Path(name).stem, json.loads(archive.read(name))


def matches(src, supplemental=True):
    """Yield (file stem, parsed match) in file-name order, one match in memory at a time. For a ZIP, the matches of
    `<its folder>/supplemental/<same file name>` follow, when that file exists."""
    src = str(src)
    if src.lower().endswith('.zip'):
        yield from _zip_matches(src)
        twin = Path(src).parent / 'supplemental' / Path(src).name
        if supplemental and twin.exists():
            yield from _zip_matches(twin)
        return
    for path in sorted(glob.glob(src + '/*.json')):
        with open(path, encoding='utf-8') as source:
            yield Path(path).stem, json.load(source)
