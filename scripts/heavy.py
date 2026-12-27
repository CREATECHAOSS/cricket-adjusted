"""Run a heavy job politely: at most two at once across every chat, four threads each, and only with memory to spare.

    python scripts/heavy.py [--need GB] script.py args...
"""
import ctypes
import msvcrt
import os
import subprocess
import sys
import tempfile
import time


def free_gb():
    class M(ctypes.Structure):
        _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in 'abcdefg']
    m = M(ctypes.sizeof(M))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.b / 2**30


def slot():
    for n in (1, 2):
        f = open(os.path.join(tempfile.gettempdir(), f'cricket-adjusted-heavy-{n}.lock'), 'a+')
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return f
        except OSError:
            f.close()


if __name__ == '__main__':
    args, need = sys.argv[1:], 2.5
    if args[:1] == ['--need']:
        need, args = float(args[1]), args[2:]
    while not (held := slot()):
        time.sleep(3)
    while free_gb() < need:
        time.sleep(3)
    env = dict(os.environ, **{k: '4' for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')})
    sys.exit(subprocess.run([sys.executable, *args], env=env, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode)
