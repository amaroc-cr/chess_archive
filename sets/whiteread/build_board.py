# Rachel Whiteread, Modern Chess Set (2005): the board, modelled after the gallery photos whiteread_ref3/ref6.jpg.
#
#   blender -b --factory-startup --python build_board.py -- [out.glb] [preview.png]
#
# Each square is its own tile (carpet stands proud of the lino) in a mahogany tray that folds
# across the middle on brass hinges. Square textures are composed here from Poly Haven scans
# (CC0, sets/textures/<id>/): the scan gives the pile or weave, recoloured to the colours sampled
# off the photograph; florals take their shapes from the floral jacquard scan. The square map
# (lino or carpet, colours, pattern, marks) is board.squares in sets/sets.json.
# Blender axes: x = file (a..h = -3.5..3.5), y = rank (1..8 = -3.5..3.5), board top at z = 0.
import bpy, bmesh, json, math, os, sys
from mathutils import Matrix, Vector
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TEX = os.path.join(ROOT, 'sets', 'textures')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(HERE, 'board.glb')
PREVIEW = argv[1] if len(argv) > 1 else None

for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)   # no default cube
S = 256                       # pixels per square in the atlas
N = S * 8
rng = np.random.default_rng(23)

sets = json.load(open(os.path.join(ROOT, 'sets', 'sets.json'), encoding='utf-8'))
cfg = next(s for s in sets['sets'] if s['id'] == 'whiteread')['board']
SQ = cfg['squares']

# which scan gives each carpet its pile (default by kind)
KIND_SCAN = {0: 'velour_velvet', 1: 'jersey_melange', 2: 'velour_velvet', 3: 'terry_cloth', 4: 'ribbed_corduroy', 5: 'velour_velvet', 6: 'terry_cloth'}
SQ_SCAN = {'g4': 'hessian_230', 'a8': 'polar_fleece', 'g8': 'polar_fleece', 'd7': 'dirty_carpet', 'f3': 'dirty_carpet', 'c8': 'dirty_carpet'}

# ---------- images ----------
_cache = {}
def scan(id, kind):
    key = (id, kind)
    if key not in _cache:
        img = bpy.data.images.load(os.path.join(TEX, id, f'{id}_{kind}_1k.jpg'))
        img.colorspace_settings.name = 'Non-Color'          # raw stored values, no conversion
        w, h = img.size
        a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a)
        _cache[key] = a.reshape(h, w, 4)[::-1, :, :3].copy()    # top row first
        bpy.data.images.remove(img)
    return _cache[key]

def crop(arr, x0, y0, size, out=S):
    """Bilinear resample of a size x size window (wrapping) to out x out."""
    h, w = arr.shape[:2]
    t = (np.arange(out) + 0.5) * size / out
    xs, ys = (x0 + t) % w, (y0 + t) % h
    x0i, y0i = np.floor(xs).astype(int), np.floor(ys).astype(int)
    fx, fy = (xs - x0i)[None, :, None], (ys - y0i)[:, None, None]
    x1i, y1i = (x0i + 1) % w, (y0i + 1) % h
    a = arr[y0i][:, x0i] * (1 - fx) + arr[y0i][:, x1i] * fx
    b = arr[y1i][:, x0i] * (1 - fx) + arr[y1i][:, x1i] * fx
    return a * (1 - fy) + b * fy

def hexc(h):
    h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)

def lum(rgb): return rgb @ np.array([0.299, 0.587, 0.114], np.float32)

def blur(m, r):
    """Separable box blur, applied twice (close to a gaussian)."""
    if r < 1: return m
    for _ in range(2):
        for ax in (0, 1):
            c = np.cumsum(np.pad(m, [(r + 1, r) if i == ax else (0, 0) for i in range(m.ndim)], mode='edge'), axis=ax)
            m = (np.take(c, np.arange(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, np.arange(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
    return m

def smooth(e0, e1, x): t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

YY, XX = np.mgrid[0:S, 0:S].astype(np.float32) + 0.5
def stroke(points, width):
    """Mask of a polyline drawn with a round brush (points in 0..1 square units)."""
    d = np.full((S, S), 1e9, np.float32)
    pts = np.asarray(points, np.float32) * S
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy + 1e-9
        t = np.clip(((XX - ax) * vx + (YY - ay) * vy) / L2, 0, 1)
        d = np.minimum(d, np.hypot(XX - ax - t * vx, YY - ay - t * vy))
    return smooth(width * S / 2 + 1, width * S / 2 - 1, d)

def disc(cx, cy, rx, ry=None, soft=1.5):
    ry = ry or rx
    d = np.hypot((XX - cx * S) / (rx * S), (YY - cy * S) / (ry * S))
    return smooth(1 + soft / (rx * S), 1 - soft / (rx * S), d)

# ---------- one square ----------
def lino(base, mark):
    col = np.broadcast_to(hexc(base), (S, S, 3)).copy()
    cloud = blur(rng.standard_normal((S, S)).astype(np.float32), 18); cloud /= np.abs(cloud).max() + 1e-6
    col *= (1 + cloud * 0.025)[..., None]
    col *= (1 + rng.standard_normal((S, S)).astype(np.float32) * 0.006)[..., None]
    rough = np.full((S, S), 0.36, np.float32)
    dark = hexc(base) * 0.55
    if mark == 'stain':
        m = sum(disc(0.35 + rng.random() * 0.3, 0.35 + rng.random() * 0.3, 0.05 + rng.random() * 0.08, 0.03 + rng.random() * 0.05, 6) for _ in range(3))
        m = np.clip(blur(m, 4), 0, 1) * 0.22
    elif mark == 'ghost':
        x0, y0, x1, y1 = 0.22, 0.28, 0.72, 0.7
        m = stroke([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], 0.012) * 0.3
    elif mark == 'ring':
        cx, cy, r = 0.35 + rng.random() * 0.3, 0.35 + rng.random() * 0.3, 0.09 + rng.random() * 0.05
        m = smooth(0.016 * S, 0.006 * S, np.abs(np.hypot(XX - cx * S, YY - cy * S) - r * S)) * 0.35
    elif mark == 'spots':
        m = np.clip(sum(disc(0.15 + rng.random() * 0.7, 0.15 + rng.random() * 0.7, 0.015 + rng.random() * 0.02) for _ in range(6)), 0, 1)
        col = col * (1 - m[..., None] * 0.5) + m[..., None] * 0.5   # pale spots
        rough = np.maximum(rough, m * 0.7); m = None
    else: m = None
    if m is not None:
        col = col * (1 - m[..., None]) + dark * m[..., None]; rough = np.maximum(rough, m * 1.5)
    nrm = np.broadcast_to(np.array([0.5, 0.5, 1.0], np.float32), (S, S, 3)).copy()
    return col, nrm, rough

def carpet(sq, kind, ground, a=None, b=None, mark=None):
    g = hexc(ground); a = hexc(a) if a else np.clip(g * 1.35, 0, 1); b = hexc(b) if b else g * 0.65
    soft = 0.4 if kind == 1 else 0.6                                  # pull the accents toward the ground: quieter patterns
    a = g + (a - g) * soft; b = g + (b - g) * soft
    id = SQ_SCAN.get(sq, KIND_SCAN[kind])
    size = {'hessian_230': 260, 'ribbed_corduroy': 300, 'terry_cloth': 220, 'jersey_melange': 260, 'curly_teddy_natural': 340,
            'polar_fleece': 300, 'velour_velvet': 320, 'dirty_carpet': 300, 'wool_boucle': 240}[id]
    ox, oy = rng.random() * 1024, rng.random() * 1024
    diff, nor, rgh = crop(scan(id, 'diff'), ox, oy, size), crop(scan(id, 'nor_gl'), ox, oy, size), crop(scan(id, 'rough'), ox, oy, size)[..., 0]
    L = lum(diff); Lr = L / (L.mean() + 1e-6)
    pile = np.clip(1 + (Lr - 1) * 0.9, 0.55, 1.4)[..., None]          # the scan's light and shade
    if kind == 1:                                                     # fleck: the scan's yarns remapped to three colours
        lo, hi = np.percentile(L, 28), np.percentile(L, 74)
        t = blur(L, 0)
        col = np.where((t < lo)[..., None], b, np.where((t > hi)[..., None], a, g))
        col = blur(col, 0) * np.clip(1 + (Lr - 1) * 0.35, 0.8, 1.2)[..., None]
    else:
        col = g * pile
        if kind in (2, 5):                                            # florals take their shapes from the jacquard scan
            jac = lum(crop(scan('floral_jacquard', 'diff'), rng.random() * 1024, rng.random() * 1024, 230 if kind == 2 else 300))
            jn = (jac - jac.mean()) / (jac.std() + 1e-6)
            m = smooth(0.0, 0.7, blur(jn, 1)); heart = smooth(1.3, 1.9, blur(jn, 1))
            col = col * (1 - m[..., None]) + (a * pile) * m[..., None]
            col = col * (1 - heart[..., None]) + (b * pile) * heart[..., None]
            if kind == 5:                                             # a border band along one edge
                band = ((YY > 0.72 * S) & (YY < 0.92 * S)).astype(np.float32)
                dots = np.clip(sum(disc(0.06 + k * 0.11, 0.82, 0.035) for k in range(9)), 0, 1) * band
                col = col * (1 - band[..., None]) + (a * pile) * band[..., None]
                col = col * (1 - dots[..., None]) + (b * pile) * dots[..., None]
        elif kind == 3:                                               # spirals in a broad woven stroke
            m = np.zeros((S, S), np.float32)
            for i in range(-1, 3):
                for j in range(-1, 3):
                    cx, cy, sgn = 0.08 + 0.55 * i + (0.27 if j % 2 else 0), 0.25 + 0.5 * j, 1 if (i + j) % 2 else -1
                    ts = np.arange(0.5, 3.2 * math.pi, 0.12)
                    m = np.maximum(m, stroke([(cx + math.cos(sgn * t) * 0.024 * t, cy + math.sin(sgn * t) * 0.024 * t) for t in ts], 0.06))
            col = col * (1 - m[..., None]) + (b * pile) * m[..., None]
    if mark == 'x':
        m = np.maximum(stroke([(0.3, 0.3), (0.68, 0.62)], 0.04), stroke([(0.66, 0.28), (0.36, 0.66)], 0.04))
        m = np.maximum(m, disc(0.72, 0.7, 0.035)) * 0.85
        col = col * (1 - m[..., None]) + np.array([0.24, 0.12, 0.08], np.float32) * m[..., None]
    elif mark == 'dent':
        ts = np.linspace(math.pi * 1.05, math.pi * 1.95, 30)
        m = blur(stroke([(0.5 + math.cos(t) * 0.2, 0.55 + math.sin(t) * 0.2) for t in ts], 0.035), 2) * 0.55
        col = col * (1 - m[..., None]) + np.array([0.36, 0.34, 0.38], np.float32) * m[..., None]
    return np.clip(col, 0, 1), nor, np.clip(np.maximum(rgh, 0.8), 0, 1)

# ---------- colour: the photos' gallery light is warm and dim, so colours follow ref1/ref6: rich but not neon,
# kept between a floor and a ceiling so both the dark and the white furniture stay easy to see ----------
import colorsys
def vivid(hx, ground=True):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s_, v = colorsys.rgb_to_hsv(r, g, b)
    s_ = min(0.78, s_ * 1.22 + 0.03)
    v = min(0.84, max(0.26, v * 0.86)) if ground else min(0.9, max(0.14, v * 0.86))
    r, g, b = colorsys.hsv_to_rgb(h, s_, v)
    return '#%02x%02x%02x' % tuple(round(c * 255) for c in (r, g, b))
for k, spec in SQ.items():
    if spec[0] == 'l': SQ[k] = ['l', vivid(spec[1])]
    else: SQ[k] = ['c', spec[1], vivid(spec[2])] + [vivid(c, False) for c in spec[3:5] if c]

# ---------- the atlas ----------
color = np.zeros((N, N, 3), np.float32); normal = np.zeros((N, N, 3), np.float32); rough = np.zeros((N, N), np.float32)
IS_CARPET = {}
for f in range(8):
    for r in range(8):
        sq = 'abcdefgh'[f] + str(r + 1); spec = SQ[sq]
        if spec[0] == 'l': c, n, ro = lino(spec[1], spec[2] if len(spec) > 2 else None); IS_CARPET[sq] = False
        else: c, n, ro = carpet(sq, *spec[1:]); IS_CARPET[sq] = True
        e = np.ones((S, S), np.float32); e[:2, :] = e[-2:, :] = 0.8; e[:, :2] = e[:, -2:] = 0.8   # cut edge
        y0, x0 = (7 - r) * S, f * S                                    # rank 8 at the top of the image
        color[y0:y0 + S, x0:x0 + S] = c * e[..., None]; normal[y0:y0 + S, x0:x0 + S] = n; rough[y0:y0 + S, x0:x0 + S] = ro

def to_image(name, arr, non_color):
    img = bpy.data.images.new(name, N, N, alpha=False)
    if non_color: img.colorspace_settings.name = 'Non-Color'
    px = np.ones((N, N, 4), np.float32); px[..., :arr.shape[2]] = arr
    img.pixels.foreach_set(px[::-1].ravel()); img.file_format = 'JPEG'; img.pack()
    return img

orm = np.stack([np.ones_like(rough), rough, np.zeros_like(rough)], -1)   # glTF: G roughness, B metal
img_col = to_image('wr_board_color', color, False)
img_nrm = to_image('wr_board_normal', normal, True)
img_orm = to_image('wr_board_orm', orm, True)

# mahogany: the oak veneer scan, darkened and reddened
if True:
    img = bpy.data.images.load(os.path.join(TEX, 'fine_grained_wood_diff_1k.jpg')); img.colorspace_settings.name = 'Non-Color'
    w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); oak = a.reshape(h, w, 4)[::-1, :, :3]
Lw = lum(oak); Lw = Lw / Lw.mean()
maho = np.clip(hexc('#5a2a18')[None, None, :] * np.clip(1 + (Lw - 1) * 1.4, 0.5, 1.6)[..., None], 0, 1)
wimg = bpy.data.images.new('wr_mahogany', maho.shape[1], maho.shape[0], alpha=False)
px = np.ones(maho.shape[:2] + (4,), np.float32); px[..., :3] = maho; wimg.pixels.foreach_set(px[::-1].ravel()); wimg.file_format = 'JPEG'; wimg.pack()

# ---------- materials ----------
def principled(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree, next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')

def tile_material():
    m, nt, bs = principled('wr_tiles')
    tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = img_col; nt.links.new(tc.outputs['Color'], bs.inputs['Base Color'])
    to = nt.nodes.new('ShaderNodeTexImage'); to.image = img_orm
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], bs.inputs['Roughness']); nt.links.new(sep.outputs['Blue'], bs.inputs['Metallic'])
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img_nrm
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.0
    nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    return m

def wood_material():
    m, nt, bs = principled('wr_mahogany')
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = wimg; nt.links.new(t.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.3
    return m

def flat_material(name, col, rough=0.5, metal=0.0):
    m, nt, bs = principled(name)
    bs.inputs['Base Color'].default_value = tuple(float(v) ** 2.2 for v in hexc(col)) + (1,)
    bs.inputs['Roughness'].default_value = rough; bs.inputs['Metallic'].default_value = metal
    return m

# ---------- geometry ----------
coll = bpy.data.collections.get('WhitereadBoard') or bpy.data.collections.new('WhitereadBoard')
if coll.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(coll)
for o in list(coll.objects): bpy.data.objects.remove(o, do_unlink=True)

def obj(name, bm, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(name, me); coll.objects.link(o); return o

T = cfg.get('thickness', 0.3); FW = cfg['frame']['width']; LIP = cfg['frame']['lip']
INNER = 4 + cfg.get('border', 0); OUTER = INNER + FW
LINO_TOP, PILE = 0.006, cfg.get('pile', 0.024)

# tiles: one mesh, each tile's top mapped to its atlas cell and its sides to that cell's edge
bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
half = 0.497
for f in range(8):
    for r in range(8):
        sq = 'abcdefgh'[f] + str(r + 1); top = PILE if IS_CARPET[sq] else LINO_TOP
        cx, cy = f - 3.5, r - 3.5
        u0, u1 = (f + 0.01) / 8, (f + 0.99) / 8; v0, v1 = (r + 0.01) / 8, (r + 0.99) / 8
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']:
            v.co.x = cx + math.copysign(half, v.co.x); v.co.y = cy + math.copysign(half, v.co.y)
            v.co.z = top if v.co.z > 0 else -0.002
        for fc in {f2 for v in res['verts'] for f2 in v.link_faces}:
            n = fc.normal
            for lp in fc.loops:
                x, y, z = lp.vert.co
                fx, fy = (x - cx + 0.5), (y - cy + 0.5)                   # 0..1 across the tile
                if n.z > 0.5: uv = (u0 + fx * (u1 - u0), v0 + fy * (v1 - v0))
                elif abs(n.x) > 0.5: uv = (u0 + (0.97 if n.x > 0 else 0.03) * (u1 - u0), v0 + fy * (v1 - v0))
                elif abs(n.y) > 0.5: uv = (u0 + fx * (u1 - u0), v0 + (0.97 if n.y > 0 else 0.03) * (v1 - v0))
                else: uv = (u0 + 0.5 * (u1 - u0), v0 + 0.5 * (v1 - v0))
                lp[uvl].uv = uv
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
tiles = obj('wr_tiles', bm, [tile_material()])

wood = wood_material()
def wood_box(name, x, y, z0, w, d, h, bev=0.02):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']: v.co.x = x + v.co.x * w; v.co.y = y + v.co.y * d; v.co.z = z0 + (v.co.z + 0.5) * h
    bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges), offset=min(bev, h / 3, w / 3, d / 3), segments=3, affect='EDGES', profile=0.5)
    for fc in bm.faces:                                               # planar grain along the longer side
        fc.smooth = True
        for lp in fc.loops:
            p = lp.vert.co; along = p.x if w >= d else p.y
            lp[uvl].uv = (along * 0.18 + 0.5, (p.z * 0.6 + (p.y if w >= d else p.x) * 0.5) * 0.18 + 0.5)
    return obj(name, bm, [wood])

wood_box('wr_slab', 0, 0, -T - 0.002, OUTER * 2, OUTER * 2, T, 0.03)
h = T + LIP
wood_box('wr_rail_n', 0, INNER + FW / 2, LIP - h, OUTER * 2, FW, h, 0.018)
wood_box('wr_rail_s', 0, -INNER - FW / 2, LIP - h, OUTER * 2, FW, h, 0.018)
wood_box('wr_rail_e', INNER + FW / 2, 0, LIP - h, FW, INNER * 2, h, 0.018)
wood_box('wr_rail_w', -INNER - FW / 2, 0, LIP - h, FW, INNER * 2, h, 0.018)

# the fold: a dark seam across the middle of the tray and a brass piano hinge on each side
seam = flat_material('wr_seam', '#140a06', 0.9)
bm = bmesh.new(); res = bmesh.ops.create_cube(bm, size=1.0)
for v in res['verts']: v.co.x *= OUTER * 2 + 0.004; v.co.y *= 0.012; v.co.z = (v.co.z + 0.5) * (h + 0.004) + LIP - h - 0.002
obj('wr_seam', bm, [seam])
brass = flat_material('wr_brass', '#c9a050', 0.32, 1.0)
for sx in (-1, 1):
    bm = bmesh.new(); res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']: v.co.x = sx * (OUTER + 0.006) + v.co.x * 0.012; v.co.y *= 0.72; v.co.z = LIP - h / 2 + v.co.z * min(0.16, h * 0.7)
    bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges), offset=0.004, segments=2, affect='EDGES')
    knuckles = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.013, radius2=0.013, depth=0.74,
                                     matrix=Matrix.Translation((sx * (OUTER + 0.016), 0, LIP - h / 2)) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
    for fc in bm.faces: fc.smooth = True
    obj(f'wr_hinge_{"e" if sx > 0 else "w"}', bm, [brass])

# ---------- preview ----------
if PREVIEW:
    sc = bpy.context.scene
    try: sc.render.engine = 'BLENDER_EEVEE'
    except TypeError: sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
    w = bpy.data.worlds.new('w'); sc.world = w
    bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None) if w.node_tree else None
    if bg: bg.inputs[0].default_value = (0.42, 0.45, 0.48, 1); bg.inputs[1].default_value = 1.0
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.2; sun.rotation_euler = (0.6, 0.15, 2.4)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 50
    # roughly the photograph: from the a1 corner, high, looking across to h8
    cam.location = (-6.2, -12.5, 9.5)
    d = Vector((0.3, 0.3, -0.6)) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = PREVIEW
    bpy.ops.render.render(write_still=True)

# ---------- export (glTF is Y-up: Blender y becomes -z, so rank 1 lands at +z as the game expects) ----------
bpy.ops.object.select_all(action='DESELECT')
for o in coll.objects: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_format='GLB', export_yup=True, export_apply=True,
                          export_image_format='JPEG', export_jpeg_quality=88, export_materials='EXPORT')
print('BOARD', OUT, os.path.getsize(OUT))
