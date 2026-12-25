"""Cuts the film together: finishes the frames film.py rendered, runs them backwards quickly and then forwards, and writes the videos.

    python blender/film_cut.py wide|tall [--in DIR] [--fast]        run after film.py; numpy, OpenCV and Pillow, then Blender for the videos

It starts and ends on the last frame, which is also the still picture the page shows first, so nothing jumps when it begins or ends.
Writes assets/film/bowled-<shape>.webm, .mp4 and .webp.
"""
import os, pathlib, subprocess, sys, tempfile

LAST, BACK, REST = 131, 38, 5                                   # the last frame; how many frames the rewind takes; a breath before the ball comes
RATE = {'wide': (1750, 1900), 'tall': (1300, 1500)}             # kbit a second, WebM and MP4


def order():
    ease = lambda x: x * x * (3 - 2 * x)
    return [LAST] * 2 + [round(LAST * (1 - ease(i / BACK))) for i in range(1, BACK + 1)] + [0] * REST + list(range(1, LAST + 1)) + [LAST] * 2


def encode(folder, out, w, h, rate):                            # inside Blender
    import bpy
    sc = bpy.context.scene; r = sc.render; names = sorted(f for f in os.listdir(folder) if f.endswith('.png'))
    sc.sequence_editor_create(); sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    s = sc.sequence_editor.strips.new_image('film', os.path.join(folder, names[0]), 1, 1)
    for n in names[1:]: s.elements.append(n)
    sc.frame_start, sc.frame_end = 1, len(names); s.frame_final_duration = len(names)
    r.fps = 30; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; r.use_sequencer = True
    r.image_settings.media_type = 'VIDEO'; r.image_settings.file_format = 'FFMPEG'; f = r.ffmpeg
    webm = out.endswith('.webm'); f.format = 'WEBM' if webm else 'MPEG4'; f.codec = 'WEBM' if webm else 'H264'; f.audio_codec = 'NONE'
    f.constant_rate_factor = 'NONE'; f.video_bitrate = rate; f.minrate = 0; f.maxrate = rate * 3; f.buffersize = rate * 4; f.gopsize = 200; f.ffmpeg_preset = 'BEST'
    r.use_file_extension = False; r.filepath = out; bpy.ops.render.render(animation=True)


def main():
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('shape', choices=list(RATE)); ap.add_argument('--in', dest='src', default=os.path.join(tempfile.gettempdir(), 'cricket-film')); ap.add_argument('--fast', action='store_true'); ap.add_argument('--out')
    a = ap.parse_args(); here = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(here))
    import cv2, shutil
    from PIL import Image
    from finish import finish, save
    src = pathlib.Path(a.src) / (a.shape + ('-fast' if a.fast else '')); out = pathlib.Path(a.out) if a.out else here.parent / 'assets' / 'film'; out.mkdir(parents=True, exist_ok=True)
    have = sorted(int(p.stem[3:]) for p in src.glob('fg-*.png')); cut = src / 'cut'; shutil.rmtree(cut, ignore_errors=True); cut.mkdir()
    if not a.fast and len(have) != LAST + 1: sys.exit(f'{LAST + 1 - len(have)} frames are missing: run film.py {a.shape} again')
    near = lambda f: min(have, key=lambda g: abs(g - f)); done = {}
    for i, f in enumerate(order()):
        f = near(f); to = cut / f'{i:04d}.png'
        if f in done: os.link(done[f], to); continue
        save(finish(src / f'fg-{f:03d}.png', src / f'{f:03d}.json'), to); done[f] = to
    h, w = cv2.imread(str(done[near(LAST)])).shape[:2]; still = done[near(LAST)]; big = src.with_name(a.shape + '-big') / f'fg-{LAST:03d}.png'
    if big.exists(): still = big.with_name('still.png'); save(finish(big, big.with_name(f'{LAST:03d}.json')), still)          # film.py --big --frames 131
    Image.open(still).save(out / f'bowled-{a.shape}.webp', quality=82, method=6)
    for ext, rate in zip(('webm', 'mp4'), RATE[a.shape]):
        to = out / f'bowled-{a.shape}.{ext}'
        subprocess.run([sys.executable, str(here / 'run.py'), str(here / 'film_cut.py'), 'encode', str(cut), str(to), str(w), str(h), str(rate)], check=True)
        print(to.name, to.stat().st_size // 1024, 'KB', flush=True)


if __name__ == '__main__':
    if '--' in sys.argv: i = sys.argv.index('--'); a = sys.argv[i + 2:]; encode(a[0], a[1], int(a[2]), int(a[3]), int(a[4]))
    else: main()
