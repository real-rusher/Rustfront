"""Kartenraum im Wandler: alles, was im Raum steht. Masse in Metern, x rechts, y nach vorn, z hoch.
   Moebel werden so gebaut, dass ihre Vorderseite nach -Y zeigt, und dann mit gruppe() an ihren Platz gedreht."""
import sys, random
sys.path.insert(0, "/home/claude/konzept")
from werk import *
from mathutils import Matrix
from teile import *
from teile import _rev
import teile
import bmesh

G = Vector((0.0, 1.70, 1.60)); R = 1.15                       # Globus
PI = math.pi
M = {}


Netz.ecke = lambda self, *a, **k: 1.0                          # Verschattung kommt aus dem Licht selbst, spart ein Drittel Zeit
_rausch = Netz.rausch
Netz.rausch = lambda self, skala=5, detail=8, *a, **k: _rausch(self, skala, min(detail, 6), *a, **k)


def stoffe():
    M.clear(); teile.leeren(); M["stab"] = leucht("Stab", (.16, .95, .80), 3.2); M["warn2"] = warnlack(); M["warn2"].name = "Warn2"
    M["gruen"] = lack("Gruen", (0.075, 0.095, 0.066), abrieb=.55, rost=.45, skala=1.1, schmutz=.8, matt=.45, kante=.016)
    M["gruen2"] = lack("Gruen2", (0.045, 0.060, 0.050), abrieb=.45, rost=.55, skala=.7, schmutz=.85, matt=.5, kante=.02, versatz=3.)
    M["beige"] = lack("Beige", (0.36, 0.30, 0.20), abrieb=.5, rost=.55, skala=1.0, schmutz=.85, matt=.42, kante=.014)
    M["dunkel"] = lack("Dunkel", (0.040, 0.038, 0.036), abrieb=.5, rost=.6, skala=1.3, schmutz=.8, matt=.42, versatz=1.0, kante=.012)
    M["rot"] = lack("Rot", (0.30, 0.035, 0.018), abrieb=.6, rost=.5, skala=1.4, schmutz=.8, matt=.4, kante=.012, versatz=2.)
    M["gelb"] = lack("Gelb", (0.52, 0.27, 0.030), abrieb=.7, rost=.6, skala=1.2, schmutz=.8, matt=.45, kante=.015, versatz=4.)
    M["blank"] = stahl("Blank", rost=.28, skala=1.8)
    M["rostig"] = stahl("Rostig", rost=.9, skala=1.2, hell=.8)
    M["eisen"] = stahl("Eisen", rost=.5, skala=.8, hell=.42, rauh=.44, versatz=5.)
    n = Netz("Messing"); q = n.rausch(14, 8, .65)
    n.pbr(n.misch(n.rampe(q, (.42, 0.), (.66, 1.)), (0.60, 0.36, 0.12), (0.17, 0.09, 0.036)), 1.0, n.rech("ADD", .18, n.rech("MULTIPLY", q, .35)), q, .25, .006); M["messing"] = n.m
    n = Netz("Kupfer"); q = n.rausch(9, 8, .65)
    n.pbr(n.misch(n.rampe(q, (.45, 0.), (.7, 1.)), (0.62, 0.24, 0.11), (0.10, 0.12, 0.09)), 1.0, n.rech("ADD", .22, n.rech("MULTIPLY", q, .4)), q, .3, .006); M["kupfer"] = n.m
    n = Netz("Holz"); w = n.rausch(3.0, 8, .6, dehnen=(.35, 6, 6)); f = n.rausch(22, 6, .6)
    n.pbr(n.misch(f, n.misch(w, (0.050, 0.022, 0.010), (0.20, 0.098, 0.042)), n.misch(w, (0.03, 0.014, 0.007), (0.14, 0.066, 0.030))), 0, n.rech("ADD", .30, n.rech("MULTIPLY", w, .35)), w, .35, .006); M["holz"] = n.m
    # Boden: Riffelblech, abgelaufen
    n = Netz("Riffel"); o = n.ort(); a = n.rausch(1.1, 8, .6); b = n.rausch(20, 8, .7)
    mp = n.k("ShaderNodeMapping"); n.l(o, mp.inputs["Vector"]); mp.inputs["Rotation"].default_value = (0, 0, PI / 4); mp.inputs["Scale"].default_value = (17, 17, 17)
    sx = n.k("ShaderNodeSeparateXYZ"); n.l(mp.outputs[0], sx.inputs[0])
    def rauten(u, v):
        p = n.rech("ABSOLUTE", n.rech("SUBTRACT", n.rech("FRACT", u), .5)); q_ = n.rech("ABSOLUTE", n.rech("SUBTRACT", n.rech("FRACT", v), .5))
        return n.rech("SUBTRACT", 1.0, n.rech("ADD", n.rech("MULTIPLY", p, 2.6), n.rech("MULTIPLY", q_, 7.5)))
    r1 = n.rampe(rauten(sx.outputs[0], sx.outputs[1]), (.0, 0.), (.25, 1.)); r2 = n.rampe(rauten(n.rech("ADD", sx.outputs[1], .5), n.rech("ADD", sx.outputs[0], .5)), (.0, 0.), (.25, 1.))
    hh = n.rech("MAXIMUM", r1, r2)
    c = n.misch(b, (0.020, 0.018, 0.016), (0.085, 0.078, 0.070)); c = n.misch(n.rech("MULTIPLY", hh, n.rampe(a, (.35, .2), (.65, .9))), c, (0.30, 0.28, 0.25)); c = n.misch(n.rampe(a, (.52, 0.), (.72, .8)), c, n.misch(b, (0.04, 0.014, 0.007), (0.17, 0.06, 0.022)))
    n.pbr(c, n.rech("ADD", .35, n.rech("MULTIPLY", hh, .5)), n.rech("SUBTRACT", .62, n.rech("MULTIPLY", hh, .25)), n.rech("ADD", hh, n.rech("MULTIPLY", b, .25)), .55, .006); M["riffel"] = n.m
    M["riffel2"] = einfach("Gitterboden", (0.055, 0.050, 0.045), .5, .7, .35, 160)
    M["papier"] = einfach("Papier", (0.55, 0.48, 0.35), .9, 0, .08, 6)
    M["schwarz"] = einfach("Bakelit", (0.012, 0.011, 0.010), .28, 0, .06, 40)
    M["gummi"] = einfach("Gummi", (0.018, 0.017, 0.016), .75, 0, .25, 60)
    M["leder"] = einfach("Leder", (0.10, 0.042, 0.018), .5, 0, .5, 45)
    M["stoff"] = einfach("Stoff", (0.10, 0.095, 0.060), .95, 0, .6, 90)
    M["linol"] = einfach("Linoleum", (0.050, 0.075, 0.058), .42, 0, .10, 14)
    M["tuch"] = einfach("Tuch", (0.030, 0.060, 0.050), .95, 0, .5, 120)
    M["skala"] = leucht("Skala", (1.0, .47, .14), .62); M["tischlicht"] = leucht("Tischlicht", (1.0, .36, .07), 1.5)
    M["amber"] = leucht("Amber", (1.0, .50, .14), 26); M["teal"] = leucht("Teal", (.12, .95, .75), 9); M["rotlicht"] = leucht("Rotlicht", (1.0, .07, .03), 14)
    M["birne"] = leucht("Birne", (1.0, .72, .42), 60); M["birne2"] = leucht("Birne2", (1.0, .62, .32), 14); M["glut"] = leucht("Glut", (1.0, .30, .06), 5)
    n = Netz("Fahnenstoff"); q = n.rausch(1.6, 6, .6); f = n.rausch(160, 3, .6, dehnen=(1, 1, .25)); n.pbr(n.misch(n.rampe(q, (.35, .8), (.65, 0.)), (0.52, 0.50, 0.46), (0.26, 0.24, 0.21)), 0, .95, f, .35, .004); M["fahne"] = n.m
    M["glut2"] = leucht("Glut2", (1.0, .20, .03), .55); M["himmel"] = leucht("Himmel", (1.0, .60, .30), 5.0)
    M["roehre"] = einfach("Roehrenglas", (0.010, 0.012, 0.011), .07, 0, 0.0, 10)
    n = Netz("Loch"); h = n.k("ShaderNodeHoldout"); n.l(h.outputs[0], n.raus.inputs[0]); M["loch"] = n.m


def gruppe(bau, ort=(0, 0, 0), dreh=0.0, *a, **k):
    """Baut etwas am Nullpunkt und stellt es dann gedreht an seinen Platz."""
    vor = set(bpy.data.objects); erg = bau(*a, **k); bpy.context.view_layer.update()
    T = Matrix.Translation(ort) @ Matrix.Rotation(dreh, 4, "Z")
    for o in bpy.data.objects:
        if o not in vor and o.parent is None: o.matrix_world = T @ o.matrix_world
    return erg


def strang(punkte, b, h, mat, fase=.012, name="Strang", breit=(0, 1, 0)):
    """Rechteckiger Querschnitt entlang eines Wegs; b quer dazu (Richtung breit), h senkrecht zum Weg."""
    P = [Vector(p) for p in punkte]; B = Vector(breit).normalized(); vs, fs = [], []
    for i, p in enumerate(P):
        t = ((P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])).normalized(); n = t.cross(B).normalized()
        for sb, sh in ((-1, -1), (1, -1), (1, 1), (-1, 1)): vs.append(p + B * sb * b / 2 + n * sh * h / 2)
    for i in range(len(P) - 1):
        a, c = i * 4, i * 4 + 4
        for q in range(4): fs.append((a + q, a + (q + 1) % 4, c + (q + 1) % 4, c + q))
    fs += [(3, 2, 1, 0), tuple(len(vs) - 4 + q for q in range(4))]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update(); me.validate()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if fase: m = o.modifiers.new("F", "BEVEL"); m.width = fase; m.segments = 2; m.limit_method = "ANGLE"; m.angle_limit = math.radians(40)
    for p_ in me.polygons: p_.use_smooth = True
    o.modifiers.new("N", "WEIGHTED_NORMAL"); o.data.materials.append(mat); return o


def bogen(w, zs, za, n=20):
    """Spitzbogen: halbe Breite w, Kaempferhoehe zs, Scheitel za. Punkte (x, z) von links unten nach rechts unten."""
    H = za - zs; r = (w * w + H * H) / (2 * w); cx = -w + r; a1 = math.atan2(H, -cx) if cx > 0 else math.atan2(H, -cx)
    l = [(cx + r * math.cos(PI + (a1 - PI) * k / n), zs + r * math.sin(PI + (a1 - PI) * k / n) * 1.0) for k in range(n + 1)]
    l = [(x, z if z >= zs else 2 * zs - z) for x, z in l]
    return l + [(-x, z) for x, z in reversed(l[:-1])]


def platte2d(aussen, loecher, tief, mat, ort=(0, 0, 0), dreh=(PI / 2, 0, 0), fase=.02):
    """Ebene Platte mit Loechern (Kurven), in y dick."""
    c = bpy.data.curves.new("Platte", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = tief / 2; c.bevel_depth = fase; c.bevel_resolution = 2
    for l in [aussen] + loecher:
        s = c.splines.new("POLY"); s.points.add(len(l) - 1); s.use_cyclic_u = True
        for p, (x, z) in zip(s.points, l): p.co = (x, z, 0, 1)
    o = bpy.data.objects.new("Platte", c); bpy.context.collection.objects.link(o); o.location = ort; o.rotation_euler = dreh; o.data.materials.append(mat); return o


def nietreihe(a, b, n, r, mat, dreh=(PI / 2, 0, 0)):
    a, b = Vector(a), Vector(b)
    for k in range(n): niet(a.lerp(b, k / max(1, n - 1)), r, mat, dreh)


def rundskala(x, y, z, r, an=.6, zeiger=None):
    rohr(x, y - .012, z, r + .012, .03, M["blank"], "Y", ecken=40, fase=.004); rohr(x, y - .026, z, r, .008, M["skala"] if random.random() < an else M["papier"], "Y", ecken=40, fase=0)
    w = random.uniform(-1.1, 1.1) if zeiger is None else zeiger
    kasten(x + math.sin(w) * r * .38, y - .032, z + math.cos(w) * r * .38, .005, .003, r * .9, M["schwarz"], 0, dreh=(0, w, 0))
    for k in range(9):
        a = -1.2 + k * .3; kasten(x + math.sin(a) * r * .82, y - .031, z + math.cos(a) * r * .82, .004, .002, r * .16, M["schwarz"], 0, dreh=(0, a, 0))


def drehknopf(x, y, z, r, mat=None, w=0.0):
    m = mat or M["schwarz"]; rohr(x, y - .004, z, r * 1.25, .008, M["blank"], "Y", ecken=40, fase=.002); o = rohr(x, y - r * .6, z, r, r * 1.1, m, "Y", ecken=28, fase=r * .12)
    kasten(x + math.sin(w) * r * .55, y - r * 1.17, z + math.cos(w) * r * .55, r * .14, .004, r * .7, M["papier"], 0, dreh=(0, w, 0)); return o


def kipp(x, y, z, auf=True, s=1.0):
    rohr(x, y - .004, z, .013 * s, .01, M["blank"], "Y", ecken=6, fase=.001); rohr(x, y - .012, z, .009 * s, .014, M["blank"], "Y", ecken=20, fase=.001)
    o = rohr(x, y - .030, z + (.012 if auf else -.012) * s, .0042 * s, .042 * s, M["blank"], "Y", ecken=16, fase=.001); o.rotation_euler = (PI / 2 + (-.5 if auf else .5), 0, 0); kugel(x, y - .050 * s, z + (.023 if auf else -.023) * s, .0068 * s, M["blank"])


def lampe_klein(x, y, z, r=.010, an=True, farbe="amber"):
    rohr(x, y - .004, z, r * 1.5, .010, M["blank"], "Y", ecken=20, fase=.001); kugel(x, y - .010, z, r, M[farbe] if an else M["schwarz"])


def geraet(x, y, z, w, h, m, an=.55, tief=.34):
    """Funkgeraet: Gehaeuse, Frontplatte, Skalen, Knoepfe, Schlitze, Griffe. Vorderseite bei y - tief/2."""
    kasten(x, y, z + h / 2, w, tief, h, m, .014); f = y - tief / 2 - .005; kasten(x, f, z + h / 2, w - .05, .012, h - .05, random.choice([M["dunkel"], M["gruen"], M["eisen"]]), .006); f -= .006
    for q in (-1, 1):
        for r in (-1, 1): schraube((x + q * (w / 2 - .045), f, z + h / 2 + r * (h / 2 - .045)), .0075, M["blank"], w=random.random())
    if h > .32:
        n = max(1, int((w - .08) / .15)); n = random.randint(1, n)
        for k in range(n): rundskala(x - w / 2 + .10 + k * .145, f, z + h - .11, random.uniform(.036, .052), an)
    for k in range(int(w / .075) - 1):
        px = x - w / 2 + .075 + k * .075
        if random.random() < .5: drehknopf(px, f, z + .075, random.uniform(.013, .020), random.choice([None, M["messing"], None]), random.uniform(-2, 2))
        elif random.random() < .8: kipp(px, f, z + .075, random.random() < .6)
    for k in range(random.randint(1, 4)): lampe_klein(x + random.uniform(-w / 2 + .07, w / 2 - .07), f, z + .15, .008, random.random() < .7, random.choice(["amber", "amber", "teal", "rotlicht"]))
    art = random.random()
    if h > .4 and art < .5:
        for k in range(7): kasten(x, f - .001, z + h * .42 + k * .020, w * .5, .006, .008, M["schwarz"], 0)
    for q in (-1, 1): ring((x + q * (w / 2 - .02), f - .035, z + h / 2), .045, .006, M["blank"], dreh=(0, PI / 2, 0), ecken=24)


def buch(x, y, z, b, h, t, mat, kipp_=0.0): return kasten(x, y, z + h / 2, b, t, h, mat, .003, dreh=(0, kipp_, 0))


def becher(x, y, z, mat=None):
    m = mat or M["beige"]; rohr(x, y, z + .05, .042, .10, m, ecken=40); rohr(x, y, z + .097, .036, .012, M["schwarz"], ecken=32, fase=0); ring((x + .050, y, z + .052), .026, .006, m, dreh=(PI / 2, 0, 0), ecken=24)


def leuchte(x, y, z, laenge=.30, ziel=(0, 0, 0), kraft=14, r=.10):
    """Kleine Blechschirmlampe mit Schwanenhals."""
    z0 = Vector((x, y, z)); d = (Vector(ziel) - z0).normalized(); q = d.to_track_quat("Z", "Y").to_euler()
    o = kegel(*(z0 + d * .02), r * .35, r, r * 1.1, M["gruen"], q, 48, True); kugel(*(z0 + d * .03), r * .30, M["birne"]); l = licht("SPOT", z0 + d * .03, ziel, kraft, (1.0, .74, .46), .04, winkel=110); return o


# ── Huelle ─────────────────────────────────────────────────────────────
XW, YV, YH = 4.6, 5.3, -5.0                                   # Seitenwand, Vorderwand, Rueckwand


def versetzt(P, d, zu=True):
    """Vieleck (x, z) um d nach aussen versetzen, Ecken auf Gehrung."""
    n = len(P); fl = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)); s = -1 if fl > 0 else 1; r = []
    for i in range(n):
        a = P[i - 1] if i or zu else None; b = P[i]; c = P[(i + 1) % n] if i < n - 1 or zu else None; N_ = []
        for u, v in ((a, b), (b, c)):
            if u and v: l = math.hypot(v[0] - u[0], v[1] - u[1]) or 1; N_.append((-(v[1] - u[1]) / l * s, (v[0] - u[0]) / l * s))
        if len(N_) == 1: m, k = N_[0], 1
        else: m = (N_[0][0] + N_[1][0], N_[0][1] + N_[1][1]); l = math.hypot(*m) or 1; m = (m[0] / l, m[1] / l); k = 1 / max(.35, m[0] * N_[0][0] + m[1] * N_[0][1])
        r.append((b[0] + m[0] * d * k, b[1] + m[1] * d * k))
    return r


def balken(punkte, b, h, mat, fase=.012, breit=(0, 1, 0), zu=False):
    """Kantiger Stahltraeger entlang eines Wegs, Ecken auf Gehrung geschnitten. b in Richtung breit, h quer zum Weg."""
    P = [Vector(p) for p in punkte]; B = Vector(breit).normalized(); n = len(P); vs, fs = [], []
    for i, p in enumerate(P):
        t1 = (p - P[i - 1]).normalized() if i or zu else None; t2 = (P[(i + 1) % n] - p).normalized() if i < n - 1 or zu else None; t1 = t1 or t2; t2 = t2 or t1
        n1, n2 = t1.cross(B).normalized(), t2.cross(B).normalized(); m = (n1 + n2).normalized(); k = 1 / max(.35, m.dot(n1))
        for sb, sh in ((-1, -1), (1, -1), (1, 1), (-1, 1)): vs.append(p + B * sb * b / 2 + m * k * sh * h / 2)
    for i in range(n if zu else n - 1):
        a, c = i * 4, (i + 1) % n * 4
        for q in range(4): fs.append((a + q, a + (q + 1) % 4, c + (q + 1) % 4, c + q))
    if not zu: fs += [(3, 2, 1, 0), tuple(len(vs) - 4 + q for q in range(4))]
    me = bpy.data.meshes.new("Balken"); me.from_pydata(vs, [], fs); me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("Balken", me); bpy.context.collection.objects.link(o)
    if fase: m = o.modifiers.new("F", "BEVEL"); m.width = fase; m.segments = 2; m.limit_method = "ANGLE"; m.angle_limit = math.radians(12)
    for p_ in me.polygons: p_.use_smooth = True
    o.modifiers.new("N", "WEIGHTED_NORMAL"); o.data.materials.append(mat); return o


def setze(bau, T, *a, **k):
    """Wie gruppe(), nur mit freier Lage."""
    vor = set(bpy.data.objects); erg = bau(*a, **k); bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o not in vor and o.parent is None: o.matrix_world = T @ o.matrix_world
    return erg


def warnlack():
    """Gelbe Warnstreifen, abgestossen wie alles hier."""
    m = lack("Warn", (0.52, 0.27, 0.030), abrieb=.75, rost=.6, skala=1.3, schmutz=.8, matt=.45, kante=.012, versatz=6.); t = m.node_tree; p = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); l = p.inputs["Base Color"].links[0]; q = l.from_socket
    tc = t.nodes.new("ShaderNodeTexCoord"); sx = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(tc.outputs["Object"], sx.inputs[0]); ad = t.nodes.new("ShaderNodeMath"); ad.operation = "ADD"; t.links.new(sx.outputs[0], ad.inputs[0]); t.links.new(sx.outputs[2], ad.inputs[1]); mu = t.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 5.2; t.links.new(ad.outputs[0], mu.inputs[0]); fr = t.nodes.new("ShaderNodeMath"); fr.operation = "FRACT"; t.links.new(mu.outputs[0], fr.inputs[0]); gt = t.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = .5; t.links.new(fr.outputs[0], gt.inputs[0])
    mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; t.links.new(gt.outputs[0], mx.inputs[0]); t.links.new(q, mx.inputs[6]); mx.inputs[7].default_value = (.055, .06, .10, 1); t.links.new(mx.outputs[2], p.inputs["Base Color"]); return m


RUMPF = [(-XW, -.2), (-XW, 2.55), (-3.80, 4.35), (-2.30, 5.60), (2.30, 5.60), (3.80, 4.35), (XW, 2.55), (XW, -.2)]


def hull(d=0.0):
    """Querschnitt des Rumpfs, kantig wie ein Panzer. d nach innen versetzt."""
    return versetzt(RUMPF, -d, False)


# Der Bug: fuenf Flaechen, oben nach aussen geneigt. Je Flaeche: von, bis (im Grundriss)
BUG = [((-4.75, 4.30), (-3.45, 5.00)), ((-3.45, 5.00), (-1.50, 5.42)), ((-1.50, 5.42), (1.50, 5.42)), ((1.50, 5.42), (3.45, 5.00)), ((3.45, 5.00), (4.75, 4.30))]
SIMS, NEIG, BAND = 1.36, math.radians(10), 2.60                # Hoehe der Bruestung, Neigung und Hoehe des Glasbands


def glasloch(k):
    """Ausschnitt fuer das Panzerglas: aussen schraeg gekappt wie ein Visier."""
    mi = [(-.84, .12), (-.91, .24), (-.91, 2.10), (-.70, 2.38), (.30, 2.38), (.90, 1.50), (.90, .30), (.74, .12)]
    au = [(-.56, .26), (-.56, 1.34), (-.50, 1.42), (.30, 1.02), (.50, .74), (.50, .26)]
    if k == 2: return [(-1.24, .12), (-1.36, .26), (-1.36, 2.02), (-1.06, 2.38), (1.06, 2.38), (1.36, 2.02), (1.36, .26), (1.24, .12)]
    p = mi if k in (1, 3) else au; return p if k > 2 else [(-x, z) for x, z in reversed(p)]


def pult(w, k):
    """Steuerpult unter dem Glas: Skalen, Schalter, Leuchten. Nach vorn geneigt gebaut, Vorderseite -Y."""
    kasten(0, 0, 0, w, .05, .46, M["dunkel"], .012); f = -.027; x = -w / 2 + .12; n = 0
    while x < w / 2 - .10:
        a = (n * 7 + k * 3) % 5; n += 1
        if a == 0: rundskala(x + .02, f, .06, .070, .75); [kipp(x - .03 + q * .045, f, -.13, random.random() < .6, 1.1) for q in range(3)]; x += .20
        elif a == 1: [lampe_klein(x - .02 + q * .042, f, .14 - r * .045, .0095, random.random() < .6, random.choice(["amber", "amber", "teal", "rotlicht"])) for q in range(3) for r in range(3)]; drehknopf(x + .02, f, -.11, .030, None, random.uniform(-2, 2)); x += .17
        elif a == 2: kasten(x + .05, f - .004, .03, .20, .012, .22, M["eisen"], .006); kasten(x + .05, f - .012, .03, .165, .004, .18, M["schirm"], 0); [kipp(x - .03 + q * .052, f, -.15, q % 2, 1.1) for q in range(4)]; x += .28
        elif a == 3: [kasten(x - .03 + q * .055, f - .006, .05, .036, .018, .17, M["schwarz"], .004) for q in range(3)]; [kasten(x - .03 + q * .055, f - .030, .02 + .05 * ((q * 3 + n) % 3), .030, .045, .024, M[("rot", "blank", "blank")[q]], .005) for q in range(3)]; [lampe_klein(x - .03 + q * .055, f, -.10, .008, q != 1, "amber") for q in range(3)]; x += .20
        else: [rundskala(x + q * .085, f, .09, .036, .8) for q in range(2)]; kasten(x + .04, f - .004, -.03, .15, .006, .035, M["messing"], .002); [lampe_klein(x - .01 + q * .05, f, -.12, .009, random.random() < .7, ("teal", "amber", "amber")[q]) for q in range(3)]; x += .20


HOCH = .25                                                     # so weit ist die Blende hochgefahren
def bugfeld(k):
    """Ein Feld des Bugs mit Ausschnitt, Klemmrahmen, Bolzen und der halb hochgezogenen Panzerblende davor."""
    (x0, y0), (x1, y1) = BUG[k]; w = math.hypot(x1 - x0, y1 - y0); L = glasloch(k); xs = [p[0] for p in L]; b0, b1 = min(xs), max(xs)
    platte2d([(-w / 2 - .06, -.10), (w / 2 + .06, -.10), (w / 2 + .06, BAND + .12), (-w / 2 - .06, BAND + .12)], [L], .30, M["gruen2"], (0, .15, 0), fase=.016)
    # Innen: Klemmrahmen, Dichtung, Bolzen
    r = versetzt(L, .062); balken([(x, -.030, z) for x, z in r], .075, .124, M["gruen"], .014, zu=True); q = versetzt(L, .006); balken([(x, .02, z) for x, z in q], .07, .034, M["gummi"], .008, zu=True)
    for (ax, az), (bx, bz) in zip(r, r[1:] + r[:1]):
        l = math.hypot(bx - ax, bz - az); n = max(1, round(l / .21)); 
        for t in range(n): u = (t + .5) / n; schraube((ax + (bx - ax) * u, -.070, az + (bz - az) * u), .021, M["blank"], w=t * .7)
    # Aussen: zweiter Rahmen und die Blende aus Panzerlamellen
    balken([(x, .33, z) for x, z in versetzt(L, .05)], .10, .11, M["dunkel"], .012, zu=True)
    if k in (1, 2, 3):
        zo = max(p[1] for p in L) + HOCH; mi = (b0 + b1) / 2; br = b1 - b0 + .16
        for q in range(3): kasten(mi, .47 + .03 * q, zo + .14 - q * .135, br, .055, .165, M["gruen2"], .010, dreh=(-.34, 0, 0))
        n = max(5, int(br / .17)); za = [(mi - br / 2, .0)] + [v for i in range(n) for v in ((mi - br / 2 + (i + .18) * br / n, -.085), (mi - br / 2 + (i + .82) * br / n, -.085), (mi - br / 2 + (i + 1) * br / n, .0))] + [(mi + br / 2, .075), (mi - br / 2, .075)]
        platte2d(za, [], .05, M["dunkel"], (0, .575, zo - .215), dreh=(PI / 2 - .34, 0, 0), fase=.006); kasten(mi, .55, zo - .142, br - .05, .02, .055, M["warn"], .004, dreh=(-.34, 0, 0))
        for s in (-1, 1):                                      # Hubzylinder der Blende
            a, b = Vector((mi + s * (br / 2 - .03), .50, .55)), Vector((mi + s * (br / 2 - .03), .56, zo - .22)); v = b - a; d = v.to_track_quat("Z", "Y").to_euler(); rohr(*(a + v * .30), .040, v.length * .6, M["dunkel"], ecken=24).rotation_euler = d; rohr(*(a + v * .78), .020, v.length * .5, M["blank"], ecken=18).rotation_euler = d
    if k in (1, 3):                                            # Scheibenwischer
        s = 1 if k == 3 else -1; x = s * -.52; rohr(x, .36, .16, .050, .10, M["dunkel"], "Y", ecken=24); a = Vector((x, .40, .16)); b = a + Vector((s * .46, .01, .70)); v = b - a; rohr(*((a + b) / 2), .011, v.length, M["eisen"], ecken=10).rotation_euler = v.to_track_quat("Z", "Y").to_euler(); c = b + Vector((s * -.05, 0, -.02)); d = Vector((s * .50, 0, .76)).normalized(); o = kasten(*c, .024, .020, .86, M["gummi"], .004); o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    if k == 1:                                                 # Einschlag im Glas
        cx, cz = -.60, .50; random.seed(77); rohr(cx, .285, cz, .012, .012, M["papier"], "Y", ecken=10, fase=.003)
        for q in range(13): a = q * .483 + random.uniform(-.15, .15); l = random.uniform(.06, .24); m = l * .55; kabel([(cx, .285, cz), (cx + math.cos(a) * m, .285, cz + math.sin(a) * m), (cx + math.cos(a + random.uniform(-.16, .16)) * l, .285, cz + math.sin(a + random.uniform(-.16, .16)) * l)], .0017, M["papier"])
        for r_ in (.030, .065, .10): kabel([(cx + math.cos(a) * r_ * (1 + .12 * math.sin(a * 5)), .285, cz + math.sin(a) * r_ * (1 + .10 * math.cos(a * 4))) for a in [i * .42 for i in range(3 + int(r_ * 50))]], .0013, M["papier"])
    if k == 3:                                                 # geflickte Ecke
        setze(lambda: (kasten(0, 0, 0, .50, .024, .40, M["rostig"], .008), [schraube((sx * .20, -.014, sz * .15), .017, M["eisen"], w=sx) for sx in (-1, 0, 1) for sz in (-1, 1)], schrift("HAELT".replace("AE", "Ä"), (0, -.014, -.045), .12, .0008, M["papier"], fase=0, aus="CENTER")), Matrix.Translation((.75, -.085, .36)) @ Matrix.Rotation(-.06, 4, "Y"))


def bug():
    """Vorderwand: ein Bugfenster aus Panzerglas ueber die ganze Breite, wie das Visier einer Maschine."""
    M["warn"] = warnlack(); M["schirm"] = leucht("Schirm", (.10, .85, .62), .55); random.seed(5)
    for k, ((x0, y0), (x1, y1)) in enumerate(BUG):
        w = math.hypot(x1 - x0, y1 - y0); a = math.atan2(y1 - y0, x1 - x0); U = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0)) @ Matrix.Rotation(a, 4, "Z")
        setze(bugfeld, U @ Matrix.Translation((0, 0, SIMS)) @ Matrix.Rotation(-NEIG, 4, "X"), k)
        def unten():
            kasten(0, .14, SIMS / 2 - .05, w + .08, .28, SIMS, M["gruen2"], .010); kasten(0, .30, 4.84, w + .30, 1.0, 1.86, M["gruen2"], .016)
            kasten(0, -.06, SIMS - .005, w - .10, .20, .09, M["gruen"], .014); kasten(0, -.215, 4.03, w - .22, .05, .17, M["warn"], .008)
            for q in range(int(w / .24)): schraube((-w / 2 + .17 + q * .24, -.165, SIMS - .005), .016, M["blank"], w=q * .4)
            if k in (1, 2, 3):
                kasten(0, -.20, .52, w - .22, .36, 1.00, M["gruen"], .014); setze(pult, Matrix.Translation((0, -.27, 1.155)) @ Matrix.Rotation(-.72, 4, "X"), w - .22, k); kasten(0, -.445, .985, w - .22, .05, .05, M["blank"], .010)
                for q in range(int((w - .3) / .55) + 1): x = -w / 2 + .42 + q * .55; kasten(x, -.385, .55, .44, .02, .62, M["dunkel"], .010); [kasten(x, -.398, .36 + r * .045, .30, .010, .018, M["schwarz"], 0) for r in range(6)]; lampe_klein(x + .15, -.392, .76, .010, True, "amber")
            rohr(0, -.30, 3.90, .040, w - .2, M["eisen"], "X", ecken=20); rohr(0, -.34, 4.20, .024, w - .2, M["kupfer"], "X", ecken=16)
        setze(unten, U)
    # Stirnpfosten an den Knicken, mit Warnblech und Beschriftung
    EC = [BUG[0][1], BUG[1][1], BUG[3][0], BUG[4][0]]; WI = [math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) for b in BUG]
    for i, (x, y) in enumerate(EC):
        a = (WI[i] + WI[i + 1]) / 2; aus_ = Vector((-math.sin(a), math.cos(a), 0)); qu = Vector((math.cos(a), math.sin(a), 0)); h = BAND * math.cos(NEIG); t = BAND * math.sin(NEIG); p = [Vector((x, y, 0)) - aus_ * .05, Vector((x, y, SIMS)) - aus_ * .05, Vector((x, y, SIMS + h)) + aus_ * (t - .05), Vector((x, y, 5.7)) + aus_ * (t - .05)]
        balken(p, .25, .30, M["gruen"], .030, breit=qu)
        R_ = Matrix.Translation(Vector((x, y, SIMS)) - aus_ * .20) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-NEIG, 4, "X")
        def zier():
            kasten(0, -.012, .34, .21, .03, .56, M["warn"], .006); [schraube((s * .075, -.030, .34 + r * .235), .015, M["blank"], w=r + s) for s in (-1, 1) for r in (-1, 1)]
            for r in range(9): [schraube((s * .085, -.004, .76 + r * .20), .019, M["blank"], w=r * .6) for s in (-1, 1)]
            schrift(("K 1", "K 2", "K 3", "K 4")[i], (0, -.003, 1.27), .115, .0008, M["papier"], fase=0, aus="CENTER"); schrift("PANZERGLAS", (.028, -.003, 1.52), .055, .0008, M["papier"], fase=0, dreh=(PI / 2, -PI / 2, 0))
        setze(zier, R_)
    for x, y in ((-3.45, 4.86), (3.45, 4.86)): rohr(x, y - .06, 4.02, .06, .05, M["eisen"], ecken=24); kugel(x, y - .06, 3.97, .052, M["rotlicht"], .9); licht("POINT", (x, y - .16, 3.90), None, 1.6, (1.0, .10, .04), .05)


def huelle():
    # Boden aus Platten mit Fugen
    for i in range(-3, 4):
        for j in range(-3, 4):
            kasten(i * 1.5, j * 1.5 + .2, -.03 - random.uniform(0, .004), 1.485, 1.485, .06, M["riffel"], .008, seg=2)
            for a in (-1, 1):
                for b in (-1, 1): schraube((i * 1.5 + a * .67, j * 1.5 + .2 + b * .67, .0), .016, M["eisen"], dreh=(0, 0, 0), w=random.random())
    kasten(0, .2, -.35, 12, 12, .2, M["eisen"], 0)
    # Spanten: kantige Traeger mit Knotenblechen, dazwischen Panzerplatten
    ys = [-4.9, -2.9, -.9, 1.1, 3.1, 5.0]
    for y in ys:
        balken([(x, y, z) for x, z in hull(0)], .20, .30, M["gruen"], .016)
        for s in (-1, 1): balken([(x, y + s * .13, z) for x, z in hull(.16)], .10, .035, M["gruen2"], .006)
        H_ = hull(.185); O_ = hull(.10)
        for a, b in zip(H_, H_[1:]):
            a, b = Vector((a[0], y, a[1])), Vector((b[0], y, b[1])); l = (b - a).length; t_ = (b - a) / l; n = Vector((-t_.z, 0, t_.x))
            if n.dot(Vector((0, y, 2.6)) - (a + b) / 2) < 0: n = -n
            for q in range(int(l / .17)):
                p = a + t_ * (.10 + q * .17)
                for s in (-1, 1): niet(p + Vector((0, s * .13, 0)), .017, M["blank"], n.to_track_quat("Z", "Y").to_euler())
        for i in range(1, 7):
            (ax, az), (bx, bz), (cx, cz) = O_[i - 1], O_[i], O_[i + 1]; u = Vector((ax - bx, az - bz)).normalized(); v = Vector((cx - bx, cz - bz)).normalized(); e = Vector((bx, bz)); k = e + (u + v) * .02
            platte2d([tuple(k + u * .62), tuple(k + u * .50 + v * .18), tuple(k + v * .50 + u * .18), tuple(k + v * .62), tuple(k)], [], .27, M["gruen2"], (0, y, 0), fase=.010)
            for g, h in ((.14, .14), (.38, .06), (.06, .38)): p = k + u * g + v * h; [schraube((p.x, y + s * .146, p.y), .022, M["blank"], dreh=(s * PI / 2, 0, 0), w=g * 9) for s in (-1,)]
    for a, b in list(zip(ys, ys[1:])) + [(5.0, 6.6)]:
        m = (a + b) / 2; mm = random.choice([M["gruen2"], M["dunkel"]]); balken([(x, m, z) for x, z in hull(-.16)], b - a, .05, mm, .0)
        for x, z in ((-XW + .02, 1.05), (XW - .02, 1.05), (-XW + .02, 2.45), (XW - .02, 2.45)): kasten(x, m, z, .09, b - a, .12, M["eisen"], .01)
        # Zusatzpanzer auf den Schraegen
        H_ = hull(-.06)
        for i in (1, 2, 4, 5):
            (ax, az), (bx, bz) = H_[i], H_[i + 1]; w = math.atan2(bz - az, bx - ax); l = math.hypot(bx - ax, bz - az); setze(lambda: (kasten(0, 0, 0, l - .42, b - a - .55, .05, random.choice([M["gruen"], M["gruen2"], M["dunkel"], M["gruen2"]]), .012), [schraube((sx * (l / 2 - .30), sy * (b - a - .72) / 2, (-.028 if ax * 1 < 0 or 1 else .028)), .020, M["blank"], dreh=(PI, 0, 0)) for sx in (-1, 1) for sy in (-1, 0, 1)]), Matrix.Translation(((ax + bx) / 2, m, (az + bz) / 2)) @ Matrix.Rotation(-w, 4, "Y"))
    # Laengsrohre, Kanal und Kabel unter der Decke
    for x, z, r, m in ((-3.55, 3.75, .085, "rostig"), (-3.3, 3.95, .05, "kupfer"), (3.5, 3.8, .10, "eisen"), (3.22, 4.02, .045, "kupfer"), (3.1, 4.12, .03, "messing"), (-2.2, 5.05, .06, "eisen"), (2.35, 4.95, .07, "rostig")):
        rohr(x, .2, z, r, 11, M[m], "Y")
        for y in (-3.9, -1.9, .1, 2.1, 4.1): rohr(x, y, z, r * 1.35, .07, M["eisen"], "Y")
    kasten(1.15, .2, 5.28, .62, 10.4, .34, M["eisen"], .012); [kasten(1.15, y, 5.28, .68, .06, .40, M["gruen2"], .006) for y in (-4, -2, 0, 2, 4)]; [kasten(1.15, y + q * .05, 5.10, .46, .018, .02, M["schwarz"], 0) for y in (-3, -1, 1, 3) for q in range(-6, 7)]
    for k in range(9):
        x = random.choice([-1, 1]) * random.uniform(1.2, 3.0); y = random.uniform(-3, 3); z = 4.2 + random.uniform(0, .7); kabel([(x, y, z + .5), (x + .3, y + .7, z - random.uniform(.1, .5)), (x + random.uniform(-.4, .4), y + 1.6, z + .3)], random.uniform(.012, .026), M["gummi"])
    bug()
    # Traeger mit dem Namen, an Stangen unter der Decke
    for z in (3.98, 4.98): kasten(0, YV - .40, z, 6.2, .10, .09, M["gruen"], .012)
    for k in range(-4, 5): kasten(k * .66, YV - .40, 4.48, .045, .05, 1.0, M["gruen2"], .006, dreh=(0, .55 if k % 2 else -.55, 0))
    for s in (-1, 1): kasten(s * 3.06, YV - .40, 4.48, .09, .12, 1.12, M["gruen"], .012); kasten(s * 2.95, YV - .40, 5.30, .07, .07, .62, M["eisen"], .008)
    nietreihe((-3.0, YV - .455, 3.98), (3.0, YV - .455, 3.98), 32, .012, M["blank"])


def wandlampen():
    for x, y in ((-1, -2.9), (1, -2.9), (-1, 3.1), (1, 3.1), (-1, 1.1), (1, 1.1), (1, -.9)):
        X = x * (XW - .34); z = 2.45
        kasten(x * (XW - .20), y, z, .10, .16, .30, M["eisen"], .015); rohr(X, y, z, .055, .15, M["blank"]); kugel(X, y, z - .11, .062, M["birne2"]); rohrring((X, y, z - .11), .070, .078, .010, M["messing"], dreh=(0, 0, 0), ecken=24, fase=0)
        for k in range(4): w = k * PI / 2 + .4; kabel([(X + math.cos(w) * .07, y + math.sin(w) * .07, z - .04), (X + math.cos(w) * .085, y + math.sin(w) * .085, z - .12), (X, y, z - .21)], .004, M["blank"])
        licht("POINT", (x * (XW - .48), y, z - .12), None, 13, (1.0, .60, .30), .07)


def fahne(x, y, zo, b, h, dreh=0.0):
    """Lange Stofffahne, unten zum Schwalbenschwanz geschnitten. Weiss gebaut: die Farbe der Fraktion kommt spaeter im Browser."""
    vs, fs, nx, nz = [], [], 24, 60
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, v = i / nx * 2 - 1, j / nz; unten = h - (1 - abs(u)) * .16 * b * 1.4; z = -v * unten; f = v ** .7
            vs.append((u * b / 2 * (1 - .05 * v), .020 * math.sin(u * 5.2 + 1.1 + v * 1.2) * f + .012 * math.sin(u * 11 + v * 3) * f, z))
    for j in range(nz):
        for i in range(nx): a = j * (nx + 1) + i; fs.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("Fahne"); me.from_pydata(vs, [], fs); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new("Fahne", me); bpy.context.scene.collection.objects.link(o); o.location = (x, y, zo); o.rotation_euler = (0, 0, dreh); me.materials.append(M["fahne"]); m = o.modifiers.new("S", "SOLIDIFY"); m.thickness = .006
    T = Matrix.Translation((x, y, zo)) @ Matrix.Rotation(dreh, 4, "Z")
    for q, l in ((rohr(0, 0, .012, .018, b + .16, M["messing"], "X"), 0),): q.matrix_world = T @ Matrix.Translation(q.location) @ q.rotation_euler.to_matrix().to_4x4()
    for s in (-1, 1): p = T @ Vector((s * (b / 2 + .08), 0, .012)); kugel(p.x, p.y, p.z, .030, M["messing"])


def kram():
    """Was einen Raum bewohnt macht: Kabel am Boden, Gitter mit Glut darunter, Hocker, Ketten, Faesser."""
    for x, y, b, t_ in ((-2.25, .7, .62, 2.3), (2.55, -.6, .62, 1.9)):
        kasten(x, y, -.012, b + .10, t_ + .10, .03, M["eisen"], .008); kasten(x, y, .002, b, t_, .012, M["glut2"], 0)
        for k in range(int(t_ / .045)): kasten(x, y - t_ / 2 + .02 + k * .045, .010, b, .012, .022, M["blank"], .003)
        for q in (-1, 0, 1): kasten(x + q * b * .30, y, .008, .014, t_, .020, M["eisen"], 0)
    for p in ([(-1.6, 1.4, .02), (-2.0, 2.2, .03), (-2.6, 2.7, .02), (-2.9, 3.6, .02)], [(-1.55, 1.9, .02), (-2.1, 2.5, .02), (-2.5, 3.1, .03), (-3.1, 3.9, .02)], [(1.6, 1.3, .02), (2.2, 1.0, .03), (2.7, 1.5, .02)]): kabel(p, .022, M["gummi"])
    x, y = 1.55, -.55; rohr(x, y, .62, .19, .055, M["leder"], ecken=48, fase=.022); rohr(x, y, .34, .026, .56, M["blank"]); ring((x, y, .24), .15, .011, M["blank"], dreh=(0, 0, 0)); rohr(x, y, .02, .21, .035, M["eisen"], ecken=40, fase=.012)
    for x, y, z0, z1 in ((2.9, 4.3, 5.0, 3.1), (-1.9, 3.6, 5.6, 4.3)):
        for k in range(int((z0 - z1) / .055)): ring((x, y, z0 - k * .055), .024, .0065, M["eisen"], dreh=(PI / 2, 0, (k % 2) * PI / 2), ecken=16, flach=1.0)
        ring((x, y, z1 - .06), .05, .012, M["gelb"], ecken=24)
    for x, y, m in ((3.95, -3.3, "rot"), (3.4, -3.75, "gruen2"), (-3.9, -3.5, "gelb")):
        rohr(x, y, .44, .29, .86, M[m], ecken=48, fase=.02); [ring((x, y, z), .292, .012, M[m], dreh=(0, 0, 0)) for z in (.30, .58)]


def name_im_raum():
    """RUSTFRONT: gegossene Stahlbuchstaben auf dem Traeger, von kleinen Lampen angestrahlt."""
    n = lack("Buchstaben", (0.80, 0.66, 0.45), abrieb=.55, rost=.7, skala=1.5, schmutz=.6, matt=.5, kante=.03, versatz=7.)
    o = schrift("RUSTFRONT", (0, YV - .62, 4.045), 1.10, .055, n, fase=.012, aus="CENTER", abstand=1.03); bpy.context.view_layer.update(); b = o.dimensions.x
    kasten(0, YV - .60, 4.02, b + .3, .16, .035, M["eisen"], .008)
    for x in (-1.5, -.5, .5, 1.5):
        kabel([(x, YV - .45, 3.97), (x, YV - .95, 3.86), (x, YV - 1.12, 3.98)], .011, M["eisen"]); leuchte(x, YV - 1.12, 3.98, ziel=(x * 1.02, YV - .6, 4.55), kraft=46, r=.065)
    return b


# ── Kartentisch ────────────────────────────────────────────────────────
def kartentisch():
    z = 1.02; rl = math.sqrt(R * R - (G.z - z) ** 2)            # Hoehe der Platte, Loch
    x0, y0 = G.x, G.y
    rohrring((x0, y0, z - .04), rl + .045, 1.72, .08, M["gruen"], dreh=(0, 0, 0), ecken=96, fase=.016)
    rohrring((x0, y0, z + .012), rl + .028, rl + .20, .045, M["messing"], dreh=(0, 0, 0), ecken=192, fase=.010)
    rohrring((x0, y0, z + .008), 1.62, 1.74, .05, M["messing"], dreh=(0, 0, 0), ecken=192, fase=.012)
    rohrring((x0, y0, z - .22), rl + .02, rl + .06, .40, M["schwarz"], dreh=(0, 0, 0), ecken=96, fase=0)
    for k in range(144):                                        # Gradteilung
        w = k * PI / 72; g = k % 6 == 0; r = rl + .115 + (0 if g else .02); kasten(x0 + math.cos(w) * r, y0 + math.sin(w) * r, z + .0355, .10 if g else .05, .0045, .002, M["schwarz"], 0, dreh=(0, 0, w))
    for k in range(12):                                         # Rollen, auf denen die Kugel laeuft
        w = (k + .5) * PI / 6; c, s = math.cos(w), math.sin(w); q = rl + .085; kasten(x0 + c * (q + .07), y0 + s * (q + .07), z + .075, .11, .13, .085, M["blank"], .012, dreh=(0, 0, w)); rohr(x0 + c * (q + .005), y0 + s * (q + .005), z + .085, .038, .085, M["gummi"], "X", ecken=28).rotation_euler = (PI / 2, 0, w); schraube((x0 + c * (q + .10), y0 + s * (q + .10), z + .117), .014, M["messing"], dreh=(0, 0, 0))
    for k in range(48): w = k * PI / 24 + .03; niet((x0 + math.cos(w) * 1.56, y0 + math.sin(w) * 1.56, z + .001), .015, M["blank"], dreh=(0, 0, 0))
    # Trommel darunter
    rohrring((x0, y0, .50), 1.46, 1.52, .88, M["gruen2"], dreh=(0, 0, 0), ecken=48, fase=.01)
    rohrring((x0, y0, .06), 1.44, 1.66, .12, M["eisen"], dreh=(0, 0, 0), ecken=48, fase=.02)
    for k in range(16):
        w = k * PI / 8; c, s = math.cos(w), math.sin(w); kasten(x0 + c * 1.54, y0 + s * 1.54, .50, .06, .10, .86, M["gruen"], .012, dreh=(0, 0, w))
        for q in range(6): niet((x0 + c * 1.575, y0 + s * 1.575, .16 + q * .14), .014, M["blank"], dreh=(PI / 2, 0, w + PI / 2))
        w2 = w + PI / 16; c, s = math.cos(w2), math.sin(w2)
        if k % 2 == 0:
            kasten(x0 + c * 1.525, y0 + s * 1.525, .52, .02, .34, .40, M["dunkel"], .008, dreh=(0, 0, w2))
            for q in range(6): kasten(x0 + c * 1.54, y0 + s * 1.54, .40 + q * .048, .012, .24, .016, M["schwarz"], 0, dreh=(0, 0, w2))
        else:                                                   # Lampe hinter Gitter
            dr = (PI / 2, 0, w2 + PI / 2); rohr(x0 + c * 1.535, y0 + s * 1.535, .55, .078, .05, M["messing"], "X", ecken=40, fase=.008).rotation_euler = dr; rohr(x0 + c * 1.560, y0 + s * 1.560, .55, .056, .010, M["tischlicht"], "X", ecken=40).rotation_euler = dr
            for q in (-.026, 0, .026): kasten(x0 + c * 1.572 - s * q, y0 + s * 1.572 + c * q, .55, .010, .007, .13, M["eisen"], .002, dreh=(0, 0, w2))
            for v in (-1, 1): niet((x0 + c * 1.572 - s * v * .098, y0 + s * 1.572 + c * v * .098, .55), .012, M["blank"], dreh=(PI / 2, 0, w2 + PI / 2))
    # auf der Platte: Zirkel, Karten, Becher, Hebel
    for w, d_ in ((-2.35, .3), (-.62, -.4), (.5, 1.2), (2.6, .7)):
        p = (x0 + math.cos(w) * 1.42, y0 + math.sin(w) * 1.42)
        for q in range(3): kasten(p[0] + q * .02, p[1] - q * .015, z + .003 + q * .003, .34, .25, .0025, M["papier"], 0, dreh=(0, 0, w + d_ + q * .2))
    becher(x0 + math.cos(-.42) * 1.46, y0 + math.sin(-.42) * 1.46, z); becher(x0 + math.cos(2.2) * 1.45, y0 + math.sin(2.2) * 1.45, z, M["gruen"])
    for w in (-1.95, -1.86, -1.77, -1.35, -1.26):              # Stellhebel vorn am Rand
        c, s = math.cos(w), math.sin(w); q = 1.49; rohr(x0 + c * q, y0 + s * q, z + .02, .035, .03, M["blank"], ecken=28); o = rohr(x0 + c * (q + .02), y0 + s * (q + .02), z + .10, .009, .16, M["blank"], ecken=14); o.rotation_euler = (random.uniform(-.4, .4), 0, w); v = o.rotation_euler.to_matrix() @ Vector((0, 0, .085)); kugel(o.location.x + v.x, o.location.y + v.y, o.location.z + v.z, .021, M["rot"] if w in (-1.86, -1.26) else M["schwarz"])


def haengelampe():
    x, y, z = G.x - .15, G.y - .35, 4.72
    kegel(x, y, z, .62, .16, .34, M["gruen"], ecken=96, offen=True); rohr(x, y, z + .24, .11, .18, M["messing"]); rohr(x, y, z + 1.4, .016, 2.3, M["eisen"], ecken=16); ring((x, y, z - .17), .62, .012, M["messing"], dreh=(0, 0, 0))
    kugel(x, y, z - .02, .11, M["birne"])
    for k in range(3): w = k * 2.094; kabel([(x + math.cos(w) * .55, y + math.sin(w) * .55, z - .12), (x + math.cos(w) * .3, y + math.sin(w) * .3, z + .5), (x, y, z + 1.1)], .006, M["eisen"])


# ── Fernschreiber-Pult ─────────────────────────────────────────────────
def fernschreiber(hoch, kippen, b=.64, h=.84):
    """Papierflaeche mit Mitte (0,0,hoch), um kippen nach hinten geneigt. Gibt die Ecken der Papierflaeche."""
    vor = set(bpy.data.objects)
    # am Nullpunkt gebaut, Papier in der xz-Ebene bei y=0
    kasten(0, .06, 0, b + .16, .08, h + .10, M["gruen"], .018)
    for s in (-1, 1):
        kasten(s * (b / 2 + .035), .0, 0, .045, .06, h + .12, M["blank"], .010)
        for q in range(9): schraube((s * (b / 2 + .035), -.032, -h / 2 + .03 + q * (h - .06) / 8), .010, M["messing"], w=q)
    rohr(0, -.005, h / 2 + .035, .042, b + .02, M["gummi"], "X");
    for s in (-1, 1): drehknopf_quer = rohr(s * (b / 2 + .10), -.005, h / 2 + .035, .045, .05, M["schwarz"], "X", ecken=24, fase=.008)
    kasten(0, .035, h / 2 + .12, b + .20, .18, .13, M["gruen"], .025); rohr(0, .04, h / 2 + .22, .07, b - .06, M["papier"], "X", ecken=64); kasten(0, -.058, h / 2 + .125, .26, .006, .05, M["messing"], .003)
    for x in (-.24, .24): lampe_klein(x, -.058, h / 2 + .125, .011, True, "amber" if x < 0 else "teal")
    flaeche(0, .0185, 0, b, h, M["papier"])
    # Fuss des Kopfes: Tastenreihe und Hebel
    kasten(0, .01, -h / 2 - .105, b + .20, .16, .13, M["gruen"], .022);
    for k in range(10): rohr(-.27 + k * .06, -.085, -h / 2 - .105, .021, .035, M["schwarz"], "Y", ecken=24, fase=.005); rohr(-.27 + k * .06, -.104, -h / 2 - .105, .016, .004, M["papier"], "Y", ecken=20, fase=0)
    bpy.context.view_layer.update(); T = Matrix.Translation((0, 0, hoch)) @ Matrix.Rotation(-kippen, 4, "X")
    for o in bpy.data.objects:
        if o not in vor: o.matrix_world = T @ o.matrix_world
    ecken = [T @ Vector((x, .012, z)) for x, z in ((-b / 2, h / 2), (b / 2, h / 2), (b / 2, -h / 2), (-b / 2, -h / 2))]
    # Saeule
    u = hoch - math.cos(kippen) * (h / 2 + .10); yb = -math.sin(-kippen) * (h / 2) * -1
    kasten(0, .16 + math.sin(kippen) * -.10, u / 2 + .06, .50, .30, max(.2, u + .12), M["gruen2"], .02); kasten(0, .14, .05, .74, .56, .10, M["eisen"], .02)
    for s in (-1, 1): kasten(s * .26, .12, u / 2 + .05, .05, .34, u, M["gruen"], .01); kabel([(s * .2, .30, u), (s * .3, .5, u * .5), (s * .25, .7, .03)], .017, M["gummi"])
    return ecken


# ── Terminal: A Schreibtisch, B in der Wand ────────────────────────────
def roehre(b, h, y, zc, tief=.055, sicht=True):
    """Gewoelbte Bildroehre; Mitte (0,y,zc), Woelbung nach vorn."""
    n = 28; vs, fs = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n * 2 - 1, j / n * 2 - 1; vs.append((u * b / 2, y - tief * (1 - .5 * u * u - .5 * v * v), zc + v * h / 2))
    for j in range(n):
        for i in range(n): a = j * (n + 1) + i; fs.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new("Roehre"); me.from_pydata(vs, [], fs); o = bpy.data.objects.new("Roehre", me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    n_ = Netz("Phosphor"); p = n_.k("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value = (.010, .012, .011, 1); p.inputs["Roughness"].default_value = .06; n_.l(p.outputs[0], n_.raus.inputs[0]); o.data.materials.append(n_.m)
    p.inputs["Emission Color"].default_value = (*roehre.farbe, 1); p.inputs["Emission Strength"].default_value = roehre.kraft; return o


roehre.farbe, roehre.kraft = (1.0, .36, .05), .16


def rundrahmen(b, h, r, dick, tief, y, zc, mat, fase=.01):
    """Rahmen mit runden Ecken aus einer Platte mit Loch."""
    def rr(b, h, r, n=8): return [(sx * (b / 2 - r) + r * math.cos(a), sz * (h / 2 - r) + r * math.sin(a)) for sx, sz, a0 in ((1, 1, 0), (-1, 1, PI / 2), (-1, -1, PI), (1, -1, 1.5 * PI)) for a in [a0 + q / n * PI / 2 for q in range(n + 1)]]
    return platte2d(rr(b + 2 * dick, h + 2 * dick, r + dick * .6), [rr(b, h, r)], tief, mat, (0, y, zc), fase=fase)


def tasten(x0, x1, y, z, reihen, neig, b=.034, luft=.007, fz=None):
    """Tastatur mit runden Mulden; liegt auf einer geneigten Flaeche."""
    n = int((x1 - x0) / (b + luft))
    for r in range(reihen):
        vers = (r % 3) * .012
        for k in range(n):
            x = x0 + b / 2 + k * (b + luft) + vers
            if x > x1 - b / 2: continue
            if r == reihen - 1 and not (n * .28 < k < n * .68): pass
            m = M["beige"] if (k + r * 3) % 11 else M["rot"]
            if r == reihen - 1 and k == n // 2: kasten(x, y - r * (b + luft), z - r * (b + luft) * math.tan(neig), b * 6.5, b, .020, M["beige"], .006, dreh=(-neig * -1, 0, 0)); continue
            if r == reihen - 1 and abs(k - n // 2) < 4: continue
            kasten(x, y - r * (b + luft), z - r * (b + luft) * math.tan(neig), b, b, .020, m, .006, dreh=(neig, 0, 0))


def terminal_tisch():
    """Alter Stahlschreibtisch mit schwerer Roehre. Gibt die Ecken der Bildflaeche."""
    z = .78
    kasten(0, .02, z - .02, 1.75, .82, .04, M["linol"], .008); kasten(0, .02, z - .035, 1.78, .85, .022, M["blank"], .008)
    for s in (-1, 1):
        kasten(s * .66, .06, .38, .40, .68, .70, M["gruen"], .012)
        for q in range(3): kasten(s * .66, -.29, .16 + q * .22, .36, .02, .20, M["gruen"], .008); kasten(s * .66, -.315, .20 + q * .22, .12, .02, .018, M["blank"], .005); kasten(s * .66, -.303, .125 + q * .22, .10, .004, .035, M["messing"], .002)
    kasten(0, .40, .5, 1.0, .03, .5, M["gruen2"], .005)
    b, h, zc, yf = .56, .47, z + .12 + .345, -.10
    kasten(0, yf + .36, zc, .80, .62, .70, M["beige"], .055, seg=6); kasten(0, yf + .75, zc, .56, .22, .50, M["beige"], .05, seg=5)
    rundrahmen(b + .02, h + .02, .075, .055, .075, yf + .015, zc + .035, M["beige"], .016); rundrahmen(b - .012, h - .012, .07, .035, .05, yf + .045, zc + .035, M["schwarz"], .010)
    roehre(b, h, yf + .058, zc + .035)
    zk = zc - .285
    kasten(0, yf + .035, zk, .74, .02, .075, M["dunkel"], .006)
    for k, x in enumerate((-.30, -.23, -.16)): drehknopf(x, yf + .024, zk, .019, M["schwarz"], -.8 + k * .7)
    kasten(.02, yf + .022, zk, .17, .006, .034, M["messing"], .003); schrift("WERFT 7", (.02, yf + .017, zk - .010), .030, .001, M["schwarz"], fase=0, aus="CENTER")
    for k, x in enumerate((.17, .20, .23)): lampe_klein(x, yf + .024, zk, .008, k != 1, ("amber", "amber", "rotlicht")[k])
    kipp(.31, yf + .024, zk, True, 1.6)
    for k in range(12): kasten(-.18 + k * .033, yf + .36, zc + .352, .014, .40, .006, M["schwarz"], 0)
    kasten(0, .02 + .06, z + .06, .52, .46, .12, M["dunkel"], .02)
    # Tastatur
    kasten(0, -.285, z + .030, .70, .24, .060, M["beige"], .018, dreh=(.12, 0, 0)); kasten(0, -.285, z + .060, .64, .19, .010, M["schwarz"], .004, dreh=(.12, 0, 0)); tasten(-.31, .31, -.215, z + .082, 4, .12)
    kabel([(.30, -.20, z + .03), (.42, -.06, z + .012), (.36, .10, z + .02)], .009, M["gummi"])
    # Kram
    leuchte(-.72, .05, z + .50, ziel=(-.45, -.30, z), kraft=9, r=.085); kabel([(-.80, .22, z), (-.82, .20, z + .40), (-.74, .08, z + .53)], .012, M["blank"]); rohr(-.80, .22, z + .012, .075, .024, M["dunkel"])
    for q in range(5): kasten(-.60 + q * .006, -.22 + q * .004, z + .002 + q * .0025, .21, .30, .002, M["papier"], 0, dreh=(0, 0, .15 + q * .05))
    becher(-.48, .0, z, M["rot"]); rohr(-.55, -.20, z + .018, .004, .15, M["gelb"], "X", ecken=6, fase=0)
    # Drucker mit Endlospapier rechts
    kasten(.64, .10, z + .10, .36, .40, .20, M["dunkel"], .02); kasten(.64, .06, z + .205, .30, .20, .014, M["schwarz"], .004); strang([(.64, -.02, z + .20), (.64, .02, z + .30), (.64, .12, z + .40), (.64, .26, z + .42), (.64, .34, z + .30)], .24, .0012, M["papier"], 0, breit=(1, 0, 0))
    rohr(.50, -.30, z + .04, .035, .08, M["blank"]); [rohr(.50 + .012 * math.cos(q * 2), -.30 + .012 * math.sin(q * 2), z + .10, .0035, .14, M[("gelb", "rot", "gruen")[q]], ecken=6, fase=0) for q in range(3)]
    licht('AREA', (0, yf - .02, zc + .03), (0, -1, zc - .55), 2.6, (1.0, .48, .13), b, h)
    # Wand dahinter: Schalttafel, Rohre
    kasten(0, .60, 1.55, 1.9, .05, 1.3, M["dunkel"], .012)
    for x in (-.80, .80):
        for q in range(5): lampe_klein(x, .57, 1.15 + q * .11, .010, random.random() < .7, random.choice(["amber", "teal", "rotlicht"])); kipp(x + (.07 if x < 0 else -.07), .57, 1.15 + q * .11, random.random() < .5, 1.3)
    for x in (-.62, .62): rohr(x, .54, 1.78, .028, .80, M["kupfer"]); [rohr(x, .54, z_, .040, .05, M["messing"], ecken=20) for z_ in (1.40, 2.16)]
    kabel([(-.2, .50, z + .3), (-.45, .56, 1.5), (-.5, .54, 1.9), (-.40, .575, 2.12)], .020, M["gummi"]); kabel([(.15, .50, z + .4), (.45, .57, 1.6), (.46, .55, 1.9), (.36, .575, 2.14)], .016, M["gummi"])
    # Stuhl angedeutet, seitlich
    rohr(1.12, -.35, .47, .19, .05, M["leder"], ecken=40, fase=.02); rohr(1.12, -.35, .24, .025, .44, M["blank"]); rohr(1.12, -.35, .02, .20, .03, M["eisen"])
    y_ = yf + .058
    return dict(b=b, h=h, y=y_, z=zc + .035, tief=.055)


def terminal_wand():
    """Grosse, fast runde Roehre im Panzerstahl, daneben Bandmaschinen und Lampenfelder."""
    b, h, zc, yf = .66, .60, 1.46, .0
    kasten(0, .30, 1.35, 2.9, .5, 2.7, M["gruen2"], .02)
    rundrahmen(b + .05, h + .05, .17, .12, .09, yf + .0, zc, M["gruen"], .02); rundrahmen(b - .01, h - .01, .16, .05, .07, yf + .035, zc, M["schwarz"], .012); roehre(b, h, yf + .06, zc, .07)
    for k in range(20):
        w = k * PI / 10; q = 1 / max(abs(math.cos(w)) / (b / 2 + .10), abs(math.sin(w)) / (h / 2 + .10)); q = min(q, .50); schraube((math.cos(w) * q, yf - .055, zc + math.sin(w) * q), .020, M["blank"], w=k)
    # Pult
    kasten(0, -.20, .92, 1.5, .52, .10, M["gruen"], .02, dreh=(.20, 0, 0)); kasten(0, .0, .45, 1.36, .30, .86, M["gruen2"], .015)
    kasten(0, -.225, .985, .82, .26, .012, M["schwarz"], .004, dreh=(.20, 0, 0)); tasten(-.40, .40, -.135, 1.022, 5, .20, b=.038)
    for s in (-1, 1):
        for q in range(4): drehknopf_ = rohr(s * (.50 + (q % 2) * .10), -.17 - (q // 2) * .10, 1.00 - (q // 2) * .02, .030, .035, M["schwarz"], ecken=28, fase=.005); drehknopf_.rotation_euler = (.20, 0, 0)
    licht('AREA', (0, yf - .06, zc), (0, -1, zc - .6), 3.4, (.35, 1.0, .45), b, h)
    # Bandmaschinen links, Lampenfeld rechts
    for z in (1.10, 1.72):
        kasten(-.96, .02, z + .02, .62, .10, .54, M["dunkel"], .012)
        for x in (-1.10, -.82):
            rohr(x, -.045, z + .08, .115, .022, M["blank"], "Y", ecken=64); rohr(x, -.055, z + .08, .078, .024, M["leder"], "Y", ecken=48); rohr(x, -.07, z + .08, .026, .03, M["schwarz"], "Y", ecken=24)
            for q in range(3): w = q * 2.094 + z; rohr(x + math.cos(w) * .090, -.058, z + .08 + math.sin(w) * .090, .020, .006, M["schwarz"], "Y", ecken=20, fase=0)
        kasten(-.96, -.04, z - .14, .16, .03, .06, M["blank"], .008); kabel([(-1.12, -.055, z - .03), (-1.02, -.06, z - .12), (-.90, -.06, z - .12), (-.80, -.055, z - .03)], .002, M["leder"])
        for q in range(4): lampe_klein(-1.18 + q * .05, -.035, z - .19, .007, q % 2 == 0)
    kasten(.96, .02, 1.45, .62, .10, 1.10, M["dunkel"], .012)
    for r in range(12):
        for q in range(8): lampe_klein(.72 + q * .068, -.032, 1.00 + r * .068, .011, random.random() < .42, "amber" if r < 9 else random.choice(["teal", "rotlicht"]))
    for x in (.80, 1.0, 1.14): rundskala(x, -.03, 1.90, .05)
    leuchte(-.35, -.42, 2.35, ziel=(0, -.15, .95), kraft=9, r=.085); leuchte(.35, -.42, 2.35, ziel=(0, -.15, .95), kraft=9, r=.085)
    for x in (-.35, .35): kabel([(x, .06, 2.45), (x, -.25, 2.62), (x, -.42, 2.37)], .011, M["blank"])
    for z in (.10, 2.62): nietreihe((-1.4, .045, z), (1.4, .045, z), 30, .014, M["blank"])
    return dict(b=b, h=h, y=yf + .06, z=zc, tief=.07)


# ── Funk ───────────────────────────────────────────────────────────────
def funk():
    """Grosses Funkgeraet mit beleuchteter Senderskala. Gibt die Ecken der Skala."""
    b, h, zc, yf = .80, .74, 1.60, .0
    kasten(0, .30, 1.36, 1.24, .56, 1.60, M["gruen"], .035, seg=5); kasten(0, .02, 1.36, 1.14, .03, 1.50, M["dunkel"], .010)
    rundrahmen(b, h, .04, .040, .05, yf - .01, zc, M["messing"], .008)
    f = leucht("Skalenlicht", (1.0, .50, .15), .35); licht("AREA", (0, yf - .06, zc), (0, -1, zc - .5), 5, (1.0, .58, .24), b, h); flaeche(0, yf + .003, zc, b, h, f)
    z = 1.06
    rohr(0, -.02, z, .098, .03, M["blank"], "Y", ecken=72); drehknopf(0, -.03, z, .078, M["schwarz"], .5)
    for k in range(40): w = k * PI / 20; kasten(math.sin(w) * .092, -.037, z + math.cos(w) * .092, .003, .002, .010, M["schwarz"], 0, dreh=(0, w, 0))
    for s in (-1, 1): rundskala(s * .23, .004, z + .03, .058, 1.0); drehknopf(s * .37, .004, z + .04, .030, M["schwarz"], s * .8); drehknopf(s * .48, .004, z + .04, .022, M["messing"], -s * .5)
    for k in range(9):
        if abs(k - 4) > 1: kipp(-.48 + k * .12, .004, z - .11, k % 3 > 0, 1.6)
    for s in (-1, 1):
        for q in range(4): schraube((s * .545, .003, .68 + q * .455), .015, M["blank"], w=q)
    # Tisch, Mikrofon, Kopfhoerer, Morsetaste
    kasten(0, -.10, .60, 1.9, .86, .05, M["holz"], .012); kasten(0, .1, .30, 1.7, .5, .56, M["gruen2"], .012)
    rohr(-.40, -.34, .640, .055, .03, M["dunkel"]); kabel([(-.40, -.34, .65), (-.40, -.33, .80), (-.36, -.36, .92)], .010, M["blank"]); o = rohr(-.35, -.375, .945, .034, .055, M["blank"], "Y", ecken=32, fase=.008); ring((-.35, -.40, .945), .030, .004, M["schwarz"])
    kasten(.36, -.34, .64, .10, .17, .022, M["holz"], .006); rohr(.36, -.37, .672, .020, .016, M["schwarz"]); kasten(.36, -.31, .660, .016, .13, .008, M["messing"], .002)
    ring((.78, -.02, 1.38), .10, .010, M["blank"], dreh=(PI / 2, 0, 0)); [rohr(.78 + s * .10, -.03, 1.33, .045, .04, M["schwarz"], "X", ecken=32, fase=.01) for s in (-1, 1)]; rohr(.70, .02, 1.50, .008, .12, M["blank"], "Y")
    for q in range(4): kasten(.62 + q * .008, -.30, .628 + q * .003, .24, .32, .002, M["papier"], 0, dreh=(0, 0, -.2 + q * .06))
    becher(-.72, -.22, .625)
    # Seitenregale voller Geraete
    for s in (-1, 1):
        for z_, hh in ((.63, .46), (1.12, .50), (1.66, .44), (2.14, .42)): geraet(s * 1.02, .24, z_, .74, hh, random.choice([M["gruen"], M["beige"], M["dunkel"]]), .8)
    for x_, hh in ((-.33, .36), (.33, .40)): geraet(x_, .26, 2.18, .60, hh, random.choice([M["gruen"], M["dunkel"]]), .7)
    for k in range(5): x_ = -.6 + k * .3; kabel([(x_, .5, 2.5), (x_ + .1, .35, 3.0), (x_ * .7, .3, 3.6)], .015, M["gummi"])
    leuchte(-.62, -.36, 1.95, ziel=(-.1, -.25, .62), kraft=6, r=.075); leuchte(.62, -.36, 1.95, ziel=(.2, -.25, .62), kraft=6, r=.075)
    for s in (-1, 1): kabel([(s * .62, .02, 1.98), (s * .62, -.2, 2.10), (s * .62, -.36, 1.97)], .010, M["blank"])
    return dict(b=b, h=h, y=yf - .002, z=zc)


# ── Werkbank ───────────────────────────────────────────────────────────
def gewehr(x, y, z, l, m1, m2, spiegel=1):
    s = spiegel; kasten(x, y, z, l * .42, .035, .055, m1, .008); rohr(x + s * l * .36, y, z + .012, .009, l * .42, M["eisen"], "X", ecken=16); rohr(x + s * l * .30, y, z - .008, .016, l * .20, m2, "X", ecken=16)
    kasten(x - s * l * .33, y, z - .022, l * .24, .034, .075, m2, .012, dreh=(0, s * -.10, 0)); kasten(x - s * l * .10, y, z - .065, .035, .026, .09, m2, .006, dreh=(0, s * .3, 0)); kasten(x + s * l * .04, y, z - .075, .045, .024, .12, M["eisen"], .006, dreh=(0, s * -.15, 0)); rohr(x + s * l * .0, y, z + .055, .014, .14, M["schwarz"], "X", ecken=20)


def werkbank(hochkant=False):
    """Werkbank mit Etikettentafel und beleuchtetem Fach. Gibt Tafel und Fach."""
    z = .90
    if hochkant: vb, vh, vx, vz, tb, th, tx, tz, tk = .92, .60, 0, 1.92, .92, 1.02, 0, 1.06, .0
    else: vb, vh, vx, vz, tb, th, tx, tz, tk = 1.22, .98, .53, 1.60, .86, 1.12, -.70, 1.62, 0
    if not hochkant:
        kasten(0, -.10, z - .035, 3.0, .86, .07, M["holz"], .012); kasten(0, -.52, z - .04, 3.0, .03, .09, M["blank"], .008)
        for x in (-1.3, -.43, .43, 1.3): kasten(x, -.10, z / 2 - .04, .08, .70, z - .08, M["gruen"], .012)
        for x in (-.87, 0, .87):
            for q in range(2): kasten(x, -.38, .25 + q * .32, .76, .30, .29, M["gruen2"], .012); kasten(x, -.54, .30 + q * .32, .18, .02, .02, M["blank"], .005)
    # Rueckwand
    if hochkant: kasten(0, .34, 1.75, 3.3, .06, 2.4, M["dunkel"], .012)
    else: platte2d([(-1.65, .55), (1.65, .55), (1.65, 2.95), (-1.65, 2.95)], [[(vx - vb / 2 - .02, vz - vh / 2 - .02), (vx + vb / 2 + .02, vz - vh / 2 - .02), (vx + vb / 2 + .02, vz + vh / 2 + .02), (vx - vb / 2 - .02, vz + vh / 2 + .02)]], .06, M["dunkel"], (0, .34, 0), fase=.010)
    # Tafel links
    kasten(tx, .255, tz, tb + .12, .10, th + .12, M["gruen"], .018); kasten(tx, .200, tz, tb, .02, th, M["dunkel"], .004)
    for sx in (-1, 1):
        for q in range(5): schraube((tx + sx * (tb / 2 + .030), .204, tz + (q - 2) * th / 4.3), .012, M["blank"], w=q)
    # Fach rechts: Kasten mit Licht darin
    t = .82; d = .03; my = t / 2 - .01
    for sx in (-1, 1): kasten(vx + sx * (vb / 2 + d / 2), my, vz, d, t, vh + 2 * d, M["gruen2"], .006); [kasten(vx + sx * (vb / 2 - .006), .16 + q * .20, vz, .014, .05, vh, M["eisen"], .003) for q in range(4)]
    for sz in (-1, 1): kasten(vx, my, vz + sz * (vh / 2 + d / 2), vb + 2 * d, t, d, M["gruen2"], .006)
    kasten(vx, t - .02, vz, vb + .06, .02, vh + .06, M["dunkel"], 0)
    # Kleiner Hangar: Wellblech hinten, Leuchtstaebe, Riffelboden mit Warnkante
    for q in range(25): kasten(vx - vb / 2 + .025 + q * vb / 25, t - .036, vz, .024, .018, vh, M["gruen2"], .006)
    for sx in (-1, 1): kasten(vx + sx * (vb / 2 - .045), t - .07, vz + .02, .022, .022, vh * .74, M["stab"], .004); kasten(vx + sx * (vb / 2 - .045), t - .052, vz + .02, .046, .020, vh * .80, M["schwarz"], .004)
    kasten(vx, my, vz - vh / 2 + .004, vb, t - .02, .010, M["riffel2"], 0); kasten(vx, .045, vz - vh / 2 + .010, vb, .05, .006, M["warn2"], 0); kasten(vx, t - .10, vz + vh / 2 - .05, vb * .9, .05, .05, M["eisen"], .006)
    for q in range(3): kabel([(vx - .35 + q * .31, t - .06, vz + vh / 2), (vx - .30 + q * .31, t - .09, vz + vh / 2 - .10 - .03 * q), (vx - .20 + q * .31, t - .06, vz + vh / 2)], .008, M["gummi"])
    if 1: rundrahmen_ = platte2d([(-vb / 2 - .07, -vh / 2 - .07), (vb / 2 + .07, -vh / 2 - .07), (vb / 2 + .07, vh / 2 + .07), (-vb / 2 - .07, vh / 2 + .07)], [[(-vb / 2, -vh / 2), (vb / 2, -vh / 2), (vb / 2, vh / 2), (-vb / 2, vh / 2)]], .03, M["messing"], (vx, -.01, vz), fase=.006)
    for sx in (-1, 1):
        for sz in (-1, 1): schraube((vx + sx * (vb / 2 + .035), -.032, vz + sz * (vh / 2 + .035)), .013, M["eisen"], w=sx * .3)
    licht("AREA", (vx, .16, vz + vh / 2 - .01), (vx, .44, vz - vh / 2), 7, (1.0, .70, .40), vb * .8, .10); licht("AREA", (vx, t - .12, vz - vh / 2 + .02), (vx, t - .10, vz), 2.2, (1.0, .34, .10), vb * .7, .05); [licht("AREA", (vx + sx * (vb / 2 - .05), t - .09, vz), (vx - sx * .2, .1, vz), 1.5, (.16, .95, .80), .03, vh * .7) for sx in (-1, 1)]
    if not hochkant:
        # Waffen und Werkzeug an der Wand
        vor_ = set(bpy.data.objects)
        kasten(.52, .30, 2.26, 1.25, .02, .035, M["eisen"], .004)
        for x_ in (.0, .34, .70, 1.04): rohr(x_, .24, 2.265, .008, .12, M["messing"], "Y", ecken=14)
        for q in range(26): w_ = (q - 12.5) / 12.5; x_ = .17 + w_ * .155; z_ = 2.235 - .11 * (1 - w_ * w_); rohr(x_, .235, z_, .0105, .085, M["messing"], ecken=14, fase=.002).rotation_euler = (0, w_ * -.42, 0); kasten(x_, .236, z_ - .004, .020, .016, .020, M["eisen"], .002, dreh=(0, w_ * -.42, 0))
        for q in range(7): ring((.70, .245 - q * .006, 2.19 - q * .003), .095 + (q % 3) * .005, .0085, M["gummi"], ecken=56)
        _rev([(.150, -.020), (.140, -.004), (.126, .020), (.112, .060), (.080, .098), (.040, .116), (.001, .120)], 48, "Helm", (1.04, .20, 2.12), (-PI / 2 - .25, 0, 0), M["gruen"])
        kugel(.34, .24, 2.10, .088, M["gummi"], 1.15); [rohr(.34 + s_ * .040, .165, 2.125, .031, .03, M["roehre"], "Y", ecken=32, fase=.004) for s_ in (-1, 1)]; [ring((.34 + s_ * .040, .150, 2.125), .032, .005, M["blank"], ecken=32) for s_ in (-1, 1)]; rohr(.34, .145, 2.045, .036, .07, M["eisen"], "Y", ecken=36, fase=.006); kabel([(.34, .24, 2.265), (.30, .235, 2.20), (.28, .24, 2.12)], .006, M["leder"])
        for o_ in bpy.data.objects:
            if o_ not in vor_: o_.location.z += .40
        for k, x in enumerate((-1.10, -1.0, -.90, -.78, -.66, -.52, -.40, -.30)):
            rohr(x, .295, 2.42 - (k % 3) * .02, .009 + .003 * (k % 2), .20 + .03 * (k % 3), M["blank"], ecken=16); (kasten(x, .29, 2.54, .06, .03, .035, M["blank"], .006) if k % 3 == 0 else ring((x, .295, 2.55), .020, .006, M["blank"], ecken=24) if k % 3 == 1 else rohr(x, .295, 2.31, .016, .10, M["rot"], ecken=20))
        # Schraubstock und Teile auf der Platte
        kasten(-1.22, -.30, z + .06, .16, .20, .12, M["gruen"], .02); kasten(-1.22, -.40, z + .15, .20, .05, .08, M["gruen"], .012); kasten(-1.22, -.28, z + .15, .20, .05, .08, M["gruen"], .012); rohr(-1.22, -.50, z + .09, .012, .20, M["blank"], "Y"); rohr(-1.22, -.60, z + .09, .008, .22, M["blank"], "X", ecken=14)
        for x_, m in ((1.22, "gelb"), (1.32, "rot"), (1.13, "gruen"), (1.27, "beige")): y_ = -.05 - .14 * (m in ("rot", "gruen")); rohr(x_, y_, z + .055, .046, .11, M["blank"], ecken=40); rohr(x_, y_, z + .108, .040, .010, M[m], ecken=36, fase=0); rohr(x_, y_, z + .055, .0465, .05, M[m], ecken=40, fase=0)
        for k in range(9): a = random.uniform(-.7, 1.0); y_ = random.uniform(-.46, -.30); (rohr(a, y_, z + .010, .012, .016, M["messing"], ecken=6) if k % 2 else rohr(a, y_, z + .008, .008, .07, M["messing"], "X", ecken=20)).rotation_euler.z += random.uniform(0, 3)
        kasten(-.10, -.38, z + .004, .52, .30, .006, M["tuch"], .001, dreh=(0, 0, .08)); kasten(.05, -.38, z + .02, .20, .035, .03, M["eisen"], .006, dreh=(0, 0, .5)); rohr(-.18, -.42, z + .016, .010, .22, M["eisen"], "X").rotation_euler.z = .3
        kasten(-.62, -.36, z + .07, .30, .20, .14, M["rot"], .012); kasten(-.62, -.36, z + .145, .30, .20, .012, M["rot"], .005); kasten(-.62, -.465, z + .11, .05, .01, .03, M["blank"], .003); rohr(-.62, -.36, z + .185, .007, .20, M["blank"], "X")
        leuchte(-.70, -.32, 2.45, ziel=(-.70, .16, 1.65), kraft=15, r=.10); kabel([(-.70, .30, 2.50), (-.70, .0, 2.70), (-.70, -.32, 2.48)], .012, M["blank"]); leuchte(1.34, -.30, 2.36, ziel=(1.15, -.15, z), kraft=8, r=.085); kabel([(1.50, .30, 2.3), (1.46, .0, 2.5), (1.34, -.30, 2.39)], .012, M["blank"])
        # Ruestung auf einem Staender rechts aussen
        x_ = 1.62; rohr(x_, .0, .8, .025, 1.6, M["blank"]); kasten(x_, .0, 1.32, .44, .24, .50, M["gruen"], .08, seg=5); [kasten(x_ + s * .27, .0, 1.50, .16, .20, .16, M["gruen"], .05, seg=5) for s in (-1, 1)]; [kasten(x_ + q * .13 - .13, -.13, 1.20, .10, .07, .14, M["stoff"], .015) for q in range(3)]; kugel(x_, .0, 1.75, .145, M["gruen"], .92); kasten(x_, -.11, 1.72, .20, .10, .07, M["schwarz"], .025, seg=4)
    else:
        licht("AREA", (0, -.7, 2.3), (0, .2, 1.1), 11, (1.0, .78, .52), .5, .2)
        for s in (-1, 1): gewehr(s * .02, .28, 2.42 + (s + 1) * .08, .9, M["eisen"], M["holz"], s)
    ta = dict(b=tb, h=th, x=tx, y=.188, z=tz); fa = dict(b=vb, h=vh, x=vx, y=.0, z=vz, teller=(vx + (.16 if not hochkant else .14), .40, vz - vh / 2 + .012))
    return ta, fa


# ── Schott zum Mech ────────────────────────────────────────────────────
def schott():
    """Rueckwand: links das Emailleschild mit dem Aufriss, rechts die Tuer nach draussen."""
    kasten(0, .16, 2.95, 9.6, .20, 6.1, M["gruen2"], .01)
    for x in (-2.6, -1.62, 1.62, 2.6): kasten(x, .03, 2.2, .14, .12, 4.5, M["gruen"], .012); nietreihe((x - .045, -.035, .15), (x - .045, -.035, 4.2), 34, .012, M["blank"]); nietreihe((x + .045, -.035, .15), (x + .045, -.035, 4.2), 34, .012, M["blank"])
    for z in (.10, 2.75): kasten(0, .03, z, 8.6, .11, .15, M["gruen"], .012)
    # Tuer
    tx, tz, tb, th = .78, 1.32, 1.02, 2.10
    def rr(b, h, r, n=10, cx=0, cz=0): return [(cx + sx * (b / 2 - r) + r * math.cos(a), cz + sz * (h / 2 - r) + r * math.sin(a)) for sx, sz, a0 in ((1, 1, 0), (-1, 1, PI / 2), (-1, -1, PI), (1, -1, 1.5 * PI)) for a in [a0 + q / n * PI / 2 for q in range(n + 1)]]
    platte2d(rr(tb + .26, th + .26, .34), [rr(tb, th, .24)], .14, M["gelb"], (tx, .02, tz), fase=.02); platte2d(rr(tb - .02, th - .02, .23), [rr(.30, .30, .15, cz=.52)], .09, M["gruen"], (tx, .035, tz), fase=.02)
    ring((tx, -.03, tz + .52), .17, .025, M["messing"]); flaeche(tx, .06, tz + .52, .34, .34, M["himmel_innen"])
    for k in range(12): w = k * PI / 6; schraube((tx + math.cos(w) * .205, -.02, tz + .52 + math.sin(w) * .205), .013, M["blank"], w=k)
    ring((tx, -.13, tz - .05), .19, .017, M["rot"]); rohr(tx, -.09, tz - .05, .035, .14, M["blank"], "Y")
    for k in range(5): w = k * PI * .4 + .3; o = rohr(tx + math.cos(w) * .095, -.13, tz - .05 + math.sin(w) * .095, .011, .19, M["rot"], "X", ecken=16); o.rotation_euler = (0, PI / 2 - w, 0)
    for z in (-.78, 0, .78): kasten(tx + tb / 2 + .02, -.06, tz + z, .16, .07, .13, M["blank"], .015); rohr(tx + tb / 2 + .09, -.08, tz + z, .028, .20, M["blank"])
    for s in (-1, 1):
        for q in range(9): schraube((tx + s * (tb / 2 + .065), -.065, tz - .92 + q * .23), .016, M["blank"], w=q)
    kasten(tx, .01, tz - .72, .62, .02, .26, M["eisen"], .01)
    for k in range(6): kasten(tx - .25 + k * .10, -.004, tz - .72, .035, .006, .30, M["gelb"], 0, dreh=(0, .6, 0))
    ring((tx, -.02, 2.80), .075, .02, M["eisen"]); kugel(tx, -.05, 2.80, .062, M["rotlicht"]); licht("POINT", (tx, -.22, 2.80), None, 5, (1.0, .10, .04), .06)
    # Schild mit dem Aufriss
    sb, sh, sx, sz = 1.06, 1.46, -.70, 1.62
    kasten(sx, -.02, sz, sb + .10, .07, sh + .10, M["messing"], .012); kasten(sx, -.055, sz, sb, .02, sh, M["beige"], .004)
    for a in (-1, 1):
        for b in (-1, 0, 1): schraube((sx + a * (sb / 2 + .025), -.055, sz + b * (sh / 2 + .02)), .014, M["eisen"], w=a + b)
    for x in (-.35, .35): leuchte(sx + x, -.55, 2.62, ziel=(sx + x * .8, -.05, 1.75), kraft=12, r=.085); kabel([(sx + x, .0, 2.72), (sx + x, -.3, 2.84), (sx + x, -.55, 2.65)], .012, M["blank"])
    # Garderobe
    kasten(-1.98, -.02, 1.95, .50, .05, .08, M["holz"], .01)
    for q in range(3): rohr(-2.14 + q * .16, -.08, 1.93, .009, .10, M["messing"], "Y", ecken=14)
    kasten(-2.12, -.10, 1.45, .26, .12, .95, M["stoff"], .05, seg=5); kugel(-1.82, -.10, 1.92, .12, M["gruen"], .8); [kasten(-2.1 + q * .16, -.12, .12, .11, .28, .24, M["leder"], .04, seg=4) for q in range(3)]
    kasten(1.98, -.04, 1.55, .26, .16, .40, M["rot"], .02); rohr(1.98, -.16, .75, .075, .52, M["rot"]); rohr(1.98, -.16, 1.04, .03, .08, M["blank"])
    return dict(b=sb, h=sh, x=sx, y=-.068, z=sz)
