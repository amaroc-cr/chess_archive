# Rachel Whiteread, Modern Chess Set (2005): doll's-house furniture.
# Run inside Blender. Builds 32 objects in a "Whiteread" collection, named by start square
# (w_a1 ... b_h8), each one mesh with a per-face colour attribute "Col".
# Fronts face -Y (towards White's side); the game turns Black's pieces round.
import bpy, bmesh, math, random
from mathutils import Matrix, Vector, Euler

def lin(h):
    h = h.lstrip('#')
    if len(h) == 3: h = ''.join(ch * 2 for ch in h)
    c =[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1.0,)

class P:
    """One piece: a bmesh plus helpers that add coloured parts."""
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
    def _paint(self, before, col, smooth=False, jitter=None):
        for f in self.bm.faces:
            if f in before: continue
            c = col
            if jitter: c = jitter()
            for l in f.loops: l[self.col] = c
            f.smooth = smooth
    def box(self, x, y, z0, w, d, h, col, bev=0.008, rot=(0, 0, 0), jitter=None):
        before = set(self.bm.faces)
        M = Matrix.Translation((x, y, z0 + h / 2)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((w, d, h, 1))
        r = bmesh.ops.create_cube(self.bm, size=1, matrix=M)
        if bev > 0:
            vs = r["verts"]; es = list({e for v in vs for e in v.link_edges})
            bmesh.ops.bevel(self.bm, geom=vs + es, offset=min(bev, w / 3, d / 3, h / 3), segments=2, affect='EDGES', profile=0.5)
        self._paint(before, lin(col) if isinstance(col, str) else col, jitter=jitter)
    def cyl(self, x, y, z0, r, h, col, r2=None, seg=24, rot=None, smooth=True, caps=True):
        before = set(self.bm.faces)
        R = Euler(rot).to_matrix().to_4x4() if rot else Matrix()
        M = Matrix.Translation((x, y, z0)) @ R @ Matrix.Translation((0, 0, h / 2))
        bmesh.ops.create_cone(self.bm, cap_ends=caps, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=M)
        self._paint(before, lin(col), smooth=smooth)
        if smooth:   # keep caps flat
            for f in self.bm.faces:
                if f not in before and abs(f.normal.dot(R.to_3x3() @ Vector((0, 0, 1)))) > 0.99: f.smooth = False
    def rod(self, a, b, r, col, seg=8):
        a, b = Vector(a), Vector(b); d = b - a
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        before = set(self.bm.faces)
        M = Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length, matrix=M)
        self._paint(before, lin(col), smooth=True)
    def ball(self, c, s, col, smooth=True, jitter=None):
        before = set(self.bm.faces)
        M = Matrix.Translation(c) @ Matrix.Diagonal((s[0], s[1], s[2], 1))
        bmesh.ops.create_uvsphere(self.bm, u_segments=20, v_segments=12, radius=1, matrix=M)
        self._paint(before, lin(col), smooth=smooth, jitter=jitter)
    def legs4(self, w, d, h, r, col, inset=0.03, splay=0.0, z0=0):
        for sx in (-1, 1):
            for sy in (-1, 1):
                top = (sx * (w / 2 - inset), sy * (d / 2 - inset), z0 + h)
                bot = (top[0] + sx * splay, top[1] + sy * splay, z0)
                self.rod(bot, top, r, col)

def mottle(cols, seed):
    rnd = random.Random(seed); L = [lin(c) for c in cols]
    return lambda: rnd.choice(L)

WHITE_C, CHROME, STEEL, BLACK = '#f3f0e8', '#c9ccd0', '#aeb3b8', '#1d1d1f'

# ---------------- White: the kitchen ----------------
def sink_unit(body, doors, seed):
    p = P(); w, d, h = 0.72, 0.42, 0.52
    p.box(0, 0, 0, w - 0.04, d - 0.06, 0.05, '#2b2b2b', bev=0.004)            # kick plinth
    p.box(0, 0, 0.05, w, d, h - 0.05, body)
    for sx in (-1, 1):                                                          # two doors
        p.box(sx * w / 4, -d / 2 - 0.006, 0.08, w / 2 - 0.03, 0.02, h - 0.14, doors, bev=0.005)
        p.box(sx * 0.03, -d / 2 - 0.02, h - 0.16, 0.012, 0.015, 0.09, CHROME, bev=0.003)
    p.box(0, 0, h, w + 0.02, d + 0.02, 0.035, STEEL, bev=0.005)               # steel top
    p.box(-0.12, 0.01, h + 0.03, 0.3, 0.26, 0.012, '#7f858b', bev=0.003)      # basin
    p.box(0.2, 0.01, h + 0.035, 0.22, 0.26, 0.006, '#c4c8cc', bev=0.002)      # drainer
    p.rod((-0.12, 0.15, h + 0.03), (-0.12, 0.15, h + 0.12), 0.012, CHROME)
    p.rod((-0.12, 0.15, h + 0.12), (-0.12, 0.08, h + 0.11), 0.01, CHROME)
    return p

def ironing_board(cover):
    p = P(); L, W, H = 0.66, 0.2, 0.42
    p.box(-0.05, 0, H, L - 0.12, W, 0.025, cover, bev=0.006)
    p.cyl(L / 2 - 0.13, 0, H, W / 2, 0.025, cover, seg=24, smooth=False)    # rounded nose
    p.box(-L / 2 + 0.03, 0, H + 0.025, 0.12, 0.16, 0.012, CHROME, bev=0.003)  # iron rest
    for s in (-1, 1):                                                          # X legs
        p.rod((-0.2, s * 0.08, 0), (0.15, s * 0.07, H), 0.01, CHROME)
        p.rod((0.15, s * 0.08, 0), (-0.2, s * 0.07, H), 0.01, CHROME)
        p.rod((-0.2, s * 0.08 + 0.02 * s, 0.005), (-0.2, -s * 0.08, 0.005), 0.012, '#222') if s > 0 else None
    p.rod((0.15, -0.1, 0.006), (0.15, 0.1, 0.006), 0.012, '#222')
    # the iron itself
    p.box(-L / 2 + 0.03, 0, H + 0.037, 0.1, 0.07, 0.03, '#d8d4cc', bev=0.01)
    p.rod((-L / 2 + 0.0, 0, H + 0.075), (-L / 2 + 0.07, 0, H + 0.075), 0.01, '#3a3a3a')
    return p

def standard_lamp(shade, shade_top_r, pole, base):
    p = P(); H = 1.0
    p.cyl(0, 0, 0, 0.12, 0.03, base, seg=32)
    p.cyl(0, 0, 0.03, 0.05, 0.02, base, r2=0.02, seg=24)
    p.cyl(0, 0, 0.05, 0.012, H - 0.25, pole, seg=10)
    p.ball((0, 0, H - 0.2), (0.03, 0.03, 0.03), '#f6f1df')                  # bulb
    p.cyl(0, 0, H - 0.25, 0.17, 0.24, shade, r2=shade_top_r, seg=40, caps=False)
    p.cyl(0, 0, H - 0.25, 0.168, 0.24, shade, r2=shade_top_r - 0.002, seg=40, caps=False)
    return p

def cooker_eye_level():
    p = P(); w, d, h = 0.48, 0.42, 0.62
    p.box(0, 0, 0, w, d, h, WHITE_C)
    p.box(0, -d / 2 - 0.005, 0.06, w - 0.06, 0.02, 0.36, BLACK, bev=0.006)    # oven door
    p.box(0, -d / 2 - 0.004, 0.13, w - 0.16, 0.02, 0.2, '#3d4a52', bev=0.004) # window
    p.rod((-0.17, -d / 2 - 0.03, 0.4), (0.17, -d / 2 - 0.03, 0.4), 0.01, CHROME)
    p.box(0, -d / 2 - 0.004, 0.46, w - 0.04, 0.02, 0.12, STEEL, bev=0.004)    # control panel
    for i in range(4): p.cyl(-0.15 + i * 0.1, -d / 2 - 0.01, 0.52, 0.018, 0.025, BLACK, rot=(math.pi / 2, 0, 0))
    for (x, y) in ((-0.11, -0.08), (0.11, -0.08), (-0.11, 0.09), (0.11, 0.09)):
        p.cyl(x, y, h, 0.075, 0.01, '#2a2a2a', seg=24); p.cyl(x, y, h + 0.01, 0.03, 0.006, '#555', seg=16)
    p.box(0, d / 2 - 0.03, h, w, 0.05, 0.22, BLACK)                            # back panel
    p.box(0, d / 2 - 0.13, h + 0.2, w, 0.25, 0.1, BLACK, bev=0.01)            # eye-level grill
    p.box(0, d / 2 - 0.255, h + 0.215, w - 0.08, 0.01, 0.06, STEEL, bev=0.003)
    return p

def cooker_tall():
    p = P(); w, d, h = 0.5, 0.42, 0.66
    p.box(0, 0, 0, w, d, h, WHITE_C)
    p.box(0, -d / 2 - 0.005, 0.05, w - 0.05, 0.02, 0.42, WHITE_C, bev=0.008)
    p.box(0, -d / 2 - 0.012, 0.15, w - 0.16, 0.012, 0.2, '#30383e', bev=0.004)
    p.rod((-0.17, -d / 2 - 0.035, 0.44), (0.17, -d / 2 - 0.035, 0.44), 0.01, CHROME)
    for i in range(5): p.cyl(-0.18 + i * 0.09, -d / 2 - 0.01, 0.56, 0.018, 0.025, BLACK, rot=(math.pi / 2, 0, 0))
    p.box(0, 0, h, w + 0.01, d + 0.01, 0.015, BLACK, bev=0.003)              # black hob
    for (x, y, r) in ((-0.12, -0.09, 0.07), (0.12, -0.09, 0.06), (-0.12, 0.1, 0.06), (0.12, 0.1, 0.07)):
        p.cyl(x, y, h + 0.015, r, 0.008, '#9aa0a6', seg=24)
        p.cyl(x, y, h + 0.023, r * 0.6, 0.004, BLACK, seg=20)
    p.box(0, d / 2 - 0.025, h, w, 0.05, 0.36, WHITE_C)                        # splashback
    p.box(0, d / 2 - 0.052, h + 0.2, 0.2, 0.01, 0.1, '#33393e', bev=0.003)  # clock panel
    p.cyl(0, d / 2 - 0.06, h + 0.25, 0.035, 0.01, '#f4efe0', rot=(math.pi / 2, 0, 0))
    return p

def dustbin():
    p = P()
    p.cyl(0, 0, 0, 0.12, 0.26, '#efe4cf', r2=0.13, seg=32)
    for z in (0.06, 0.2): p.cyl(0, 0, z, 0.128, 0.015, '#ddd1b8', seg=32)
    p.cyl(0, 0, 0.26, 0.14, 0.03, '#c8302a', seg=32)
    p.ball((0, 0, 0.29), (0.13, 0.13, 0.05), '#c8302a')
    p.box(0, 0, 0.33, 0.08, 0.02, 0.03, '#a52520', bev=0.006)
    return p

def dustpan():
    p = P()
    p.box(0, 0.02, 0, 0.24, 0.22, 0.012, '#4f86cf', bev=0.004)
    p.box(0, 0.125, 0, 0.24, 0.02, 0.1, '#4f86cf', bev=0.004)
    for s in (-1, 1): p.box(s * 0.115, 0.06, 0, 0.012, 0.13, 0.08, '#4f86cf', rot=(0.3, 0, 0), bev=0.003)
    p.rod((0, 0.13, 0.06), (0, 0.32, 0.18), 0.02, '#4f86cf')
    # brush leaning in the pan
    p.box(0, 0.0, 0.03, 0.2, 0.06, 0.04, '#9a6a3c', rot=(0.5, 0, 0))
    p.box(0, -0.015, 0.0, 0.19, 0.05, 0.04, '#e2c888', rot=(0.5, 0, 0), bev=0.002)
    p.rod((0, 0.02, 0.08), (0, -0.02, 0.32), 0.016, '#9a6a3c')
    return p

def bucket():
    p = P()
    p.cyl(0, 0, 0, 0.1, 0.24, '#f2d82e', r2=0.135, seg=32)
    p.cyl(0, 0, 0.225, 0.142, 0.018, '#e8cc20', seg=32)
    p.cyl(0, 0, 0.236, 0.125, 0.006, '#8a7a5a', seg=32)
    pts = [(math.cos(a) * 0.14, 0, 0.21 + math.sin(a) * 0.14) for a in [i * math.pi / 8 for i in range(9)]]
    for a, b in zip(pts, pts[1:]): p.rod(a, b, 0.006, '#d0d0d0', seg=6)
    return p

def plant_pot():
    p = P()
    p.cyl(0, 0, 0, 0.085, 0.2, '#b6603a', r2=0.12, seg=32)
    p.cyl(0, 0, 0.18, 0.13, 0.045, '#b6603a', seg=32)
    p.cyl(0, 0, 0.215, 0.115, 0.012, '#3f2a1c', seg=32)
    return p

def washing_bowl():
    p = P()
    p.box(0, 0, 0, 0.3, 0.24, 0.13, '#8fd2a0', bev=0.035)
    p.box(0, 0, 0.11, 0.26, 0.2, 0.025, '#c9ecd2', bev=0.01)
    for i, x in enumerate((-0.07, -0.02, 0.03)):
        p.cyl(x, 0.0, 0.12, 0.075, 0.012, '#fbfaf5', seg=28, rot=(0, math.pi / 2 - 0.25, 0), smooth=False)
    p.cyl(0.09, -0.04, 0.1, 0.035, 0.09, '#fbfaf5', seg=20)
    return p

def jug():
    p = P()
    p.cyl(0, 0, 0, 0.1, 0.22, '#f4df7c', r2=0.085, seg=32)
    p.ball((0, 0, 0.22), (0.085, 0.085, 0.03), '#f4df7c')
    p.cyl(0, 0, 0.24, 0.02, 0.025, '#d8c060')
    p.rod((0.08, 0, 0.05), (0.15, 0, 0.17), 0.018, '#f4df7c')               # spout
    p.rod((-0.09, 0, 0.17), (-0.15, 0, 0.12), 0.014, '#e8c868')
    p.rod((-0.15, 0, 0.12), (-0.09, 0, 0.05), 0.014, '#e8c868')
    return p

def saucepans():
    p = P()
    p.cyl(0, 0, 0, 0.17, 0.012, '#222', seg=32)
    for i, (r, h) in enumerate(((0.13, 0.08), (0.11, 0.07), (0.09, 0.06))):
        z = 0.012 + i * 0.065
        p.cyl(0, 0, z, r, h, '#c6cace', seg=32)
        p.cyl(0, 0, z + h - 0.004, r - 0.008, 0.006, '#80868c', seg=32)
        a = i * 2.1
        p.rod((math.cos(a) * r, math.sin(a) * r, z + h - 0.02), (math.cos(a) * (r + 0.13), math.sin(a) * (r + 0.13), z + h - 0.005), 0.012, '#151515')
    return p

def pedal_bin():
    p = P()
    p.cyl(0, 0, 0, 0.1, 0.26, '#d23a32', seg=32)
    p.cyl(0, 0, 0.26, 0.105, 0.02, '#e04a40', seg=32)
    p.box(0, 0, 0.28, 0.17, 0.17, 0.02, '#e04a40', bev=0.01, rot=(0.0, 0, 0))
    p.box(0, -0.115, 0.0, 0.06, 0.05, 0.015, '#bbb', bev=0.004)              # pedal
    return p

# ---------------- Black: the living room ----------------
def electric_heater():
    p = P(); w, d, h = 0.56, 0.2, 0.44
    p.box(0, 0, 0, w, d, h, '#efe6d0', bev=0.02)
    p.box(0, -d / 2 - 0.004, 0.08, 0.32, 0.02, 0.26, '#d2352a', bev=0.006)
    for i in range(5): p.box(0, -d / 2 - 0.016, 0.1 + i * 0.05, 0.28, 0.01, 0.012, '#f0b06a', bev=0.003)
    p.box(0, -d / 2 - 0.003, h - 0.05, w - 0.1, 0.01, 0.02, '#c8bfa8', bev=0.003)
    for sx in (-1, 1): p.box(sx * 0.22, 0, -0.0, 0.06, d + 0.06, 0.02, '#c8bfa8', bev=0.006)
    return p

def tv_console():
    p = P(); w, d, h = 0.6, 0.38, 0.44; z = 0.08
    p.legs4(w - 0.04, d - 0.04, z, 0.014, '#5a3a22', splay=0.02)
    p.box(0, 0, z, w, d, h, '#7a4728', bev=0.015)
    p.box(-0.08, -d / 2 - 0.004, z + 0.06, 0.36, 0.02, 0.3, '#2f3a36', bev=0.03)  # screen
    p.box(-0.08, -d / 2 - 0.01, z + 0.09, 0.3, 0.012, 0.24, '#55665e', bev=0.04)
    p.box(0.2, -d / 2 - 0.004, z + 0.06, 0.13, 0.02, 0.3, '#cdb48a', bev=0.004)  # speaker cloth
    for i in range(2): p.cyl(0.2, -d / 2 - 0.012, z + 0.15 + i * 0.08, 0.022, 0.02, '#3a2a1c', rot=(math.pi / 2, 0, 0))
    return p

def dressing_table():
    p = P(); w, d = 0.62, 0.3; z = 0.38; pink = '#f2c4cf'
    for sx in (-1, 1):
        p.box(sx * 0.21, 0, 0.05, 0.18, d - 0.02, z - 0.05, pink)
        for i in range(3):
            p.box(sx * 0.21, -d / 2 + 0.002, 0.09 + i * 0.1, 0.15, 0.01, 0.07, '#f8dbe2', bev=0.004)
            p.cyl(sx * 0.21, -d / 2 - 0.005, 0.125 + i * 0.1, 0.01, 0.01, '#d8aab4', rot=(math.pi / 2, 0, 0))
        for sy in (-1, 1): p.rod((sx * 0.27, sy * 0.11, 0), (sx * 0.27, sy * 0.11, 0.05), 0.012, '#d8aab4')
    p.box(0, 0, z, w, d, 0.025, pink, bev=0.006)
    p.box(0, 0.08, z + 0.025, 0.4, 0.04, 0.04, pink)                           # mirror stand
    p.box(0, 0.09, z + 0.06, 0.36, 0.03, 0.36, pink, bev=0.01)               # mirror frame
    p.box(0, 0.074, z + 0.08, 0.31, 0.01, 0.31, '#cfe1ea', bev=0.003)        # glass
    return p

def wardrobe():
    p = P(); w, d, h = 0.56, 0.32, 0.92; c = '#ece2c2'
    p.box(0, 0, 0, w - 0.03, d - 0.03, 0.05, '#8c7a5a', bev=0.004)
    p.box(0, 0, 0.05, w, d, h - 0.08, c)
    p.box(0, 0, h - 0.03, w + 0.03, d + 0.03, 0.04, c, bev=0.01)              # cornice
    for sx in (-1, 1):
        p.box(sx * w / 4, -d / 2 - 0.004, 0.08, w / 2 - 0.025, 0.012, h - 0.16, '#f4ecd2', bev=0.005)
        p.cyl(sx * 0.03, -d / 2 - 0.012, 0.5, 0.012, 0.015, '#b08a40', rot=(math.pi / 2, 0, 0))
    p.box(0, -d / 2 - 0.006, 0.1, 0.08, 0.008, 0.03, '#b08a40', bev=0.002)  # key plate
    return p

def fridge():
    p = P(); w, d, h = 0.5, 0.42, 1.12
    p.box(0, 0, 0, w - 0.04, d - 0.04, 0.04, '#333', bev=0.004)
    p.box(0, 0, 0.04, w, d, h - 0.04, '#f6f4ee', bev=0.05)
    p.box(0, -d / 2 - 0.002, h - 0.33, w - 0.04, 0.008, 0.008, '#c4c2bc', bev=0.002)   # freezer line
    p.box(0.19, -d / 2 - 0.01, 0.12, 0.03, 0.02, h - 0.2, '#3a62b0', bev=0.008)        # blue handle strip
    p.box(-0.1, -d / 2 - 0.004, h - 0.2, 0.14, 0.008, 0.04, CHROME, bev=0.003)          # badge
    return p

def writing_desk():
    p = P(); w, d, z = 0.54, 0.3, 0.4
    p.legs4(w, d, z, 0.014, '#e8e4dc', inset=0.025)
    p.box(0, 0, z - 0.08, w, d, 0.08, '#f3f0ea', bev=0.006)
    p.box(0, 0, z, w + 0.02, d + 0.02, 0.025, '#f3f0ea', bev=0.006)
    p.box(0, -d / 2 - 0.003, z - 0.07, 0.3, 0.01, 0.055, '#e0dcd2', bev=0.003)
    p.cyl(0, -d / 2 - 0.01, z - 0.045, 0.012, 0.012, '#c9a24a', rot=(math.pi / 2, 0, 0))
    p.box(0, d / 2 - 0.04, z + 0.025, w, 0.08, 0.16, '#f3f0ea', bev=0.006)  # gallery of pigeonholes
    for i in range(4): p.box(-0.195 + i * 0.13, d / 2 - 0.08, z + 0.04, 0.1, 0.01, 0.12, '#cfcac0', bev=0.002)
    return p

def small_tv():
    p = P(); w, d, h = 0.4, 0.32, 0.32; z = 0.22
    p.legs4(0.28, 0.2, z, 0.012, '#c9a24a', inset=0.0, splay=0.05)
    p.box(0, 0, z, w, d, h, '#8a5530', bev=0.02)
    p.box(-0.04, -d / 2 - 0.004, z + 0.04, 0.26, 0.02, 0.24, '#2c3633', bev=0.03)
    p.box(-0.04, -d / 2 - 0.01, z + 0.06, 0.22, 0.012, 0.2, '#56675f', bev=0.035)
    for i in range(2): p.cyl(0.15, -d / 2 - 0.012, z + 0.12 + i * 0.08, 0.02, 0.02, '#e8dcc0', rot=(math.pi / 2, 0, 0))
    p.rod((0.06, 0.05, z + h), (-0.06, 0.06, z + h + 0.18), 0.005, CHROME)    # indoor aerial
    p.rod((0.06, 0.05, z + h), (0.16, 0.08, z + h + 0.16), 0.005, CHROME)
    return p

def radiator():
    p = P(); n, h = 9, 0.5
    for i in range(n):
        p.box(-0.32 + i * 0.08, 0, 0.06, 0.06, 0.12, h, '#f4f2ec', bev=0.025)
    p.box(0, 0, 0.12, 0.7, 0.05, 0.03, '#e6e3dc', bev=0.01)
    p.box(0, 0, h - 0.02, 0.7, 0.05, 0.03, '#e6e3dc', bev=0.01)
    for sx in (-1, 1): p.box(sx * 0.3, 0, 0, 0.04, 0.14, 0.06, '#d8d5ce', bev=0.006)
    p.cyl(0.36, 0, 0.1, 0.022, 0.06, CHROME, rot=(0, math.pi / 2, 0))
    return p

def kitchen_chair():
    p = P(); s, z = 0.26, 0.24; c = '#f6f4ef'
    p.legs4(s, s, z, 0.012, c, inset=0.02)
    p.box(0, 0, z, s + 0.02, s + 0.02, 0.025, c, bev=0.006)
    for sx in (-1, 1): p.rod((sx * 0.11, 0.11, z), (sx * 0.11, 0.115, z + 0.27), 0.013, c)
    for k in range(3): p.box(0, 0.115, z + 0.1 + k * 0.07, 0.22, 0.012, 0.035, c, bev=0.004)
    return p

def wing_armchair(col):
    p = P(); z = 0.1
    p.legs4(0.32, 0.3, z, 0.012, '#3a2a1e', inset=0.03, splay=0.03)
    p.box(0, 0, z, 0.36, 0.34, 0.1, col, bev=0.03)
    p.box(0, -0.01, z + 0.1, 0.28, 0.3, 0.05, col, bev=0.025)               # cushion
    p.box(0, 0.14, z + 0.1, 0.36, 0.08, 0.36, col, bev=0.035, rot=(-0.12, 0, 0))
    for sx in (-1, 1):
        p.box(sx * 0.16, 0.02, z + 0.1, 0.06, 0.28, 0.1, col, bev=0.025)
        p.box(sx * 0.17, 0.1, z + 0.2, 0.05, 0.12, 0.24, col, bev=0.02)      # wings
    return p

def dining_chair(col):
    p = P(); s, z = 0.28, 0.22
    p.legs4(s, s, z, 0.014, '#5a3420', inset=0.025)
    p.box(0, 0, z, s + 0.02, s + 0.02, 0.06, col, bev=0.02)
    p.box(0, 0.13, z + 0.05, s, 0.05, 0.3, col, bev=0.025, rot=(-0.08, 0, 0))
    return p

def floral_armchair(seed):
    p = P(); z = 0.06; j = mottle(['#efe6cf', '#e8dcc0', '#c9a65a', '#9e7a3e', '#e4cfa0', '#efe6cf', '#b8863e'], seed)
    p.box(0, 0, 0, 0.36, 0.34, z, '#5a4430', bev=0.01)
    p.box(0, 0, z, 0.38, 0.36, 0.14, None, bev=0.04, jitter=j)
    p.box(0, -0.01, z + 0.14, 0.26, 0.28, 0.06, None, bev=0.03, jitter=j)
    p.box(0, 0.14, z + 0.14, 0.38, 0.09, 0.26, None, bev=0.04, jitter=j)
    for sx in (-1, 1): p.box(sx * 0.16, 0.0, z + 0.14, 0.07, 0.34, 0.12, None, bev=0.035, jitter=j)
    return p

def tulip_chair():
    p = P(); c = '#f8f7f3'
    p.cyl(0, 0, 0, 0.15, 0.02, c, r2=0.13, seg=32)
    p.cyl(0, 0, 0.02, 0.025, 0.2, c, r2=0.018, seg=16)
    p.cyl(0, 0, 0.22, 0.05, 0.03, c, r2=0.15, seg=32)                         # flare into the shell
    p.cyl(0, 0, 0.25, 0.15, 0.04, '#e0dad0', seg=32)                          # cushion
    for k in range(13):                                                        # curved shell back
        a = math.pi * 0.08 + k * math.pi * 0.84 / 12
        x, y = math.cos(a) * 0.15, math.sin(a) * 0.15
        hh = 0.08 + 0.2 * math.sin(a) ** 2
        p.box(x, y, 0.24, 0.045, 0.02, hh, c, rot=(0, 0, a + math.pi / 2), bev=0.006)
    return p

def club_chair(col, seed):
    p = P(); rnd = random.Random(seed)
    dots = lambda: lin('#ffffff') if rnd.random() < 0.18 else lin(col)
    p.box(0, 0, 0, 0.36, 0.34, 0.04, '#2b2b2b', bev=0.006)
    p.box(0, 0, 0.04, 0.38, 0.36, 0.16, None, bev=0.025, jitter=dots)
    p.box(0, 0.14, 0.2, 0.38, 0.08, 0.2, None, bev=0.025, jitter=dots)
    for sx in (-1, 1): p.box(sx * 0.16, 0, 0.2, 0.06, 0.36, 0.08, None, bev=0.02, jitter=dots)
    p.box(0, -0.02, 0.2, 0.26, 0.28, 0.04, None, bev=0.02, jitter=dots)
    return p

def box_chair():
    p = P(); c = '#f0c233'
    p.box(0, 0, 0, 0.28, 0.3, 0.22, c, bev=0.012)
    p.box(0, 0.12, 0.22, 0.28, 0.06, 0.26, c, bev=0.012)
    p.box(0, -0.02, 0.22, 0.24, 0.24, 0.02, '#e4b020', bev=0.006)
    return p

def stool():
    p = P()
    p.legs4(0.24, 0.24, 0.32, 0.014, '#a87848', inset=0.03, splay=0.04)
    for sy in (-1, 1): p.rod((-0.12, sy * 0.12, 0.1), (0.12, sy * 0.12, 0.1), 0.008, '#a87848')
    p.box(0, 0, 0.32, 0.28, 0.28, 0.04, '#6aa7d2', bev=0.008)
    return p

PIECES = {
    # White: kitchen
    'w_a1': lambda: sink_unit(WHITE_C, '#c9312b', 1), 'w_b1': lambda: ironing_board('#9ec0e0'),
    'w_c1': lambda: standard_lamp('#d9b46a', 0.15, '#8a6a42', '#5a3e28'), 'w_d1': cooker_eye_level,
    'w_e1': cooker_tall, 'w_f1': lambda: standard_lamp('#f4b9c8', 0.08, CHROME, '#f3f0e8'),
    'w_g1': lambda: ironing_board('#f1ede4'), 'w_h1': lambda: sink_unit('#f3f0e8', '#e6b42a', 2),
    'w_a2': dustbin, 'w_b2': dustpan, 'w_c2': bucket, 'w_d2': plant_pot,
    'w_e2': washing_bowl, 'w_f2': jug, 'w_g2': saucepans, 'w_h2': pedal_bin,
    # Black: living room
    'b_a8': electric_heater, 'b_b8': tv_console, 'b_c8': dressing_table, 'b_d8': wardrobe,
    'b_e8': fridge, 'b_f8': writing_desk, 'b_g8': small_tv, 'b_h8': radiator,
    'b_a7': kitchen_chair, 'b_b7': lambda: wing_armchair('#4e98d6'), 'b_c7': lambda: dining_chair('#a3302a'),
    'b_d7': lambda: floral_armchair(3), 'b_e7': tulip_chair, 'b_f7': lambda: club_chair('#d23b3b', 5),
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
        p = fn(); me = bpy.data.meshes.new("wr_" + name); p.bm.to_mesh(me); p.bm.free()
        me.color_attributes.active_color = me.color_attributes["Col"]
        o = bpy.data.objects.new("wr_" + name, me); coll.objects.link(o); me.materials.append(mat)
        f, side = "abcdefgh".index(name[2]), name[0]
        o.location = (f * 1.0 - 3.5, (-2.0 if side == 'w' else 2.0) + (-1 if name[3] in '18' else 0) * (1 if side == 'w' else -1), 0)
        if side == 'b': o.rotation_euler.z = math.pi
        out[name] = [round(v, 2) for v in o.dimensions]
    return out

print(build())
