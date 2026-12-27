"""Runs Blender without its window, one at a time on this computer, at low priority, and only when there is memory to spare.

    python blender/run.py [--need GB] script.py [arguments for the script]

Every chat and worktree shares one queue (a lock in the temp folder). --need is the free memory to wait for before starting: 1.5 is
enough to model and for small pictures, 3 for a 1920x1080 one. It gives up after nine minutes in the queue; just run it again.

It also looks after the laptop: it waits while the computer is hotter than 80 C, and stops Blender if it stays at 95 C for 15 seconds.
To stop every chat's renders at once, make the file cricket-adjusted-blender.pause beside the lock (`python blender/run.py --pause`);
nothing starts, and what is running stops, until `python blender/run.py --go`. Scripts draw on the graphics chip through graphics.py.
"""
import ctypes, os, pathlib, subprocess, sys, tempfile, time

BLENDER = os.environ.get('BLENDER') or next((str(p) for p in sorted(pathlib.Path('C:/Program Files/Blender Foundation').glob('*/blender.exe'), reverse=True)), 'blender')
LOCK = pathlib.Path(os.environ.get('LOCALAPPDATA', tempfile.gettempdir())) / 'Temp' / 'cricket-adjusted-blender.lock' if os.name == 'nt' else pathlib.Path(tempfile.gettempdir()) / 'cricket-adjusted-blender.lock'

PAUSE = LOCK.with_suffix('.pause')
WAIT, STOP = 80, 95                                             # degrees C


def heat():
    """The computer's temperature in C, or 0 where it can't be read."""
    if os.name != 'nt': return 0
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_PerfRawData_Counters_ThermalZoneInformation | Measure-Object Temperature -Maximum).Maximum'], capture_output=True, text=True, timeout=20, creationflags=0x08000000).stdout
        return max(0, float(out.strip()) - 273)
    except Exception: return 0


def free_gb():
    if os.name != 'nt': return 99
    class S(ctypes.Structure): _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in 'total free a b c d e'.split()]
    s = S(); s.n = ctypes.sizeof(S); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)); return s.free / 2 ** 30


def main():
    args = sys.argv[1:]; need = 1.5
    if args[:1] == ['--pause']: PAUSE.touch(); return print('Paused: no Blender starts, in any chat, until --go.')
    if args[:1] == ['--go']: PAUSE.unlink(missing_ok=True); return print('Renders may start again.')
    if args[:1] == ['--need']: need = float(args[1]); args = args[2:]
    end = time.time() + 540; f = None
    while time.time() < end and not PAUSE.exists():
        try:
            f = open(LOCK, 'a+b')
            if os.name == 'nt':
                import msvcrt
                f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)      # let go by Windows if this program dies
            if free_gb() >= need and heat() <= WAIT: break
            if os.name == 'nt': f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError: pass
        f.close(); f = None; time.sleep(3)
    if PAUSE.exists(): sys.exit('Renders are paused for every chat. Ask the owner before python blender/run.py --go.')
    if not f: sys.exit(f'Still waiting for another Blender, or for {need} GB of memory ({free_gb():.1f} free), or for the computer to cool ({heat():.0f} C). Run it again.')
    low = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
    with tempfile.TemporaryFile() as log:
        r = subprocess.Popen([BLENDER, '-b', '--factory-startup', '--addons', 'cycles', '--python-exit-code', '1', '-P', args[0], '--', *args[1:]], creationflags=low, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        hot, why, look = 0, '', time.time() + 5
        while r.poll() is None:
            time.sleep(0.5)
            if PAUSE.exists(): why = 'Stopped: renders are paused for every chat.'
            elif time.time() > look:
                look = time.time() + 5; hot = hot + 1 if heat() >= STOP else 0
                if hot >= 3: why = f'Stopped: the computer stayed at {STOP} C or more.'
            if why: r.kill(); r.wait(); break
        log.seek(0); out = log.read().decode('utf-8', 'replace')
    print('\n'.join(l for l in out.splitlines() if l.strip() and not l.startswith('Fra:') and not any(w in l for w in ('CUEW', 'HIPEW', 'DeprecationWarning', 'use_nodes', 'Blender quit'))))
    if why: f.close(); sys.exit(why)
    f.close(); sys.exit(r.returncode)


if __name__ == '__main__': main()
