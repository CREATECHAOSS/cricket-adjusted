"""Build and load the shared Cricsheet-ID bowling style lookup."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import re
from zipfile import ZipFile


LOOKUP = Path(__file__).resolve().parents[1] / 'data' / 'bowler_styles.csv'
STYLES = ('Pace', 'Spin', 'Unknown')
PACE = re.compile(r'(?:right|left) arm (?:slow medium|medium fast|fast medium|medium|fast)')
SPIN = re.compile(r'(?:(?:right|left) arm )?(?:offbreak|legbreak(?: googly)?|wrist spin)|slow left arm orthodox')


def load_styles(path=LOOKUP):
    with open(path, encoding='utf-8', newline='') as source:
        return {row['cricsheet_id']: row['style'] for row in csv.DictReader(source)}


# Granular bowling types. Left-arm wrist spin joins legbreak as "Leg / wrist spin".
SUBTYPES = ('RAP', 'LAP', 'Off', 'Leg', 'SLA', 'Unknown')
SUBTYPE_FAMILY = {'RAP': 'Pace', 'LAP': 'Pace', 'Off': 'Spin', 'Leg': 'Spin', 'SLA': 'Spin'}
SUBTYPE_PATTERNS = (
    ('RAP', re.compile(r'right arm (?:slow medium|medium fast|fast medium|medium|fast)')),
    ('LAP', re.compile(r'left arm (?:slow medium|medium fast|fast medium|medium|fast)')),
    ('Off', re.compile(r'(?:right arm )?offbreak')),
    ('Leg', re.compile(r'(?:right arm )?legbreak(?: googly)?|(?:left arm )?wrist spin')),
    ('SLA', re.compile(r'slow left arm orthodox')),
)


def subtype(source_style):
    """One granular type for a lookup row's source_style ('a, b | c' = records joined by ' | ').

    Every listed style must belong to one family (pace or spin); the first listed style then decides the type.
    A mixed pace and spin profile, or any unrecognized style, is Unknown, which matches the Pace/Spin column.
    """
    found = []
    for record in source_style.split(' | '):
        for part in record.split(','):
            part = ' '.join(part.lower().replace('-', ' ').split())
            if not part:
                continue
            kind = next((code for code, pattern in SUBTYPE_PATTERNS if pattern.fullmatch(part)), 'Unknown')
            found.append(kind)
    if not found or 'Unknown' in found or len({SUBTYPE_FAMILY[k] for k in found}) > 1:
        return 'Unknown'
    return found[0]


def load_subtypes(path=LOOKUP):
    with open(path, encoding='utf-8', newline='') as source:
        return {row['cricsheet_id']: subtype(row['source_style']) for row in csv.DictReader(source)}


def normalize(source_style):
    types = set()
    for part in source_style.lower().split(','):
        part = ' '.join(part.replace('-', ' ').split())
        if PACE.fullmatch(part):
            types.add('Pace')
        elif SPIN.fullmatch(part):
            types.add('Spin')
        else:
            types.add('Unknown')
    return next(iter(types)) if len(types) == 1 else 'Unknown'


def observed_bowlers(archives):
    names = defaultdict(Counter)
    for archive in archives:
        with ZipFile(archive) as matches:
            for path in matches.namelist():
                if not path.endswith('.json'):
                    continue
                match = json.loads(matches.read(path))
                info = match['info']
                if info['gender'] != 'male':
                    continue
                registry = info.get('registry', {}).get('people', {})
                for innings in match['innings']:
                    for over in innings.get('overs', []):
                        for ball in over['deliveries']:
                            bowler = ball['bowler']
                            if bowler in registry:
                                names[registry[bowler]][bowler] += 1
    return names


def build(people_path, metadata_path, archives, output):
    with open(people_path, encoding='utf-8-sig', newline='') as source:
        people = {row['identifier']: row for row in csv.DictReader(source)}
    metadata = defaultdict(set)
    with open(metadata_path, encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            if row['bowling_style'].strip():
                metadata[row['cricinfo_id'], row['cricsheet_id']].add(row['bowling_style'].strip())

    fields = ['cricsheet_id', 'name', 'style', 'source_style', 'source_url', 'review_note']
    counts = Counter()
    with open(output, 'w', encoding='utf-8', newline='') as destination:
        writer = csv.writer(destination, lineterminator='\n')
        writer.writerow(fields)
        for identifier, names in sorted(observed_bowlers(archives).items()):
            person = people.get(identifier, {})
            keys = {value for key, value in person.items() if key.startswith('key_cricinfo') and value}
            # The snapshot must agree with the Register on both identifiers.
            matches = {key: metadata[key, identifier] for key in sorted(keys) if (key, identifier) in metadata}
            styles = set().union(*matches.values())
            classes = {normalize(value) for value in styles}
            style = next(iter(classes)) if len(classes) == 1 else 'Unknown'
            note = ''
            if not styles:
                note = 'No style record with matching Cricsheet and ESPNcricinfo IDs'
            elif style == 'Unknown':
                note = 'Mixed, ambiguous or unrecognized source style'
            urls = (f'https://www.espncricinfo.com/cricketers/{key}' for key in matches)
            writer.writerow([identifier, person.get('unique_name') or names.most_common(1)[0][0],
                             style, ' | '.join(sorted(styles)), ' | '.join(urls), note])
            counts[style] += 1
    print('Bowlers:', dict(counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('people_csv', type=Path)
    parser.add_argument('player_meta_csv', type=Path)
    parser.add_argument('archives', nargs='+', type=Path)
    parser.add_argument('--output', type=Path, default=LOOKUP)
    args = parser.parse_args()
    build(args.people_csv, args.player_meta_csv, args.archives, args.output)
