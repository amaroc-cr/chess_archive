# Rachel Whiteread, Modern Chess Set (2005): doll's-house furniture.
# Run inside Blender. Builds 32 objects in a "Whiteread" collection, named by start square
# (wr_w_a1 ... wr_b_h8). Each is one mesh with:
#   "Col"  per-corner colour (painted per part, with patterns for fabrics), and
#   "_mat" per-point material kind: 0 matt paint, 1 gloss enamel/plastic, 2 chrome/steel, 3 fabric, 4 wood.
# Fronts face -Y (towards White's side); the game turns Black's pieces round.
import bpy, bmesh, math, random
from mathutils import Matrix, Vector, Euler

PAINT, GLOSS, CHROME, FABRIC, WOOD = 0, 1, 2, 3, 4

def lin(h):
    h = h.lstrip('#')
    if len(h) == 3: h = ''.join(ch * 2 for ch in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1.0,)

class P:
    """One piece: a bmesh plus helpers that add coloured parts."""
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.mat = self.bm.verts.layers.float.new("_mat")

    def _paint(self, before, col, mat, smooth=False, pattern=None):
        c0 = lin(col) if isinstance(col, str) else col
        for f in self.bm.faces:
            if f in before: continue
            c = pattern(f.calc_center_median(), f.normal) if pattern else c0
            for l in f.loops: l[self.col] = c
            for v in f.verts: v[self.mat] = mat
            f.smooth = smooth

    def box(self, x, y, z0, w, d, h, col, mat=PAINT, bev=0.008, rot=(0, 0, 0), cuts=0, pattern=None, seg=2):
        before = set(self.bm.faces)
        M = Matrix.Translation((x, y, z0 + h / 2)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((w, d, h, 1))
        r = bmesh.ops.create_cube(self.bm, size=1, matrix=M)
        vs = r["verts"]
        if cuts:
            # patterned upholstery: an even grid, then rounded like a cushion (no bevel ring of thin faces)
            es = list({e for v in vs for e in v.link_edges})
            bmesh.ops.subdivide_edges(self.bm, edges=es, cuts=cuts, use_grid_fill=True)
            if bev > 0:
                R = Euler(rot).to_matrix(); Ri = R.transposed(); c0 = Vector((x, y, z0 + h / 2))
                rad = min(bev, w / 3, d / 3, h / 3); half = Vector((w / 2 - rad, d / 2 - rad, h / 2 - rad))
                for v in {v for f in self.bm.faces if f not in before for v in f.verts}:
                    q = Ri @ (v.co - c0)
                    k = Vector((max(-half.x, min(half.x, q.x)), max(-half.y, min(half.y, q.y)), max(-half.z, min(half.z, q.z))))
                    off = q - k
                    if off.length > 1e-9: v.co = c0 + R @ (k + off.normalized() * rad)
        elif bev > 0:
            es = list({e for v in vs for e in v.link_edges})
            bmesh.ops.bevel(self.bm, geom=vs + es, offset=min(bev, w / 3, d / 3, h / 3), segments=seg, affect='EDGES', profile=0.5)
        self._paint(before, col, mat, smooth=bev > 0.015 or (cuts and bev > 0), pattern=pattern)

    def cyl(self, x, y, z0, r, h, col, mat=PAINT, r2=None, seg=24, rot=None, smooth=True, caps=True):
        before = set(self.bm.faces)
        R = Euler(rot).to_matrix().to_4x4() if rot else Matrix()
        M = Matrix.Translation((x, y, z0)) @ R @ Matrix.Translation((0, 0, h / 2))
        bmesh.ops.create_cone(self.bm, cap_ends=caps, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=M)
        self._paint(before, col, mat, smooth=smooth)
        if smooth:
            ax = R.to_3x3() @ Vector((0, 0, 1))
            for f in self.bm.faces:
                if f not in before and abs(f.normal.dot(ax)) > 0.99: f.smooth = False

    def lathe(self, x, y, z0, prof, col, mat=PAINT, seg=32):
        """Surface of revolution from (radius, height) pairs, bottom to top."""
        before = set(self.bm.faces)
        rings = []
        for (r, z) in prof:
            ring = [self.bm.verts.new((x + r * math.cos(a), y + r * math.sin(a), z0 + z)) for a in [i * math.tau / seg for i in range(seg)]]
            rings.append(ring)
        for ra, rb in zip(rings, rings[1:]):
            for i in range(seg):
                self.bm.faces.new((ra[i], ra[(i + 1) % seg], rb[(i + 1) % seg], rb[i]))
        if prof[0][0] > 0: self.bm.faces.new(list(reversed(rings[0])))
        if prof[-1][0] > 0: self.bm.faces.new(rings[-1])
        self._paint(before, col, mat, smooth=True)

    def rod(self, a, b, r, col, mat=PAINT, seg=8, r2=None):
        a, b = Vector(a), Vector(b); d = b - a
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        before = set(self.bm.faces)
        M = Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, matrix=M)
        self._paint(before, col, mat, smooth=True)

    def ball(self, c, s, col, mat=PAINT, seg=16, pattern=None):
        before = set(self.bm.faces)
        M = Matrix.Translation(c) @ Matrix.Diagonal((s[0], s[1], s[2], 1))
        bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=max(6, seg // 2), radius=1, matrix=M)
        self._paint(before, col, mat, smooth=True, pattern=pattern)

    def ring(self, x, y, z, R, r, col, mat=PAINT, seg=24, rot=None):
        """A torus made of short rods."""
        Rm = Euler(rot).to_matrix() if rot else Matrix.Identity(3)
        pts = [Vector((x, y, z)) + Rm @ Vector((R * math.cos(a), R * math.sin(a), 0)) for a in [i * math.tau / seg for i in range(seg + 1)]]
        for a, b in zip(pts, pts[1:]): self.rod(a, b, r, col, mat, seg=6)

    def legs4(self, w, d, h, r, col, mat=WOOD, inset=0.03, splay=0.0, z0=0, taper=0.7):
        for sx in (-1, 1):
            for sy in (-1, 1):
                top = (sx * (w / 2 - inset), sy * (d / 2 - inset), z0 + h)
                bot = (top[0] + sx * splay, top[1] + sy * splay, z0)
                self.rod(bot, top, r * taper, col, mat, r2=r)

    def knob(self, x, y, z, r, col='#1d1d1f', mat=GLOSS, depth=0.022):
        self.cyl(x, y, z, r, depth, col, mat, rot=(math.pi / 2, 0, 0), seg=16)
        self.cyl(x, y - depth, z, r * 0.25, 0.006, '#e8e8e8', PAINT, rot=(math.pi / 2, 0, 0), seg=8)

# ---- fabric patterns (colour from a face's position) ----
def dots(base, dot, spacing=0.045, rad=0.012):
    b, d = lin(base), lin(dot)
    def f(c, n):
        ax = max(range(3), key=lambda i: abs(n[i]))
        u, v = [c[i] for i in range(3) if i != ax]
        col_i = math.floor(u / spacing); du = (u / spacing) % 1 - 0.5; dv = (v / spacing + (0.5 if col_i % 2 else 0)) % 1 - 0.5
        return d if (du * du + dv * dv) ** 0.5 * spacing < rad else b
    return f

def floral(cols, seed, cell=0.035):
    L = [lin(c) for c in cols]
    def f(c, n):
        k = (int(math.floor(c.x / cell)) * 73856093) ^ (int(math.floor(c.y / cell)) * 19349663) ^ (int(math.floor(c.z / cell)) * 83492791) ^ seed
        return L[(k >> 3) % len(L)]
    return f

def stripes(a, b, period=0.03, axis=0):
    A, Bc = lin(a), lin(b)
    return lambda c, n: A if int(math.floor(c[axis] / period)) % 2 else Bc

def checks(a, b, period=0.03):
    A, Bc = lin(a), lin(b)
    return lambda c, n: A if (int(math.floor(c.x / period)) + int(math.floor(c.y / period)) + int(math.floor(c.z / period))) % 2 else Bc

WHITE_C, CREAM, STEEL, BLACK = '#f3f0e8', '#efe6d0', '#b9bdc2', '#1d1d1f'

# ================= White: the kitchen =================
def sink_unit(body, doors, seed):
    p = P(); w, d, h = 0.74, 0.44, 0.52
    p.box(0, 0.01, 0, w - 0.05, d - 0.08, 0.055, '#2a2a2a', PAINT, bev=0.004)          # recessed plinth
    p.box(0, 0, 0.055, w, d, h - 0.055, body, GLOSS, bev=0.006)
    for sx in (-1, 1):                                                                   # two panelled doors
        cx = sx * w / 4
        p.box(cx, -d / 2 - 0.004, 0.08, w / 2 - 0.03, 0.012, h - 0.15, doors, GLOSS, bev=0.006)
        p.box(cx, -d / 2 - 0.011, 0.11, w / 2 - 0.09, 0.006, h - 0.21, doors, GLOSS, bev=0.004)
        p.box(sx * 0.035, -d / 2 - 0.022, h - 0.17, 0.014, 0.014, 0.1, STEEL, CHROME, bev=0.005)
    p.box(0, 0, h, w + 0.025, d + 0.025, 0.035, STEEL, CHROME, bev=0.008)                # steel top
    p.box(0, d / 2 - 0.02, h + 0.035, w + 0.025, 0.02, 0.05, STEEL, CHROME, bev=0.006)   # upstand
    p.box(-0.14, 0.0, h + 0.012, 0.3, 0.27, 0.024, '#8a9096', CHROME, bev=0.008)         # basin
    p.cyl(-0.14, 0.0, h + 0.034, 0.016, 0.004, '#333', PAINT)                            # plug hole
    for k in range(7): p.box(0.2, -0.11 + k * 0.037, h + 0.035, 0.22, 0.012, 0.006, '#c8ccd0', CHROME, bev=0.002)  # drainer ribs
    for sx in (-0.07, -0.21):                                                            # pillar taps
        p.cyl(-0.14 + (sx + 0.14), 0.15, h + 0.035, 0.014, 0.05, STEEL, CHROME)
        p.cyl(-0.14 + (sx + 0.14), 0.15, h + 0.085, 0.022, 0.016, '#e8e8e8', GLOSS, seg=6)
    p.rod((-0.14, 0.17, h + 0.035), (-0.14, 0.17, h + 0.13), 0.011, STEEL, CHROME)       # swan-neck spout
    p.rod((-0.14, 0.17, h + 0.13), (-0.14, 0.08, h + 0.11), 0.009, STEEL, CHROME)
    return p

def ironing_board(cover, pattern):
    p = P(); L, W, H = 0.66, 0.2, 0.42
    p.box(-0.06, 0, H - 0.008, L - 0.13, W, 0.012, '#cfcfcf', CHROME, bev=0.003)
    p.box(-0.06, 0, H + 0.004, L - 0.12, W + 0.01, 0.02, cover, FABRIC, bev=0.008, cuts=20, pattern=pattern)
    p.cyl(L / 2 - 0.13, 0, H + 0.004, W / 2 + 0.005, 0.02, cover, FABRIC, seg=28, smooth=False)
    p.box(-L / 2 + 0.035, 0, H + 0.024, 0.11, 0.17, 0.01, STEEL, CHROME, bev=0.003)       # iron rest
    for s in (-1, 1):                                                                     # X legs with rubber feet
        p.rod((-0.2, s * 0.085, 0.012), (0.15, s * 0.07, H - 0.01), 0.009, STEEL, CHROME)
        p.rod((0.15, s * 0.085, 0.012), (-0.2, s * 0.07, H - 0.01), 0.009, STEEL, CHROME)
    p.rod((-0.2, -0.1, 0.012), (-0.2, 0.1, 0.012), 0.012, '#222', GLOSS)
    p.rod((0.15, -0.1, 0.012), (0.15, 0.1, 0.012), 0.012, '#222', GLOSS)
    # the iron on its rest
    p.lathe(-L / 2 + 0.035, 0, H + 0.03, [(0.045, 0), (0.05, 0.01), (0.045, 0.028), (0.0, 0.03)], '#d8d4cc', GLOSS, seg=20)
    p.rod((-L / 2 + 0.005, 0, H + 0.065), (-L / 2 + 0.07, 0, H + 0.065), 0.01, '#2a2a2a', GLOSS)
    p.rod((-L / 2 + 0.005, 0, H + 0.04), (-L / 2 + 0.005, 0, H + 0.065), 0.008, '#2a2a2a', GLOSS)
    p.rod((-L / 2 + 0.07, 0, H + 0.04), (-L / 2 + 0.07, 0, H + 0.065), 0.008, '#2a2a2a', GLOSS)
    return p

def standard_lamp(shade, shade_top_r, pole, pole_mat, base, base_mat, pleats=False, tripod=False):
    p = P(); H = 1.0
    if tripod:
        for k in range(3):
            a = k * math.tau / 3 + 0.5
            p.rod((math.cos(a) * 0.14, math.sin(a) * 0.14, 0.0), (0, 0, 0.16), 0.012, pole, pole_mat)
        p.lathe(0, 0, 0.12, [(0.03, 0), (0.035, 0.03), (0.022, 0.06), (0.0, 0.065)], pole, pole_mat, seg=16)
    else:
        p.lathe(0, 0, 0, [(0.13, 0), (0.13, 0.012), (0.11, 0.03), (0.05, 0.045), (0.03, 0.07), (0.0, 0.075)], base, base_mat)
    p.cyl(0, 0, 0.06, 0.011, H - 0.3, pole, pole_mat, seg=12)
    for z in (0.3, 0.55): p.lathe(0, 0, z, [(0.012, 0), (0.02, 0.012), (0.012, 0.024)], pole, pole_mat, seg=12)   # turned collars
    p.lathe(0, 0, H - 0.26, [(0.0, 0), (0.025, 0.005), (0.03, 0.04), (0.02, 0.06), (0.0, 0.06)], '#d9b060', CHROME, seg=12)  # bulb holder
    p.ball((0, 0, H - 0.17), (0.032, 0.032, 0.04), '#fbf6e4', GLOSS)
    # the shade, with a trim at top and bottom (and ribs for the pleated one)
    p.lathe(0, 0, H - 0.25, [(0.17, 0), (shade_top_r, 0.24), (shade_top_r - 0.004, 0.24), (0.166, 0.0)], shade, FABRIC, seg=48)
    p.ring(0, 0, H - 0.25, 0.171, 0.006, shade, FABRIC, seg=32)
    p.ring(0, 0, H - 0.01, shade_top_r + 0.002, 0.006, shade, FABRIC, seg=32)
    if pleats:
        for k in range(24):
            a = k * math.tau / 24
            p.rod((math.cos(a) * 0.172, math.sin(a) * 0.172, H - 0.25), (math.cos(a) * (shade_top_r + 0.003), math.sin(a) * (shade_top_r + 0.003), H - 0.01), 0.005, shade, FABRIC, seg=5)
    return p

def oven_front(p, w, d, z0, door_col, win_col, handle_z):
    p.box(0, -d / 2 - 0.006, z0, w - 0.05, 0.016, 0.36, door_col, GLOSS, bev=0.008)
    p.box(0, -d / 2 - 0.014, z0 + 0.06, w - 0.15, 0.006, 0.2, '#b9bdc2', CHROME, bev=0.004)      # window frame
    p.box(0, -d / 2 - 0.017, z0 + 0.075, w - 0.18, 0.004, 0.17, win_col, GLOSS, bev=0.003)
    for sx in (-1, 1): p.box(sx * 0.17, -d / 2 - 0.03, handle_z, 0.012, 0.03, 0.012, STEEL, CHROME, bev=0.004)
    p.rod((-0.18, -d / 2 - 0.045, handle_z), (0.18, -d / 2 - 0.045, handle_z), 0.011, STEEL, CHROME)

def cooker_eye_level():
    p = P(); w, d, h = 0.48, 0.42, 0.62
    p.box(0, 0.01, 0, w - 0.04, d - 0.05, 0.05, '#222', PAINT, bev=0.004)
    p.box(0, 0, 0.05, w, d, h - 0.05, WHITE_C, GLOSS, bev=0.012)
    oven_front(p, w, d, 0.07, BLACK, '#2e3a42', 0.41)
    p.box(0, -d / 2 - 0.004, 0.46, w - 0.03, 0.012, 0.12, STEEL, CHROME, bev=0.004)              # control panel
    for i in range(4): p.knob(-0.15 + i * 0.1, -d / 2 - 0.01, 0.52, 0.019)
    p.box(0, 0, h, w + 0.01, d + 0.01, 0.012, '#d8dadc', CHROME, bev=0.003)                      # hob top
    for (x, y) in ((-0.11, -0.08), (0.11, -0.08), (-0.11, 0.09), (0.11, 0.09)):
        p.cyl(x, y, h + 0.012, 0.075, 0.008, '#2a2a2a', PAINT, seg=28)
        for k in range(4):                                                                       # pan supports
            a = k * math.pi / 2 + math.pi / 4
            p.rod((x + math.cos(a) * 0.02, y + math.sin(a) * 0.02, h + 0.024), (x + math.cos(a) * 0.07, y + math.sin(a) * 0.07, h + 0.024), 0.005, '#111', PAINT, seg=5)
        p.cyl(x, y, h + 0.02, 0.022, 0.01, '#555', PAINT, seg=14)
    p.box(0, d / 2 - 0.025, h, w, 0.05, 0.22, BLACK, GLOSS, bev=0.006)                          # back panel
    p.box(0, d / 2 - 0.13, h + 0.2, w, 0.25, 0.1, BLACK, GLOSS, bev=0.012)                      # eye-level grill
    p.box(0, d / 2 - 0.258, h + 0.212, w - 0.06, 0.008, 0.07, STEEL, CHROME, bev=0.003)
    p.rod((-0.16, d / 2 - 0.28, h + 0.25), (0.16, d / 2 - 0.28, h + 0.25), 0.008, STEEL, CHROME)
    return p

def cooker_tall():
    p = P(); w, d, h = 0.5, 0.42, 0.66
    p.box(0, 0.01, 0, w - 0.04, d - 0.05, 0.05, '#222', PAINT, bev=0.004)
    p.box(0, 0, 0.05, w, d, h - 0.05, WHITE_C, GLOSS, bev=0.012)
    oven_front(p, w, d, 0.07, WHITE_C, '#2a3238', 0.45)
    p.box(0, -d / 2 - 0.003, 0.5, w - 0.03, 0.01, 0.1, '#e8e4dc', GLOSS, bev=0.004)
    for i in range(5): p.knob(-0.18 + i * 0.09, -d / 2 - 0.008, 0.55, 0.018)
    p.box(0, 0, h, w + 0.01, d + 0.01, 0.015, BLACK, GLOSS, bev=0.003)                         # black hob
    for (x, y, r) in ((-0.12, -0.09, 0.07), (0.12, -0.09, 0.06), (-0.12, 0.1, 0.06), (0.12, 0.1, 0.07)):
        p.ring(x, y, h + 0.022, r - 0.008, 0.006, '#9aa0a6', CHROME, seg=24)
        p.ring(x, y, h + 0.022, r * 0.55, 0.005, '#9aa0a6', CHROME, seg=18)
        p.cyl(x, y, h + 0.015, r * 0.25, 0.006, '#9aa0a6', CHROME, seg=12)
    p.box(0, d / 2 - 0.025, h, w, 0.05, 0.36, WHITE_C, GLOSS, bev=0.012)                       # splashback
    p.box(0, d / 2 - 0.052, h + 0.17, 0.26, 0.01, 0.13, '#30373c', GLOSS, bev=0.004)            # clock and timer
    p.cyl(-0.06, d / 2 - 0.058, h + 0.235, 0.042, 0.008, '#f4efe0', GLOSS, rot=(math.pi / 2, 0, 0))
    p.rod((-0.06, d / 2 - 0.068, h + 0.235), (-0.06, d / 2 - 0.068, h + 0.27), 0.003, '#111', PAINT, seg=4)
    p.rod((-0.06, d / 2 - 0.068, h + 0.235), (-0.035, d / 2 - 0.068, h + 0.235), 0.003, '#111', PAINT, seg=4)
    p.knob(0.07, d / 2 - 0.058, h + 0.235, 0.02, '#d8d8d8', CHROME)
    p.box(0, d / 2 - 0.025, h + 0.36, w, 0.05, 0.02, STEEL, CHROME, bev=0.005)
    return p

def dustbin():
    p = P()
    p.lathe(0, 0, 0, [(0.105, 0), (0.115, 0.01), (0.12, 0.24), (0.128, 0.25), (0.128, 0.26), (0.11, 0.26)], '#efe4cf', GLOSS)
    for z in (0.06, 0.2): p.ring(0, 0, z, 0.119, 0.007, '#ddd1b8', GLOSS, seg=32)
    p.lathe(0, 0, 0.255, [(0.138, 0), (0.138, 0.02), (0.12, 0.05), (0.07, 0.075), (0.0, 0.08)], '#c8302a', GLOSS)
    p.lathe(0, 0, 0.335, [(0.025, 0), (0.03, 0.02), (0.0, 0.03)], '#a52520', GLOSS, seg=12)
    for s in (-1, 1): p.box(s * 0.12, 0, 0.18, 0.02, 0.05, 0.018, '#a52520', GLOSS, bev=0.006)   # side handles
    return p

def dustpan():
    p = P()
    p.box(0, 0.02, 0, 0.24, 0.22, 0.01, '#4f86cf', GLOSS, bev=0.004)
    p.box(0, 0.125, 0, 0.24, 0.016, 0.1, '#4f86cf', GLOSS, bev=0.005)
    for s in (-1, 1): p.box(s * 0.115, 0.06, 0, 0.01, 0.13, 0.08, '#4f86cf', GLOSS, rot=(0.3, 0, 0), bev=0.003)
    p.rod((0, 0.13, 0.06), (0, 0.32, 0.18), 0.019, '#4f86cf', GLOSS)
    p.ring(0, 0.33, 0.185, 0.018, 0.005, '#4f86cf', GLOSS, rot=(0.0, math.pi / 2, 0), seg=12)
    # brush: wooden back, bristles, handle
    p.box(0, -0.0, 0.03, 0.2, 0.06, 0.03, '#9a6a3c', WOOD, rot=(0.5, 0, 0), bev=0.008)
    for k in range(10): p.box(-0.09 + k * 0.02, -0.018, 0.0, 0.016, 0.04, 0.04, '#e2c888', FABRIC, rot=(0.5, 0, 0), bev=0.002)
    p.rod((0, 0.02, 0.08), (0, -0.02, 0.32), 0.015, '#9a6a3c', WOOD)
    p.ball((0, -0.022, 0.33), (0.022, 0.022, 0.022), '#9a6a3c', WOOD)
    return p

def bucket():
    p = P()
    prof = [(0.095, 0), (0.1, 0.006), (0.13, 0.22), (0.142, 0.232), (0.142, 0.242), (0.124, 0.242), (0.115, 0.04), (0.0, 0.04)]
    p.lathe(0, 0, 0, prof, '#f2d82e', GLOSS)
    for z in (0.08, 0.15): p.ring(0, 0, z, 0.11 + z * 0.13, 0.005, '#e6c820', GLOSS, seg=32)
    p.cyl(0, 0, 0.12, 0.112, 0.008, '#9a8a6a', PAINT, seg=32)          # a little water
    for s in (-1, 1): p.cyl(s * 0.14, 0, 0.21, 0.016, 0.012, '#e6c820', GLOSS, rot=(0, math.pi / 2, 0))
    pts = [(math.cos(a) * 0.145, 0, 0.215 + math.sin(a) * 0.15) for a in [i * math.pi / 10 for i in range(11)]]
    for a, b in zip(pts, pts[1:]): p.rod(a, b, 0.005, '#d0d0d0', CHROME, seg=6)
    p.rod((-0.03, 0, 0.365), (0.03, 0, 0.365), 0.012, '#222', GLOSS)
    return p

def plant_pot():
    p = P()
    p.lathe(0, 0, 0, [(0.13, 0), (0.13, 0.012), (0.09, 0.012)], '#a85a36', PAINT)               # saucer
    p.lathe(0, 0, 0.012, [(0.085, 0), (0.115, 0.17), (0.13, 0.175), (0.13, 0.215), (0.115, 0.215), (0.11, 0.2), (0.0, 0.2)], '#b6603a', PAINT)
    p.cyl(0, 0, 0.195, 0.11, 0.008, '#3f2a1c', PAINT, seg=24)
    # a little rubber plant
    p.rod((0, 0, 0.2), (0.01, 0, 0.36), 0.008, '#3d5a2a', PAINT)
    for k in range(6):
        a = k * 2.4; z = 0.24 + k * 0.022
        p.ball((math.cos(a) * 0.05, math.sin(a) * 0.05, z + 0.02), (0.045, 0.022, 0.01), '#3f6a33', GLOSS, seg=10)
    return p

def washing_bowl():
    p = P()
    p.lathe(0, 0, 0, [(0.11, 0), (0.15, 0.12), (0.16, 0.13), (0.145, 0.13), (0.1, 0.02), (0.0, 0.02)], '#8fd2a0', GLOSS, seg=32)
    p.cyl(0, 0, 0.085, 0.135, 0.005, '#d8efe0', GLOSS, seg=32)                                   # soapy water
    for i, x in enumerate((-0.07, -0.025, 0.02)):                                               # plates on edge
        p.cyl(x, 0.0, 0.11, 0.07, 0.01, '#fbfaf5', GLOSS, seg=28, rot=(0, math.pi / 2 - 0.3, 0), smooth=False)
        p.ring(x, 0.0, 0.11, 0.06, 0.003, '#6a9ad0', GLOSS, seg=20, rot=(0, math.pi / 2 - 0.3, 0))
    p.lathe(0.08, -0.05, 0.02, [(0.03, 0), (0.035, 0.09), (0.03, 0.09), (0.0, 0.03)], '#fbfaf5', GLOSS, seg=16)  # cup
    p.ring(0.115, -0.05, 0.07, 0.016, 0.005, '#fbfaf5', GLOSS, rot=(math.pi / 2, 0, 0), seg=10)
    p.box(-0.02, 0.09, 0.09, 0.06, 0.04, 0.03, '#f0d030', FABRIC, bev=0.008)                     # sponge
    return p

def jug():
    p = P()
    p.lathe(0, 0, 0, [(0.09, 0), (0.1, 0.01), (0.1, 0.07), (0.085, 0.18), (0.075, 0.21), (0.078, 0.22), (0.0, 0.22)], '#f4df7c', GLOSS)
    p.lathe(0, 0, 0.22, [(0.07, 0), (0.06, 0.02), (0.02, 0.03), (0.025, 0.05), (0.0, 0.055)], '#e8cc60', GLOSS, seg=20)
    p.rod((0.07, 0, 0.06), (0.15, 0, 0.17), 0.018, '#f4df7c', GLOSS, r2=0.01)                  # spout
    pts = [(-0.09 - 0.05 * math.sin(t), 0, 0.12 + 0.07 * math.cos(t)) for t in [i * math.pi / 8 for i in range(9)]]
    for a, b in zip(pts, pts[1:]): p.rod(a, b, 0.012, '#e8c868', GLOSS)
    return p

def saucepans():
    p = P()
    p.cyl(0, 0, 0, 0.18, 0.012, '#222', GLOSS, seg=32)
    for i, (r, h) in enumerate(((0.13, 0.08), (0.11, 0.07), (0.09, 0.06))):
        z = 0.012 + i * 0.07
        p.lathe(0, 0, z, [(r - 0.005, 0), (r, 0.005), (r, h), (r - 0.006, h), (r - 0.006, 0.006), (0.0, 0.006)], '#c6cace', CHROME)
        a = i * 2.1
        p.rod((math.cos(a) * r, math.sin(a) * r, z + h - 0.02), (math.cos(a) * (r + 0.14), math.sin(a) * (r + 0.14), z + h - 0.0), 0.012, '#151515', GLOSS)
    p.lathe(0, 0, 0.012 + 2 * 0.07 + 0.06, [(0.092, 0), (0.06, 0.02), (0.0, 0.025)], '#c6cace', CHROME)   # lid
    p.ball((0, 0, 0.012 + 2 * 0.07 + 0.09), (0.018, 0.018, 0.014), '#151515', GLOSS)
    return p

def pedal_bin():
    p = P()
    p.lathe(0, 0, 0, [(0.1, 0), (0.105, 0.01), (0.105, 0.26), (0.0, 0.26)], '#d23a32', GLOSS)
    p.ring(0, 0, 0.012, 0.106, 0.006, '#b8b8b8', CHROME, seg=32)
    p.lathe(0, 0, 0.26, [(0.11, 0), (0.11, 0.015), (0.1, 0.035), (0.0, 0.045)], '#e04a40', GLOSS)
    p.box(0, 0.1, 0.25, 0.06, 0.02, 0.03, '#b8b8b8', CHROME, bev=0.006)                          # hinge
    p.box(0, -0.12, 0.0, 0.07, 0.06, 0.014, '#b8b8b8', CHROME, bev=0.005)                        # pedal
    return p

# ================= Black: the living room =================
def electric_heater():
    p = P(); w, d, h = 0.56, 0.2, 0.44
    p.box(0, 0, 0.02, w, d, h - 0.02, '#efe6d0', GLOSS, bev=0.03)
    p.box(0, -d / 2 - 0.004, 0.07, 0.36, 0.02, 0.28, '#b8b8b8', CHROME, bev=0.012)                # chrome surround
    p.box(0, -d / 2 - 0.01, 0.09, 0.32, 0.02, 0.24, '#d2352a', GLOSS, bev=0.008)                  # glowing panel
    for i in range(6): p.rod((-0.14, -d / 2 - 0.025, 0.11 + i * 0.04), (0.14, -d / 2 - 0.025, 0.11 + i * 0.04), 0.006, '#f2b86a', GLOSS, seg=6)
    for i in range(7): p.rod((-0.15 + i * 0.05, -d / 2 - 0.032, 0.09), (-0.15 + i * 0.05, -d / 2 - 0.032, 0.33), 0.003, '#c8c8c8', CHROME, seg=4)
    for i in range(5): p.box(-0.18 + i * 0.09, -d / 2 - 0.002, h - 0.06, 0.06, 0.01, 0.025, '#c8bfa8', PAINT, bev=0.003)  # vents
    p.knob(0.22, -d / 2 - 0.004, 0.1, 0.018, '#8a7a5a', GLOSS)
    for sx in (-1, 1): p.box(sx * 0.22, 0, 0, 0.06, d + 0.08, 0.025, '#b8b8b8', CHROME, bev=0.008)
    return p

def tv_console():
    p = P(); w, d, h = 0.6, 0.38, 0.44; z = 0.1
    p.legs4(w - 0.06, d - 0.06, z, 0.016, '#4a2e1a', WOOD, splay=0.025)
    p.box(0, 0, z, w, d, h, '#7a4728', WOOD, bev=0.02)
    p.box(-0.08, -d / 2 - 0.004, z + 0.05, 0.37, 0.016, 0.32, '#5a3420', WOOD, bev=0.02)        # screen surround
    p.box(-0.08, -d / 2 - 0.012, z + 0.08, 0.31, 0.01, 0.26, '#2f3a36', GLOSS, bev=0.045)       # curved screen
    p.box(0.2, -d / 2 - 0.004, z + 0.05, 0.14, 0.016, 0.32, '#cdb48a', FABRIC, bev=0.004, cuts=5, pattern=stripes('#cdb48a', '#b49a70', 0.012, 2))
    for i in range(3): p.knob(0.2, -d / 2 - 0.015, z + 0.13 + i * 0.07, 0.022, '#e8dcc0', GLOSS)
    p.box(0, 0, z + h, w - 0.04, d - 0.04, 0.006, '#8a5530', WOOD, bev=0.002)
    return p

def dressing_table():
    p = P(); w, d = 0.62, 0.3; z = 0.38; pink = '#f2c4cf'; pale = '#f8dbe2'; pull = '#d8a2ae'
    for sx in (-1, 1):
        p.box(sx * 0.21, 0, 0.05, 0.18, d - 0.02, z - 0.05, pink, GLOSS, bev=0.006)
        for i in range(3):
            p.box(sx * 0.21, -d / 2 + 0.002, 0.08 + i * 0.1, 0.15, 0.01, 0.08, pale, GLOSS, bev=0.006)
            p.box(sx * 0.21, -d / 2 - 0.006, 0.115 + i * 0.1, 0.05, 0.012, 0.012, pull, GLOSS, bev=0.004)
        for sy in (-1, 1): p.rod((sx * 0.27, sy * 0.11, 0), (sx * 0.27, sy * 0.11, 0.05), 0.013, pull, GLOSS, r2=0.01)
    p.box(0, 0, z, w, d, 0.025, pink, GLOSS, bev=0.008)
    p.box(0, -d / 2 + 0.01, z - 0.06, 0.22, 0.02, 0.05, pale, GLOSS, bev=0.006)                  # centre drawer
    p.box(0, 0.08, z + 0.025, 0.42, 0.05, 0.04, pink, GLOSS, bev=0.008)                          # mirror stand
    p.box(0, 0.095, z + 0.06, 0.38, 0.03, 0.32, pink, GLOSS, bev=0.01)                           # mirror frame
    p.cyl(0, 0.095, z + 0.38, 0.19, 0.03, pink, GLOSS, rot=(math.pi / 2, 0, 0), seg=32)          # arched top
    p.box(0, 0.078, z + 0.08, 0.33, 0.008, 0.29, '#cfe1ea', CHROME, bev=0.003)                  # glass
    p.cyl(0, 0.078, z + 0.38, 0.165, 0.008, '#cfe1ea', CHROME, rot=(math.pi / 2, 0, 0), seg=32)
    # a hand mirror and a powder pot on top
    p.cyl(-0.2, -0.06, z + 0.025, 0.035, 0.03, '#f4e8a8', GLOSS, seg=16)
    p.cyl(0.19, -0.07, z + 0.025, 0.04, 0.008, '#e0b0bc', GLOSS, seg=16)
    return p

def wardrobe():
    p = P(); w, d, h = 0.56, 0.32, 0.92; c = '#ece2c2'; door = '#f4ecd2'; brass = '#c09040'
    p.legs4(w - 0.04, d - 0.04, 0.05, 0.016, '#8c7a5a', WOOD, inset=0.02)
    p.box(0, 0, 0.05, w, d, h - 0.08, c, PAINT, bev=0.006)
    p.box(0, 0, h - 0.035, w + 0.03, d + 0.03, 0.035, c, PAINT, bev=0.012)                         # cornice
    p.box(0, 0, h - 0.05, w + 0.015, d + 0.015, 0.02, c, PAINT, bev=0.006)
    for sx in (-1, 1):
        cx = sx * w / 4
        p.box(cx, -d / 2 - 0.004, 0.08, w / 2 - 0.022, 0.012, h - 0.17, door, PAINT, bev=0.006)
        for zz, hh in ((0.12, 0.3), (0.47, 0.32)):                                                 # raised panels
            p.box(cx, -d / 2 - 0.011, zz, w / 2 - 0.08, 0.006, hh, door, PAINT, bev=0.008)
        p.lathe(sx * 0.03, -d / 2 - 0.012, 0.45, [(0.0, 0), (0.012, 0.0)], brass, CHROME, seg=12)
        p.ball((sx * 0.03, -d / 2 - 0.024, 0.45), (0.013, 0.013, 0.013), brass, CHROME)
    p.box(0, -d / 2 - 0.006, 0.08, w - 0.02, 0.01, 0.06, c, PAINT, bev=0.004)                     # bottom drawer
    p.box(0, -d / 2 - 0.013, 0.1, 0.08, 0.008, 0.016, brass, CHROME, bev=0.003)
    return p

def fridge():
    p = P(); w, d, h = 0.5, 0.42, 1.12
    p.box(0, 0.01, 0, w - 0.04, d - 0.05, 0.045, '#333', PAINT, bev=0.004)
    for k in range(6): p.box(-0.18 + k * 0.072, -d / 2 + 0.012, 0.012, 0.04, 0.01, 0.02, '#555', PAINT, bev=0.002)   # kick grille
    p.box(0, 0, 0.045, w, d, h - 0.045, '#f6f4ee', GLOSS, bev=0.06, seg=4)
    p.box(0, -d / 2 + 0.005, 0.09, w - 0.03, 0.01, h - 0.42, '#f6f4ee', GLOSS, bev=0.012)              # main door
    p.box(0, -d / 2 + 0.005, h - 0.31, w - 0.03, 0.01, 0.26, '#f6f4ee', GLOSS, bev=0.012)               # freezer door
    p.box(0.195, -d / 2 - 0.01, 0.15, 0.028, 0.02, h - 0.55, '#3a62b0', GLOSS, bev=0.01)               # blue handle strip
    p.box(0.195, -d / 2 - 0.01, h - 0.28, 0.028, 0.02, 0.16, '#3a62b0', GLOSS, bev=0.01)
    p.box(-0.1, -d / 2 - 0.004, h - 0.36, 0.16, 0.008, 0.035, '#c8ccd0', CHROME, bev=0.004)            # badge
    for z in (0.12, h - 0.2): p.box(-0.22, -d / 2 - 0.004, z, 0.02, 0.012, 0.06, '#c8ccd0', CHROME, bev=0.004)  # hinges
    return p

def writing_desk():
    p = P(); w, d, z = 0.54, 0.3, 0.4; c = '#f3f0ea'
    p.legs4(w, d, z - 0.08, 0.016, '#e8e4dc', PAINT, inset=0.025, splay=0.015)
    p.box(0, 0, z - 0.09, w, d, 0.09, c, GLOSS, bev=0.006)
    p.box(0, 0, z, w + 0.02, d + 0.02, 0.022, c, GLOSS, bev=0.006)
    for sx in (-1, 0, 1):
        p.box(sx * 0.17, -d / 2 - 0.003, z - 0.08, 0.15, 0.01, 0.065, '#e6e2d8', GLOSS, bev=0.004)
        p.ball((sx * 0.17, -d / 2 - 0.014, z - 0.048), (0.01, 0.01, 0.01), '#c9a24a', CHROME)
    p.box(0, d / 2 - 0.045, z + 0.022, w, 0.09, 0.17, c, GLOSS, bev=0.006)                          # gallery of pigeonholes
    for i in range(5): p.box(-0.21 + i * 0.105, d / 2 - 0.095, z + 0.035, 0.085, 0.01, 0.13, '#cfcac0', PAINT, bev=0.002)
    p.box(-0.12, -0.03, z + 0.022, 0.12, 0.08, 0.008, '#e0d0a8', PAINT, bev=0.002)                   # a letter
    return p

def small_tv():
    p = P(); w, d, h = 0.4, 0.32, 0.32; z = 0.22
    p.legs4(0.28, 0.2, z, 0.012, '#c09040', CHROME, inset=0.0, splay=0.055)
    p.box(0, 0, z, w, d, h, '#8a5530', WOOD, bev=0.03)
    p.box(-0.04, -d / 2 - 0.004, z + 0.035, 0.27, 0.014, 0.25, '#5a3420', WOOD, bev=0.02)
    p.box(-0.04, -d / 2 - 0.012, z + 0.055, 0.23, 0.01, 0.21, '#56675f', GLOSS, bev=0.045)
    for i in range(2): p.knob(0.15, -d / 2 - 0.012, z + 0.11 + i * 0.09, 0.022, '#e8dcc0', GLOSS)
    p.box(0.15, -d / 2 - 0.003, z + 0.03, 0.06, 0.01, 0.04, '#cdb48a', FABRIC, bev=0.003)
    p.ball((0.0, 0.06, z + h), (0.035, 0.035, 0.02), '#2a2a2a', GLOSS)                               # rabbit-ear aerial
    p.rod((0.0, 0.06, z + h), (-0.11, 0.08, z + h + 0.2), 0.005, '#d8d8d8', CHROME)
    p.rod((0.0, 0.06, z + h), (0.12, 0.09, z + h + 0.18), 0.005, '#d8d8d8', CHROME)
    return p

def radiator():
    p = P(); n, h = 9, 0.5
    for i in range(n):
        p.box(-0.32 + i * 0.08, 0, 0.07, 0.06, 0.12, h, '#f4f2ec', GLOSS, bev=0.028, seg=3)
    p.box(0, 0, 0.11, 0.7, 0.05, 0.03, '#e6e3dc', GLOSS, bev=0.012)
    p.box(0, 0, h + 0.02, 0.7, 0.05, 0.03, '#e6e3dc', GLOSS, bev=0.012)
    for sx in (-1, 1): p.box(sx * 0.3, 0, 0, 0.04, 0.16, 0.07, '#d8d5ce', GLOSS, bev=0.008)
    p.cyl(0.36, 0, 0.12, 0.02, 0.06, '#c8c8c8', CHROME, rot=(0, math.pi / 2, 0))                     # valve and pipe
    p.lathe(0.42, 0, 0.1, [(0.0, 0), (0.025, 0.005), (0.025, 0.04), (0.0, 0.045)], '#e0e0e0', CHROME, seg=12)
    p.rod((0.42, 0, 0.0), (0.42, 0, 0.12), 0.014, '#c8c8c8', CHROME)
    return p

def kitchen_chair():
    p = P(); s, z = 0.26, 0.24; c = '#f6f4ef'
    p.legs4(s, s, z, 0.013, c, GLOSS, inset=0.02, splay=0.01)
    for sy in (-1, 1): p.rod((-0.1, sy * 0.1, 0.08), (0.1, sy * 0.1, 0.08), 0.007, c, GLOSS)      # stretchers
    p.box(0, 0, z, s + 0.02, s + 0.02, 0.025, c, GLOSS, bev=0.008)
    for sx in (-1, 1): p.rod((sx * 0.11, 0.115, z), (sx * 0.115, 0.125, z + 0.28), 0.013, c, GLOSS)
    p.box(0, 0.125, z + 0.22, 0.25, 0.018, 0.06, c, GLOSS, bev=0.008)                             # curved crest rail
    for k in range(4): p.rod((-0.075 + k * 0.05, 0.12, z + 0.02), (-0.075 + k * 0.05, 0.125, z + 0.22), 0.006, c, GLOSS)  # spindles
    p.box(0, 0, z + 0.025, 0.22, 0.22, 0.012, '#d03a30', FABRIC, bev=0.008, cuts=4, pattern=checks('#d03a30', '#f6f0e0', 0.028))  # gingham cushion
    return p

def wing_armchair(col):
    p = P(); z = 0.1; buttons = '#2e6aa6'
    p.legs4(0.32, 0.3, z, 0.014, '#3a2a1e', WOOD, inset=0.03, splay=0.035)
    p.box(0, 0, z, 0.36, 0.34, 0.1, col, FABRIC, bev=0.03)
    p.box(0, -0.015, z + 0.1, 0.28, 0.3, 0.055, col, FABRIC, bev=0.026)                           # seat cushion
    p.box(0, 0.14, z + 0.1, 0.36, 0.08, 0.36, col, FABRIC, bev=0.035, rot=(-0.12, 0, 0))
    for (bx, bz) in ((-0.08, 0.32), (0.0, 0.32), (0.08, 0.32), (-0.04, 0.24), (0.04, 0.24), (-0.08, 0.17), (0.0, 0.17), (0.08, 0.17)):
        p.ball((bx, 0.1 - (bz - 0.1) * 0.12, z + bz), (0.011, 0.008, 0.011), buttons, FABRIC, seg=8)   # deep buttoning
    for sx in (-1, 1):
        p.box(sx * 0.16, 0.01, z + 0.1, 0.06, 0.3, 0.1, col, FABRIC, bev=0.026)
        p.cyl(sx * 0.16, -0.14, z + 0.2, 0.032, 0.01, col, FABRIC, rot=(math.pi / 2, 0, 0))         # scrolled arm fronts
        p.box(sx * 0.17, 0.1, z + 0.2, 0.05, 0.13, 0.25, col, FABRIC, bev=0.022)                    # wings
    return p

def dining_chair(col):
    p = P(); s, z = 0.28, 0.22
    p.legs4(s, s, z, 0.015, '#5a3420', WOOD, inset=0.025)
    for sx in (-1, 1): p.rod((sx * 0.115, -0.1, 0.07), (sx * 0.115, 0.1, 0.07), 0.007, '#5a3420', WOOD)
    p.box(0, 0, z, s + 0.02, s + 0.02, 0.06, col, FABRIC, bev=0.024)
    p.box(0, 0.13, z + 0.05, s, 0.05, 0.3, col, FABRIC, bev=0.024, rot=(-0.08, 0, 0))
    p.cyl(0, 0.145, z + 0.33, s / 2, 0.05, col, FABRIC, rot=(math.pi / 2 - 0.08, 0, 0), seg=24)   # rounded top
    for (bx, bz) in ((-0.07, 0.25), (0.07, 0.25), (0.0, 0.2), (-0.07, 0.15), (0.07, 0.15)):
        p.ball((bx, 0.103 - bz * 0.08, z + bz), (0.01, 0.007, 0.01), '#7a2420', FABRIC, seg=8)
    return p

def floral_armchair(seed):
    p = P(); z = 0.06
    pat = floral(['#efe6cf'] * 7 + ['#e8dcc0'] * 3 + ['#c9a65a', '#9e7a3e', '#c96a5a', '#d88a7a', '#7a9a5a', '#5a7a4a'], seed, 0.011)
    p.box(0, 0, 0, 0.36, 0.34, z, '#5a4430', WOOD, bev=0.01)
    p.box(0, 0, z, 0.38, 0.36, 0.14, '#efe6cf', FABRIC, bev=0.035, cuts=24, pattern=pat)
    for k in range(9): p.box(-0.16 + k * 0.04, -0.183, z, 0.035, 0.008, 0.07, '#e8dcc0', FABRIC, bev=0.003)   # pleated skirt
    p.box(0, -0.01, z + 0.14, 0.26, 0.28, 0.06, '#efe6cf', FABRIC, bev=0.028, cuts=20, pattern=pat)
    p.box(0, 0.14, z + 0.14, 0.38, 0.09, 0.27, '#efe6cf', FABRIC, bev=0.04, cuts=24, pattern=pat)
    for sx in (-1, 1): p.box(sx * 0.16, 0.0, z + 0.14, 0.07, 0.34, 0.13, '#efe6cf', FABRIC, bev=0.03, cuts=20, pattern=pat)
    return p

def tulip_chair():
    p = P(); c = '#f8f7f3'
    p.lathe(0, 0, 0, [(0.15, 0), (0.15, 0.008), (0.1, 0.022), (0.03, 0.04), (0.018, 0.08), (0.018, 0.2), (0.06, 0.23), (0.15, 0.25), (0.0, 0.25)], c, GLOSS, seg=40)
    p.lathe(0, 0, 0.25, [(0.145, 0), (0.148, 0.02), (0.14, 0.04), (0.0, 0.045)], '#e05040', FABRIC, seg=32)   # red cushion
    for k in range(17):                                                                            # curved shell back
        a = math.pi * 0.06 + k * math.pi * 0.88 / 16
        x, y = math.cos(a) * 0.155, math.sin(a) * 0.155
        hh = 0.06 + 0.22 * math.sin(a) ** 2
        p.box(x, y, 0.24, 0.034, 0.018, hh, c, GLOSS, rot=(0, 0, a + math.pi / 2), bev=0.008)
    return p

def club_chair(col):
    p = P(); pat = dots(col, '#ffffff', 0.036, 0.008)
    p.box(0, 0, 0, 0.36, 0.34, 0.04, '#2b2b2b', PAINT, bev=0.006)
    for sx in (-1, 1):
        for sy in (-1, 1): p.cyl(sx * 0.15, sy * 0.13, 0.0, 0.014, 0.04, '#c8c8c8', CHROME, seg=10)
    p.box(0, 0, 0.04, 0.38, 0.36, 0.16, col, FABRIC, bev=0.03, cuts=36, pattern=pat)
    p.box(0, 0.14, 0.2, 0.38, 0.08, 0.2, col, FABRIC, bev=0.03, cuts=36, pattern=pat)
    for sx in (-1, 1): p.box(sx * 0.16, 0, 0.2, 0.06, 0.36, 0.09, col, FABRIC, bev=0.025, cuts=30, pattern=pat)
    p.box(0, -0.02, 0.2, 0.26, 0.28, 0.045, col, FABRIC, bev=0.02, cuts=28, pattern=pat)
    return p

def box_chair():
    p = P(); c = '#f0c233'
    p.box(0, 0, 0, 0.28, 0.3, 0.22, c, GLOSS, bev=0.014)
    p.box(0, 0.12, 0.22, 0.28, 0.06, 0.26, c, GLOSS, bev=0.014)
    p.box(0, -0.02, 0.22, 0.24, 0.24, 0.025, '#e4b020', FABRIC, bev=0.008)
    for sx in (-1, 1): p.box(sx * 0.142, 0.0, 0.03, 0.004, 0.22, 0.15, '#e0b020', GLOSS, bev=0.002)   # side panels
    return p

def stool():
    p = P()
    p.legs4(0.24, 0.24, 0.32, 0.015, '#a87848', WOOD, inset=0.03, splay=0.045)
    for sy in (-1, 1):
        p.rod((-0.135, sy * 0.135, 0.1), (0.135, sy * 0.135, 0.1), 0.007, '#a87848', WOOD)
        p.rod((sy * 0.135, -0.135, 0.15), (sy * 0.135, 0.135, 0.15), 0.007, '#a87848', WOOD)
    p.box(0, 0, 0.32, 0.28, 0.28, 0.035, '#a87848', WOOD, bev=0.008)
    p.box(0, 0, 0.355, 0.26, 0.26, 0.03, '#6aa7d2', FABRIC, bev=0.012)
    return p

PIECES = {
    # White: kitchen
    'w_a1': lambda: sink_unit(WHITE_C, '#c9312b', 1),
    'w_b1': lambda: ironing_board('#9ec0e0', stripes('#9ec0e0', '#f4f0e6', 0.03, 1)),
    'w_c1': lambda: standard_lamp('#d9b46a', 0.15, '#8a6a42', WOOD, '#5a3e28', WOOD, tripod=True),
    'w_d1': cooker_eye_level, 'w_e1': cooker_tall,
    'w_f1': lambda: standard_lamp('#f4b9c8', 0.08, '#c8ccd0', CHROME, '#f3f0e8', GLOSS, pleats=True),
    'w_g1': lambda: ironing_board('#f1ede4', floral(['#f1ede4'] * 6 + ['#e8a0a8', '#d88090', '#9ac09a'], 7, 0.012)),
    'w_h1': lambda: sink_unit('#f3f0e8', '#e6b42a', 2),
    'w_a2': dustbin, 'w_b2': dustpan, 'w_c2': bucket, 'w_d2': plant_pot,
    'w_e2': washing_bowl, 'w_f2': jug, 'w_g2': saucepans, 'w_h2': pedal_bin,
    # Black: living room
    'b_a8': electric_heater, 'b_b8': tv_console, 'b_c8': dressing_table, 'b_d8': wardrobe,
    'b_e8': fridge, 'b_f8': writing_desk, 'b_g8': small_tv, 'b_h8': radiator,
    'b_a7': kitchen_chair, 'b_b7': lambda: wing_armchair('#4e98d6'), 'b_c7': lambda: dining_chair('#a3302a'),
    'b_d7': lambda: floral_armchair(3), 'b_e7': tulip_chair, 'b_f7': lambda: club_chair('#d23b3b'),
    'b_g7': box_chair, 'b_h7': stool,
}

def build():
    coll = bpy.data.collections.get("Whiteread") or bpy.data.collections.new("Whiteread")
    if coll.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(coll)
    for o in list(coll.objects): bpy.data.objects.remove(o, do_unlink=True)
    mat = bpy.data.materials.get("WR_VertexColour") or bpy.data.materials.new("WR_VertexColour")
    mat.use_nodes = True
    nt = mat.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    attr = next((n for n in nt.nodes if n.type == "ATTRIBUTE"), None) or nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"; nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.5
    out = {}
    for name, fn in PIECES.items():
        p = fn(); bmesh.ops.recalc_face_normals(p.bm, faces=p.bm.faces)
        me = bpy.data.meshes.new("wr_" + name); p.bm.to_mesh(me); p.bm.free()
        me.color_attributes.active_color = me.color_attributes["Col"]
        o = bpy.data.objects.new("wr_" + name, me); coll.objects.link(o); me.materials.append(mat)
        f, side = "abcdefgh".index(name[2]), name[0]
        back = name[3] in '18'
        o.location = (f * 1.0 - 3.5, (-3.0 if back else -2.0) if side == 'w' else (3.0 if back else 2.0), 0)
        if side == 'b': o.rotation_euler.z = math.pi
        out[name] = len(me.polygons)
    return out

print(build())
