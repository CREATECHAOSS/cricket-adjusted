"""Runs Blender without its window, one at a time on this computer, at low priority, and only when there is memory to spare.

    python blender/run.py [--need GB] script.py [arguments for the script]

Every chat and worktree shares one queue (a lock in the temp folder). --need is the free memory to wait for before starting: 1.5 is
enough to model and for small pictures, 3 for a 1920x1080 one. It gives up after nine minutes in the queue; just run it again.
"""
import ctypes, os, pathlib, subprocess, sys, tempfile, time

BLENDER = os.environ.get('BLENDER') or next((str(p) for p in sorted(pathlib.Path('C:/Program Files/Blender Foundation').glob('*/blender.exe'), reverse=True)), 'blender')
LOCK = pathlib.Path(os.environ.get('LOCALAPPDATA', tempfile.gettempdir())) / 'Temp' / 'cricket-adjusted-blender.lock' if os.name == 'nt' else pathlib.Path(tempfile.gettempdir()) / 'cricket-adjusted-blender.lock'


def free_gb():
    if os.name != 'nt': return 99
    class S(ctypes.Structure): _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in 'total free a b c d e'.split()]
    s = S(); s.n = ctypes.sizeof(S); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)); return s.free / 2 ** 30


def main():
    args = sys.argv[1:]; need = 1.5
    if args[:1] == ['--need']: need = float(args[1]); args = args[2:]
    end = time.time() + 540; f = None
    while time.time() < end:
        try:
            f = open(LOCK, 'a+b')
            if os.name == 'nt':
                import msvcrt
                f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)      # let go by Windows if this program dies
            if free_gb() >= need: break
            if os.name == 'nt': f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError: pass
        f.close(); f = None; time.sleep(3)
    if not f: sys.exit(f'Still waiting for another Blender, or for {need} GB of memory ({free_gb():.1f} free). Run it again.')
    low = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
    r = subprocess.run([BLENDER, '-b', '--factory-startup', '--addons', 'cycles', '--python-exit-code', '1', '-P', args[0], '--', *args[1:]], creationflags=low, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('\n'.join(l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith('Fra:') and not any(w in l for w in ('CUEW', 'HIPEW', 'DeprecationWarning', 'use_nodes', 'Blender quit'))))
    f.close(); sys.exit(r.returncode)


if __name__ == '__main__': main()
