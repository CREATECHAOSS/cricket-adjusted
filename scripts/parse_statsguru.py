"""Parse OCR'd Statsguru bowling pages into rows and flag any row whose numbers don't add up."""
import re, glob, sys, json
rows, bad = [], []
LINE = re.compile(r"^(?P<name>.+?\((?P<team>[A-Z/]+)\))\s+(?P<s>\d{4})\s*-\s*(?P<e>\d{4})\W*\s+(?P<rest>.*)$")
for f in sorted(glob.glob(sys.argv[1] + '/p_*.txt')):
    for line in open(f):
        line = line.strip().replace('—', '-').replace('–', '-')
        m = LINE.match(line)
        if not m:
            continue
        rest = re.sub(r'[^0-9/.Oo ]', ' ', m.group('rest'))
        rest = re.sub(r'(?<=\d)\.(?=\s)', ' ', rest)  # '37.' -> '37'
        toks = [t for t in rest.split() if t]
        ints = []
        i = 0
        while i < len(toks) and len(ints) < 5:
            t = toks[i].rstrip('.')
            if re.fullmatch(r'\d+', t):
                ints.append(int(t))
            i += 1
        bbi = next((t for t in toks[i:] if re.fullmatch(r'\d+/\d+', t)), None)
        tail = toks[i:]
        r = dict(raw=line, file=f, name=m.group('name'), team=m.group('team'), first=int(m.group('s')), last=int(m.group('e')),
                 bbi=bbi, tail=tail)
        if len(ints) == 5:
            r.update(mat=ints[0], inns=ints[1], balls=ints[2], runs=ints[3], wkts=ints[4])
        rows.append(r)
print(len(rows))
json.dump(rows, open(sys.argv[2], 'w'), indent=0)
