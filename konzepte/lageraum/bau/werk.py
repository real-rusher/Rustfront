"""Werkstatt: Materialien und Bauteile fuer die 3D-Szenen der Menuekonzepte."""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler

FONT = "/home/claude/konzept/fonts/ttf/"


def neu(b=1920, h=1080, proben=96, durchsichtig=False, belichtung=0.0, look="AgX - Medium High Contrast"):
    _vorlagen.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="cycles")
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "CPU"
    c.samples = proben
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 6
    c.diffuse_bounces = 2
    c.glossy_bounces = 4
    c.transmission_bounces = 6
    c.sample_clamp_indirect = 6
    s.render.resolution_x, s.render.resolution_y = b, h
    s.render.film_transparent = durchsichtig
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if durchsichtig else "RGB"
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = look
    except TypeError:
        pass
    s.view_settings.exposure = belichtung
    w = bpy.data.worlds.new("Welt")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.01, 0.012, 1)
    return s


# ── Knoten-Hilfe ─────────────────────────────────────────────────────────
class Netz:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.raus = self.k("ShaderNodeOutputMaterial")

    def k(self, art, **w):
        n = self.t.nodes.new(art)
        for a, b in w.items():
            setattr(n, a, b)
        return n

    def l(self, a, b):
        self.t.links.new(a, b)

    def wert(self, sock, v):
        if hasattr(v, "is_output") or isinstance(v, bpy.types.NodeSocket):
            self.l(v, sock)
        else:
            if isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == "RGBA":
                v = (*v, 1)
            sock.default_value = v

    def ort(self, raum="Object"):
        if not hasattr(self, "_tc"):
            self._tc = self.k("ShaderNodeTexCoord")
        return self._tc.outputs[raum]

    def rausch(self, skala=5, detail=8, rauh=0.6, ort=None, dehnen=None, versatz=(0, 0, 0), verz=0.0):
        o = ort or self.ort()
        if dehnen or any(versatz):
            mp = self.k("ShaderNodeMapping")
            self.l(o, mp.inputs["Vector"])
            mp.inputs["Scale"].default_value = dehnen or (1, 1, 1)
            mp.inputs["Location"].default_value = versatz
            o = mp.outputs[0]
        n = self.k("ShaderNodeTexNoise")
        self.l(o, n.inputs["Vector"])
        n.inputs["Scale"].default_value = skala
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rauh
        n.inputs["Distortion"].default_value = verz
        return n.outputs[0]

    def rampe(self, w, *stufen, art="LINEAR"):
        n = self.k("ShaderNodeValToRGB")
        n.color_ramp.interpolation = art
        e = n.color_ramp.elements
        while len(e) < len(stufen):
            e.new(0.5)
        for x, (p, f) in zip(e, stufen):
            x.position = p
            x.color = (f, f, f, 1) if isinstance(f, (int, float)) else (*f, 1)
        self.wert(n.inputs[0], w)
        return n.outputs[0]

    def rech(self, op, a, b=0.0, c=None, klemm=False):
        n = self.k("ShaderNodeMath", operation=op, use_clamp=klemm)
        self.wert(n.inputs[0], a)
        self.wert(n.inputs[1], b)
        if c is not None:
            self.wert(n.inputs[2], c)
        return n.outputs[0]

    def misch(self, f, a, b, art="MIX"):
        n = self.k("ShaderNodeMix", data_type="RGBA", blend_type=art)
        self.wert(n.inputs[0], f)
        self.wert(n.inputs[6], a)
        self.wert(n.inputs[7], b)
        return n.outputs[2]

    def kante(self, radius=0.02, scharf=(0.006, 0.09)):
        """1 an Kanten, 0 auf Flaechen."""
        bv = self.k("ShaderNodeBevel", samples=4)
        bv.inputs["Radius"].default_value = radius
        g = self.k("ShaderNodeNewGeometry")
        d = self.k("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        self.l(bv.outputs[0], d.inputs[0])
        self.l(g.outputs["Normal"], d.inputs[1])
        e = self.rech("SUBTRACT", 1.0, d.outputs["Value"])
        return self.rampe(e, (scharf[0], 0.0), (scharf[1], 1.0))

    def ecke(self, dist=0.2):
        ao = self.k("ShaderNodeAmbientOcclusion", samples=4)
        ao.inputs["Distance"].default_value = dist
        return ao.outputs["AO"]

    def pbr(self, farbe, metall=0.0, rauh=0.5, hoehe=None, staerke=0.3, abstand=0.01, **mehr):
        p = self.k("ShaderNodeBsdfPrincipled")
        self.wert(p.inputs["Base Color"], farbe)
        self.wert(p.inputs["Metallic"], metall)
        self.wert(p.inputs["Roughness"], rauh)
        for a, b in mehr.items():
            self.wert(p.inputs[a.replace("_", " ")], b)
        if hoehe is not None:
            bu = self.k("ShaderNodeBump")
            bu.inputs["Strength"].default_value = staerke
            bu.inputs["Distance"].default_value = abstand
            self.l(hoehe, bu.inputs["Height"])
            self.l(bu.outputs[0], p.inputs["Normal"])
        self.l(p.outputs[0], self.raus.inputs[0])
        return p


def lack(name, farbe=(0.36, 0.30, 0.20), abrieb=0.5, rost=0.5, skala=1.0, schmutz=0.7, matt=0.55, kante=0.018, versatz=0.0):
    """Lackierter Stahl: Farbe, an Kanten abgeplatzt, darunter Rost und Metall."""
    n = Netz(name)
    v = (versatz, versatz * 1.7, -versatz)
    gr = n.rausch(1.3 * skala, 6, 0.6, versatz=v)
    fe = n.rausch(9 * skala, 10, 0.68, versatz=v)
    ff = n.rausch(38 * skala, 6, 0.7, versatz=v)
    ka = n.kante(kante)
    # Abplatzer: an Kanten viele, auf Flaechen wenige
    roh = n.rech("ADD", n.rech("MULTIPLY", ka, 0.55), n.rech("MULTIPLY", fe, 0.75))
    roh = n.rech("ADD", roh, n.rech("MULTIPLY", n.rech("SUBTRACT", ff, 0.5), 0.35))
    roh = n.rech("ADD", roh, n.rech("MULTIPLY", n.rech("SUBTRACT", gr, 0.5), 0.42))   # manche Stellen heil, manche hin
    s = 0.585 - 0.115 * abrieb
    ab = n.rampe(roh, (s, 0.0), (s + 0.025, 1.0))
    saum = n.rampe(roh, (s - 0.085, 0.0), (s, 1.0))
    # Rostfahnen, die nach unten laufen
    fa = n.rausch(7 * skala, 6, 0.6, dehnen=(1, 1, 0.10), versatz=v)
    fahne = n.rech("MULTIPLY", n.rampe(fa, (0.56, 0.0), (0.74, 1.0)), n.rampe(gr, (0.42, 0.0), (0.62, 1.0)))
    dreck = n.ecke(0.22)
    hell = tuple(min(1, x * 1.28) for x in farbe)
    dunk = tuple(x * 0.55 for x in farbe)
    c = n.misch(gr, dunk, hell)
    c = n.misch(n.rech("MULTIPLY", n.rampe(ff, (0.35, 0.0), (0.75, 1.0)), 0.25), c, tuple(x * 0.35 for x in farbe))
    rf = n.misch(ff, (0.055, 0.018, 0.008), (0.32, 0.095, 0.026))
    c = n.misch(n.rech("MULTIPLY", fahne, 0.75 * rost), c, rf)
    c = n.misch(n.rech("MULTIPLY", saum, min(1, 0.4 + rost)), c, rf)
    st = n.misch(fe, (0.10, 0.095, 0.09), (0.30, 0.285, 0.265))
    # Im Abplatzer: Rost, in der Mitte blankes Metall
    bl = n.rampe(roh, (s + 0.05, 0.0), (s + 0.17, 1.0))
    kern = n.misch(n.rech("MULTIPLY", bl, 1.0 - 0.55 * rost), rf, st)
    c = n.misch(ab, c, kern)
    c = n.misch(n.rampe(dreck, (0.25, schmutz), (0.85, 0.0)), c, (0.012, 0.009, 0.007))
    met = n.rech("MULTIPLY", ab, n.rech("MULTIPLY", bl, 0.95))
    ra = n.rech("ADD", matt - 0.12, n.rech("MULTIPLY", fe, 0.26))
    ra = n.rech("ADD", n.rech("MULTIPLY", ab, 0.12), ra, klemm=True)
    h = n.rech("SUBTRACT", n.rech("MULTIPLY", ff, 0.10), n.rech("MULTIPLY", ab, 0.55))
    h = n.rech("ADD", h, n.rech("MULTIPLY", gr, 0.5))
    n.pbr(c, met, ra, h, 0.55, 0.012)
    return n.m


def stahl(name, rost=0.5, skala=1.0, hell=1.0, rauh=0.36, versatz=0.0):
    """Blanker, alter Stahl mit Rostflecken und Kratzern."""
    n = Netz(name)
    v = (versatz, -versatz, versatz * 0.6)
    gr = n.rausch(1.8 * skala, 8, 0.62, versatz=v)
    fe = n.rausch(14 * skala, 10, 0.7, versatz=v)
    kr = n.rausch(26 * skala, 4, 0.5, dehnen=(1, 0.05, 1), versatz=v)
    ka = n.kante(0.02)
    c = n.misch(fe, tuple(0.16 * hell * x for x in (1, .97, .93)), tuple(0.46 * hell * x for x in (1, .96, .90)))
    c = n.misch(n.rampe(kr, (0.60, 0.0), (0.66, 0.5)), c, (0.55 * hell, 0.53 * hell, 0.50 * hell))
    m = n.rech("ADD", n.rech("MULTIPLY", gr, 0.75), n.rech("MULTIPLY", fe, 0.45))
    m = n.rech("SUBTRACT", m, n.rech("MULTIPLY", ka, 0.10))
    s = 0.74 - 0.20 * rost
    ro = n.rampe(m, (s, 0.0), (s + 0.10, 1.0))
    rf = n.misch(fe, (0.040, 0.014, 0.007), (0.36, 0.110, 0.030))
    c = n.misch(ro, c, rf)
    c = n.misch(n.rampe(n.ecke(0.18), (0.2, 0.75), (0.8, 0.0)), c, (0.01, 0.008, 0.006))
    me = n.rech("SUBTRACT", 1.0, n.rech("MULTIPLY", ro, 0.95))
    ra = n.rech("ADD", rauh - 0.1, n.rech("ADD", n.rech("MULTIPLY", fe, 0.22), n.rech("MULTIPLY", ro, 0.42)), klemm=True)
    h = n.rech("ADD", n.rech("MULTIPLY", ro, 0.35), n.rech("MULTIPLY", fe, 0.35))
    n.pbr(c, me, ra, h, 0.5, 0.010)
    return n.m


def einfach(name, farbe, rauh=0.6, metall=0.0, koern=0.15, skala=30, **mehr):
    n = Netz(name)
    f = n.rausch(skala, 6, 0.6)
    c = n.misch(f, tuple(x * 0.6 for x in farbe), tuple(min(1, x * 1.3) for x in farbe))
    n.pbr(c, metall, rauh, f, koern, 0.01, **mehr)
    return n.m


def leucht(name, farbe, kraft=10.0):
    n = Netz(name)
    e = n.k("ShaderNodeEmission")
    e.inputs[0].default_value = (*farbe, 1)
    e.inputs[1].default_value = kraft
    n.l(e.outputs[0], n.raus.inputs[0])
    return n.m


def glas(name, rauh=0.05, farbe=(0.9, 0.95, 0.95)):
    n = Netz(name)
    kr = n.rausch(5, 8, 0.65, dehnen=(1, 1, 1))
    n.pbr(farbe, 0, n.rech("ADD", rauh, n.rech("MULTIPLY", n.rampe(kr, (0.5, 0.0), (0.8, 1.0)), 0.12)), Transmission_Weight=1.0, IOR=1.45)
    return n.m


def bildmat(name, pfad, rauh=0.6, leuchten=0.0, alpha=False, naechster=False, metall=0.0):
    n = Netz(name)
    t = n.k("ShaderNodeTexImage")
    t.image = bpy.data.images.load(pfad)
    if naechster:
        t.interpolation = "Closest"
    p = n.pbr(t.outputs[0], metall, rauh)
    if leuchten:
        n.l(t.outputs[0], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = leuchten
    if alpha:
        n.l(t.outputs[1], p.inputs["Alpha"])
    return n.m


# ── Bauteile ─────────────────────────────────────────────────────────────
def _ein(o, mat):
    if mat:
        o.data.materials.append(mat)
    return o


def kasten(x, y, z, bx, by, bz, mat=None, fase=0.012, dreh=(0, 0, 0), seg=3, name="Kasten"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z), rotation=dreh)
    o = bpy.context.object
    o.name = name
    o.scale = (bx, by, bz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if fase:
        m = o.modifiers.new("Fase", "BEVEL")
        m.width = fase
        m.segments = seg
        m.limit_method = "ANGLE"
    for p in o.data.polygons:
        p.use_smooth = True
    try:
        m = o.modifiers.new("N", "WEIGHTED_NORMAL")
    except Exception:
        pass
    return _ein(o, mat)


def rohr(x, y, z, r, l, mat=None, achse="Z", ecken=48, fase=0.006, name="Rohr"):
    d = {"Z": (0, 0, 0), "X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0)}[achse]
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=l, location=(x, y, z), rotation=d, vertices=ecken)
    o = bpy.context.object
    o.name = name
    if fase:
        m = o.modifiers.new("Fase", "BEVEL")
        m.width = fase
        m.segments = 3
        m.limit_method = "ANGLE"
    for p in o.data.polygons:
        p.use_smooth = True
    return _ein(o, mat)


_vorlagen = {}


def _kopie(art, bau, ort, dreh, mass):
    """Verknuepfte Kopie: tausend Nieten kosten den Speicher von einer."""
    if art not in _vorlagen or _vorlagen[art].name not in bpy.data.meshes:
        o = bau()
        bpy.ops.object.convert(target="MESH")
        _vorlagen[art] = o.data
        bpy.data.objects.remove(o)
    o = bpy.data.objects.new(art, _vorlagen[art])
    bpy.context.collection.objects.link(o)
    o.location = ort
    o.rotation_euler = dreh
    o.scale = (mass,) * 3
    return o


def niet(ort, r=0.03, mat=None, dreh=(math.pi / 2, 0, 0)):
    """Linsenkopf auf einer Wand (Blick nach -Y)."""
    def bau():
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=20, ring_count=10)
        o = bpy.context.object
        o.scale = (1, 1, 0.55)
        bpy.ops.object.transform_apply(scale=True)
        for p in o.data.polygons:
            p.use_smooth = True
        return _ein(o, mat)
    return _kopie("niet" + (mat.name if mat else ""), bau, ort, dreh, r)


def schraube(ort, r=0.04, mat=None, dreh=(math.pi / 2, 0, 0), w=0.0):
    """Sechskant mit Scheibe."""
    def bau():
        a = rohr(0, 0, 0.12, 1.45, 0.24, mat, ecken=32, fase=0.06)
        b = rohr(0, 0, 0.55, 1.0, 0.7, mat, ecken=6, fase=0.12)
        for p in b.data.polygons:
            p.use_smooth = False
        for o in (a, b):
            bpy.context.view_layer.objects.active = o
            o.select_set(True)
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        return bpy.context.object
    e = Euler(dreh).to_matrix() @ Euler((0, 0, w)).to_matrix()
    return _kopie("schraube" + (mat.name if mat else ""), bau, ort, e.to_euler(), r)


def kabel(punkte, r=0.03, mat=None, name="Kabel"):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = r
    c.bevel_resolution = 5
    c.resolution_u = 16
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(punkte) - 1)
    for p, q in zip(s.bezier_points, punkte):
        p.co = q
        p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    return _ein(o, mat)


def ring(ort, r, dick, mat, dreh=(math.pi / 2, 0, 0), ecken=160, flach=1.0):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=dick, major_segments=ecken, minor_segments=24, location=ort, rotation=dreh)
    o = bpy.context.object
    o.scale = (1, 1, flach)
    for p in o.data.polygons:
        p.use_smooth = True
    return _ein(o, mat)


def rohrring(ort, innen, aussen, tief, mat, dreh=(math.pi / 2, 0, 0), ecken=192, fase=0.02):
    """Flacher Ring mit rechteckigem Querschnitt."""
    vs, fs = [], []
    for i in range(ecken):
        w = i / ecken * 2 * math.pi
        for r, z in ((innen, -tief / 2), (aussen, -tief / 2), (aussen, tief / 2), (innen, tief / 2)):
            vs.append((math.cos(w) * r, math.sin(w) * r, z))
    for i in range(ecken):
        a, b = i * 4, ((i + 1) % ecken) * 4
        for q in range(4):
            fs.append((a + q, b + q, b + (q + 1) % 4, a + (q + 1) % 4))
    me = bpy.data.meshes.new("Ring")
    me.from_pydata(vs, [], fs)
    me.update()
    o = bpy.data.objects.new("Ring", me)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = ort, dreh
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("Fase", "BEVEL")
    m.width = fase
    m.segments = 3
    m.limit_method = "ANGLE"
    for p in me.polygons:
        p.use_smooth = True
    o.modifiers.new("N", "WEIGHTED_NORMAL")
    return _ein(o, mat)


def schrift(text, ort, groesse, tief=0.02, mat=None, font="big-shoulders-display-latin-900-normal.ttf", fase=0.004,
            dreh=(math.pi / 2, 0, 0), aus="LEFT", abstand=1.0, name="Schrift"):
    c = bpy.data.curves.new(name, "FONT")
    c.body = text
    c.font = bpy.data.fonts.load(FONT + font, check_existing=True)
    c.size = groesse
    c.extrude = tief
    c.bevel_depth = fase
    c.bevel_resolution = 3
    c.align_x = aus
    c.space_character = abstand
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = ort, dreh
    return _ein(o, mat)


def flaeche(x, y, z, b, h, mat, dreh=(math.pi / 2, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, z), rotation=dreh)
    o = bpy.context.object
    o.scale = (b, h, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _ein(o, mat)


# ── Licht und Kamera ─────────────────────────────────────────────────────
def licht(art, ort, ziel=None, kraft=100, farbe=(1, 1, 1), groesse=1.0, groesse_y=None, winkel=None):
    d = bpy.data.lights.new("Licht", art)
    d.energy = kraft
    d.color = farbe
    if art == "AREA":
        d.size = groesse
        if groesse_y:
            d.shape = "RECTANGLE"
            d.size_y = groesse_y
    elif art == "SUN":
        d.angle = groesse
    else:
        d.shadow_soft_size = groesse
    if art == "SPOT" and winkel:
        d.spot_size = math.radians(winkel)
        d.spot_blend = 0.6
    o = bpy.data.objects.new("Licht", d)
    bpy.context.collection.objects.link(o)
    o.location = ort
    if ziel is not None:
        o.rotation_euler = (Vector(ziel) - Vector(ort)).to_track_quat("-Z", "Y").to_euler()
    return o


def kamera(ort, ziel, brenn=50, schaerfe=None, blende=2.8, ortho=None, schiebe=(0, 0)):
    c = bpy.data.cameras.new("Kamera")
    c.lens = brenn
    if ortho:
        c.type = "ORTHO"
        c.ortho_scale = ortho
    c.shift_x, c.shift_y = schiebe
    if schaerfe is not None:
        c.dof.use_dof = True
        c.dof.focus_distance = schaerfe
        c.dof.aperture_fstop = blende
    o = bpy.data.objects.new("Kamera", c)
    bpy.context.collection.objects.link(o)
    o.location = ort
    o.rotation_euler = (Vector(ziel) - Vector(ort)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o
    return o


def rendern(pfad):
    s = bpy.context.scene
    s.render.filepath = pfad
    bpy.ops.render.render(write_still=True)
