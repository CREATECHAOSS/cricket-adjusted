"""Read Cricsheet match JSON from an extracted folder or straight from the downloaded ZIP archive."""
import glob
import json
from pathlib import Path
from zipfile import ZipFile


def matches(src):
    """Yield (file stem, parsed match) in file-name order, one match in memory at a time."""
    src = str(src)
    if src.lower().endswith('.zip'):
        with ZipFile(src) as archive:
            for name in sorted(n for n in archive.namelist() if n.endswith('.json')):
                yield Path(name).stem, json.loads(archive.read(name))
        return
    for path in sorted(glob.glob(src + '/*.json')):
        with open(path, encoding='utf-8') as source:
            yield Path(path).stem, json.load(source)
