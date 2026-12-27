"""Develops the raw pictures of museum_models.py as the page would show them.   python blender/museum_develop.py OUT [wide] [exposure]"""
import glob, sys
import numpy as np
from PIL import Image
out = sys.argv[1]; wide = int(sys.argv[2]) if len(sys.argv) > 2 else 2; expo = float(sys.argv[3]) if len(sys.argv) > 3 else 1; pics = []
film = lambda x: np.clip((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0, 1) ** (1 / 2.2)
for f in sorted(glob.glob(out + '/look-*.npy')): a = np.load(f).astype(float) * expo; pics.append(Image.fromarray((film(np.maximum(a, 0)) * 255).astype('uint8')))
w, h = pics[0].size; s = Image.new('RGB', (w * min(wide, len(pics)), h * -(-len(pics) // wide)))
for i, p in enumerate(pics): s.paste(p.resize((w, h)), (i % wide * w, i // wide * h))
s.save(out + '/looks.jpg', quality=90); print(s.size)
