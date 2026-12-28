"""Ask Cricket: the test its reader of questions has to pass, and the rule, written before any of it was built.

    python scripts/ask_test.py seen      # as often as wanted, while the parser is written
    python scripts/ask_test.py unseen    # once, at the end; the result is kept in data/ask/test.json whatever it says

data/ask/questions.txt holds every question with the one right reading, both written and committed before the parser. The questions are split
in two by a hash of their words. The unseen half isn't run until the parser is finished.

THE RULE
1. A question is read rightly only if every part is: what's counted, the man or men, the side, the opposition, the format, years, overs, innings,
   kind of bowling, tournament, ground, minimum and the rest. One wrong or missing part, or one part made up, is a miss. A default the reader
   didn't ask for (a minimum to keep out men with two innings, which way up a list runs) isn't a part, but the page must show it.
2. `no=` questions can't be answered from what we hold. Right means refusing, and naming the right thing as missing.
3. Published only if at least 90% of the unseen half is read rightly, AND no wrong reading is hidden: for every miss, unseen or seen, the choices
   shown on the page must spell out the whole reading (read back, they give the same one), and every word that wasn't used must be listed.
4. The unseen half is opened once. If it fails, the page isn't published on that half; a repaired parser needs new questions.
5. The numbers are checked apart from the parser: answers from the page's own code against straight counts of raw/every_ball in Python.

A fair warning, to be kept in the README: the same hand wrote the questions and the parser, so real readers will word things in ways these don't.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / 'data/ask/questions.txt'


def questions():
    """[(question, {part: value}, seen?)]"""
    out = []
    for line in FILE.read_text(encoding='utf-8').splitlines():
        q, want = line.rsplit(' | ', 1)
        out.append((q, dict(p.split('=', 1) for p in want.split()), int(hashlib.sha1(q.encode()).hexdigest(), 16) % 2 == 0))
    return out


SAME = {'MA_Chidambaram_Stadium': 'Chepauk'}                 # one ground, which our files call by its short name


def check(which):
    Q = [(q, w) for q, w, seen in questions() if seen == (which == 'seen')]
    r = subprocess.run(['node', str(ROOT / 'scripts/ask_run.js')], input='\n'.join(q for q, _ in Q), capture_output=True, text=True, encoding='utf-8', check=True)
    out = []
    for (q, want), line in zip(Q, r.stdout.strip().split('\n')):
        g = json.loads(line)
        out.append(dict(q=q, want={k: SAME.get(v, v) for k, v in want.items()}, **g))
    return out


if __name__ == '__main__':
    which = sys.argv[1]
    done = check(which)
    miss = [d for d in done if d['got'] != d['want']]
    for d in miss:
        print('MISS', d['q'], '\n     want', d['want'], '\n     got ', d['got'], d['left'] or '', d.get('why') or '')
    hidden = [d['q'] for d in done if not d['shown']]
    print('hidden misreadings:', hidden)
    print(f'{which}: {len(done) - len(miss)} of {len(done)} read rightly ({100 * (1 - len(miss) / len(done)):.0f}%)')
    if which == 'unseen':
        path = ROOT / 'data/ask/test.json'
        assert not path.exists(), 'the unseen half is opened once'
        path.write_text(json.dumps(dict(questions=len(done), right=len(done) - len(miss), hidden=len(hidden), missed=[{k: d[k] for k in ('q', 'want', 'got')} for d in miss]), ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
