// A model written by blender/kit.py as three.js geometry. Used by assets/trophy.mjs and assets/clubhouse.mjs.
export const bytes = (s, Type) => new Type(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer);
export function shape(T, m) {
  const g = new T.BufferGeometry(), col = bytes(m.color, Uint8Array), c = new T.Color(), lin = new Float32Array(col.length), n = col.length / 3;
  for (let i = 0; i < col.length; i += 3) { c.setRGB(col[i] / 255, col[i + 1] / 255, col[i + 2] / 255, T.SRGBColorSpace); lin.set([c.r, c.g, c.b], i); }
  g.setAttribute('position', new T.BufferAttribute(Float32Array.from(bytes(m.position, Int16Array), (v) => v / 32767 * m.size), 3));
  g.setAttribute('normal', new T.BufferAttribute(bytes(m.normal, Int8Array), 3, true));
  g.setAttribute('color', new T.BufferAttribute(lin, 3));
  if (m.uv1) {                                                              // a room: the surface repeats, and the light has a picture of its own
    g.setAttribute('uv', new T.BufferAttribute(Float32Array.from(bytes(m.uv, Int16Array), (v) => v / 32767 * 8), 2));
    g.setAttribute('uv1', new T.BufferAttribute(Float32Array.from(bytes(m.uv1, Uint16Array), (v) => v / 65535), 2));
  } else if (m.uv) g.setAttribute('uv', new T.BufferAttribute(Float32Array.from(bytes(m.uv, Uint16Array), (v) => v / 65535), 2));
  g.setIndex(new T.BufferAttribute(bytes(m.index, n < 65536 ? Uint16Array : Uint32Array), 1));
  return g;
}
