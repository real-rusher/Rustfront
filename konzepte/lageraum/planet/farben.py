"""Aus dem Relief werden Farbe, Normalen, Rauheit, Lichter, Front und Sektoren."""
import time
import cv2
import numpy as np
from numba import njit, prange
from welt import AUS, KONTINENTE, R_KM, fbm, grat, glatt, rauschen

W, H = 8192, 4096
VELD, FIRN, MARSCH, SINTER, HALDE, FERN1, FERN2, SUED, INSEL = range(9)

# Die Front quer durch VELD (Laenge, Breite), Nord nach Sued
FRONT = np.radians(np.array([
    (13.5, 40), (11, 33), (6.0, 27), (8.0, 21), (15, 16), (17.5, 10), (12.5, 4.0), (5.0, 0.0),
    (3.5, -6), (8.5, -11.5), (10.5, -17), (6.5, -23), (4.0, -30), (5, -38)], float))


def glatte_kurve(p, n=40):
    aus = []
    for i in range(len(p) - 1):
        a, b, c, d = p[max(0, i - 1)], p[i], p[i + 1], p[min(len(p) - 1, i + 2)]
        for t in np.linspace(0, 1, n, endpoint=False):
            aus.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (-a + 3 * b - 3 * c + d) * t ** 3))
    aus.append(p[-1])
    return np.array(aus)


@njit(inline="always")
def misch(a0, a1, a2, b0, b1, b2, t):
    return a0 + (b0 - a0) * t, a1 + (b1 - a1) * t, a2 + (b2 - a2) * t


@njit(parallel=True, fastmath=True)
def malen(W, H, h, land, lA, steil, wer, front):
    """sRGB 0..1 Farbe, Rauheit/Meer-Maske, Feuer der Front, Detailhoehe."""
    rgb = np.empty((H, W, 3), np.float32)
    meer = np.empty((H, W), np.float32)
    feuer = np.zeros((H, W), np.float32)
    det = np.empty((H, W), np.float32)
    for j in prange(H):
        phi = (0.5 - (j + 0.5) / H) * np.pi
        cp, sp = np.cos(phi), np.sin(phi)
        br = abs(np.degrees(phi))
        for i in range(W):
            lam = ((i + 0.5) / W - 0.5) * 2 * np.pi
            x, y, z = cp * np.sin(lam), sp, cp * np.cos(lam)
            f = land[j, i]
            hh = h[j, i]
            k = wer[j, i]
            n1 = fbm(x * 3.0, y * 3.0, z * 3.0, 6, 601, 0.55)
            n2 = fbm(x * 17, y * 17, z * 17, 6, 641, 0.60)
            n3 = fbm(x * 95, y * 95, z * 95, 5, 681, 0.62)
            T = 1.06 - br / 90 * 1.42 - hh * 0.085 + 0.16 * n1 + 0.05 * n2
            if f <= 0:
                # ── Meer: Tiefe aus dem Abstand zur Kueste
                t = glatt(-0.30, 0.0, f + 0.05 * n2 + 0.02 * n3)
                ti = 0.5 + 0.8 * n1
                r, g, b = misch(0.022 + 0.012 * ti, 0.066 + 0.026 * ti, 0.098 + 0.040 * ti, 0.050, 0.175, 0.195, t ** 1.8)
                t2 = glatt(-0.055, 0.0, f + 0.02 * n2 + 0.012 * n3)
                r, g, b = misch(r, g, b, 0.20, 0.36, 0.33, t2 * t2 * (0.55 + 0.45 * glatt(-0.2, 0.3, n2)))
                # Schwebstoff: rostiges Wasser vor VELD und HALDE, trueb vor SINTER
                tr = glatt(-0.16, 0.0, f) * glatt(0.02, 0.35, n1 + 0.5 * n2)
                if k == VELD or k == HALDE:
                    r, g, b = misch(r, g, b, 0.33, 0.20, 0.12, tr * 0.60)
                elif k == SINTER:
                    r, g, b = misch(r, g, b, 0.22, 0.24, 0.13, tr * 0.65)
                m = 1.0
                eis = glatt(0.02, -0.10, T + 0.10 * n2)
                if eis > 0:
                    # Schollen: Zellen mit Rissen
                    ri = abs(fbm(x * 46, y * 46, z * 46, 4, 711, 0.6))
                    sch = eis * glatt(0.012, 0.05, ri + 0.22 * (eis - 0.55))
                    r, g, b = misch(r, g, b, 0.80, 0.85, 0.88, sch * 0.94)
                    m = 1.0 - sch
                rgb[j, i, 0] = r; rgb[j, i, 1] = g; rgb[j, i, 2] = b
                meer[j, i] = m
                det[j, i] = 0.0
                continue
            s = steil[j, i]
            A = lA[j, i]
            # ── Feuchte je Kontinent
            if k == VELD:
                M = 0.13 + 0.10 * glatt(0.25, 0.0, f) + 0.22 * glatt(26, 40, br)
            elif k == MARSCH:
                M = 0.78
            elif k == SINTER:
                M = 0.40
            elif k == HALDE:
                M = 0.16
            elif k == FIRN or k == SUED:
                M = 0.45
            elif k == FERN1:
                M = 0.55
            elif k == FERN2:
                M = 0.30
            else:
                M = 0.60
            M += 0.42 * n1 + 0.12 * n2 - 0.035 * hh
            M += 0.42 * glatt(3.55, 5.2, A) * glatt(0.55, 0.05, s)      # Flussauen
            # ── Grundfarben (sRGB), an Satellitenbildern orientiert
            u = 0.5 + 0.9 * n2 + 0.5 * n3
            u = min(1.0, max(0.0, u))
            r, g, b = misch(0.690, 0.505, 0.330, 0.560, 0.330, 0.200, u)          # Sand zu Rostboden
            rot = glatt(-0.05, 0.42, n1 + 0.35 * n2 + (0.20 if k == VELD else 0.0))
            r, g, b = misch(r, g, b, 0.455, 0.225, 0.135, rot * 0.70)             # Eisenrot
            # Duenenmeere: helle Streifen quer zum Wind
            wi = np.sin((x * 0.8 + y * 0.55 + 0.35 * n1) * 210 + 9 * n2)
            dm = glatt(0.50, 0.14, s) * glatt(0.22, -0.05, M) * glatt(-0.06, 0.16, -n1 + 0.25 * n2)
            r, g, b = misch(r, g, b, 0.830, 0.640, 0.410, dm * (0.62 + 0.16 * wi))
            # dunkles Ergussgestein
            la = glatt(0.11, 0.30, fbm(x * 6 + 9, y * 6, z * 6, 6, 741, 0.58)) * (1.0 if k != MARSCH else 0.3)
            r, g, b = misch(r, g, b, 0.175, 0.130, 0.110, la * 0.82)
            if k == HALDE:
                # Schlacke: schwarz, grau, rostige Adern
                v = glatt(-0.30, 0.30, n2 + 0.6 * n1)
                r, g, b = misch(r, g, b, 0.205 + 0.09 * v, 0.180 + 0.075 * v, 0.170 + 0.07 * v, 0.80)
                ad = glatt(0.55, 0.88, grat(x * 14, y * 14, z * 14, 5, 761))
                r, g, b = misch(r, g, b, 0.52, 0.235, 0.105, ad * 0.75)
            if k == SINTER:
                r, g, b = misch(r, g, b, 0.375, 0.340, 0.300, 0.62)
            # Bewuchs: Steppe, Busch, Wald - staubig, nie leuchtend
            st = glatt(0.24, 0.46, M) * glatt(0.02, 0.16, T)
            r, g, b = misch(r, g, b, 0.420 + 0.06 * n3, 0.385 + 0.05 * n3, 0.215, st * 0.88)
            bu = glatt(0.44, 0.66, M + 0.18 * n3) * glatt(0.05, 0.22, T)
            r, g, b = misch(r, g, b, 0.245, 0.290, 0.145, bu * 0.92)
            wa = glatt(0.62, 0.88, M + 0.22 * n2) * glatt(0.08, 0.25, T)
            r, g, b = misch(r, g, b, 0.125, 0.170, 0.095, wa * 0.92)
            # Fels an steilen Haengen, mit Schichten
            sc = 0.5 + 0.5 * np.sin(hh * 26 + 3.0 * n2)
            fe = glatt(0.42, 1.25, s + 0.16 * n3 + 0.10 * n2)
            fr, fg, fb = 0.330 + 0.12 * sc, 0.235 + 0.085 * sc, 0.170 + 0.065 * sc
            if k == MARSCH or k == FERN1:
                fr, fg, fb = 0.330 + 0.08 * sc, 0.300 + 0.07 * sc, 0.245 + 0.06 * sc
            r, g, b = misch(r, g, b, fr, fg, fb, fe * 0.78)
            # Salzpfannen in den Senken von VELD
            if k == VELD:
                sa = glatt(0.24, 0.07, s) * glatt(0.20, 0.36, fbm(x * 11, y * 11, z * 11, 5, 781)) * glatt(0.28, 0.12, M)
                r, g, b = misch(r, g, b, 0.835, 0.780, 0.690, sa * 0.85)
            # Fluesse
            fl = glatt(4.6, 5.3, A)
            r, g, b = misch(r, g, b, 0.085, 0.135, 0.130, fl * 0.85)
            # Strand
            r, g, b = misch(r, g, b, 0.700, 0.590, 0.430, glatt(0.012, 0.0, f) * 0.5 * glatt(0.1, 0.3, T))
            # Tundra und Eis
            tu = glatt(0.26, 0.10, T)
            r, g, b = misch(r, g, b, 0.350, 0.300, 0.245, tu * 0.75)
            ei = glatt(0.135, 0.015, T + 0.09 * n2 + 0.05 * n3 + 0.22 * s)
            ei = max(ei, glatt(83.5, 86.5, br))
            gl = 0.90 + 0.06 * n2 * glatt(88, 84, br)
            r, g, b = misch(r, g, b, gl, gl * 1.012, gl * 1.028, ei * 0.96)
            # ── Kriegsspuren: verbrannter Streifen an der Front
            d = 9.0
            for q in range(front.shape[0]):
                dx = (lam - front[q, 0]) * cp
                dy = phi - front[q, 1]
                e = dx * dx + dy * dy
                if e < d:
                    d = e
            d = np.degrees(np.sqrt(d))
            bu2 = fbm(x * 9, y * 9, z * 9, 4, 871, 0.6)
            d = abs(d + 3.4 * bu2) + 1.3 * n2 + 0.8 * n3
            if k == VELD or k == INSEL:
                br1 = glatt(2.5, 0.2, d + 2.4 * fbm(x * 24, y * 24, z * 24, 5, 801, 0.6)) * (0.55 + 0.9 * glatt(-0.25, 0.25, fbm(x * 13, y * 13, z * 13, 4, 861)))
                br1 = min(1.0, br1)
                r, g, b = misch(r, g, b, 0.105, 0.080, 0.070, br1 * 0.66)
                gr = glatt(0.26, 0.05, abs(d - 0.45)) + 0.6 * glatt(0.20, 0.04, abs(d - 1.25))
                r, g, b = misch(r, g, b, 0.055, 0.042, 0.038, min(1.0, gr) * 0.55)
                hot = glatt(-0.16, 0.30, fbm(x * 15 + 3, y * 15, z * 15, 4, 881, 0.6))
                fk = (0.10 + 0.90 * hot * hot) * glatt(1.9, 0.0, d) * glatt(0.13, 0.36, fbm(x * 170, y * 170, z * 170, 4, 821, 0.65) + 0.16 * bu2 + 0.10 * n2)
                feuer[j, i] = fk
            rgb[j, i, 0] = r; rgb[j, i, 1] = g; rgb[j, i, 2] = b
            meer[j, i] = fl * 0.8 * (1 - ei)
            det[j, i] = (0.16 * n2 + 0.10 * n3) * (0.30 + 2.6 * s) * (1 - 0.7 * dm) + dm * 0.018 * wi - 0.05 * fl
    return rgb, meer, feuer, det


@njit
def krater(h, rgb, lon, lat, rad, tief, russ, dunkel):
    """Einschlaege in Hoehe und Farbe stempeln (Radius in km)."""
    H, W = h.shape
    for c in range(lon.size):
        cp = np.cos(lat[c])
        rj = int(rad[c] * 2.3 / (np.pi * R_KM / H)) + 2
        ri = int(rad[c] * 2.3 / (2 * np.pi * R_KM / W * max(cp, 0.15))) + 2
        j0 = int((0.5 - lat[c] / np.pi) * H)
        i0 = int((lon[c] / (2 * np.pi) + 0.5) * W)
        for dj in range(-rj, rj + 1):
            j = j0 + dj
            if j < 0 or j >= H:
                continue
            for di in range(-ri, ri + 1):
                i = (i0 + di) % W
                dx = di * 2 * np.pi * R_KM / W * cp
                dy = dj * np.pi * R_KM / H
                e = np.sqrt(dx * dx + dy * dy) / rad[c]
                w = np.arctan2(dy, dx)
                e *= 1.0 + 0.06 * np.sin(w * 3 + c) + 0.04 * np.sin(w * 7 + 2 * c)
                if e > 2.3 or h[j, i] <= 0:
                    continue
                if e < 1.0:
                    p = tief[c] * (e * e * 1.25 - 1.0)
                else:
                    p = tief[c] * 0.25 * np.exp(-(e - 1.0) * 4.2)
                h[j, i] = max(0.004, h[j, i] + p)
                st = 0.5 + 0.5 * np.sin(w * 13 + c * 1.7) * np.sin(w * 5 + c)
                t = russ[c] * (1.0 if e < 0.85 else np.exp(-(e - 0.85) * 2.6) * (0.35 + 0.65 * st))
                for q in range(3):
                    rgb[j, i, q] *= 1.0 - t * dunkel[q]


@njit(parallel=True, fastmath=True)
def neigung(h, W, H):
    s = np.empty((H, W), np.float32)
    dy = np.pi * R_KM / H
    for j in prange(H):
        dx = 2 * np.pi * R_KM / W * max(np.cos((0.5 - (j + 0.5) / H) * np.pi), 0.05)
        for i in range(W):
            a = (h[j, (i + 1) % W] - h[j, (i - 1) % W]) / (2 * dx)
            b = (h[min(H - 1, j + 1), i] - h[max(0, j - 1), i]) / (2 * dy)
            s[j, i] = np.sqrt(a * a + b * b)
    return s


@njit(parallel=True, fastmath=True)
def normalen(h, W, H, staerke):
    n = np.empty((H, W, 2), np.float32)
    dy = np.pi * R_KM / H
    for j in prange(H):
        dx = 2 * np.pi * R_KM / W * max(np.cos((0.5 - (j + 0.5) / H) * np.pi), 0.08)
        for i in range(W):
            a = (h[j, (i + 1) % W] - h[j, (i - 1) % W]) / (2 * dx) * staerke
            b = (h[max(0, j - 1), i] - h[min(H - 1, j + 1), i]) / (2 * dy) * staerke
            q = 1.0 / np.sqrt(1 + a * a + b * b)
            n[j, i, 0] = -a * q
            n[j, i, 1] = -b * q
    return n


@njit(parallel=True, fastmath=True)
def verdeckung(h, W, H):
    """Weiche Talschatten: wie viel tiefer liegt ein Punkt als sein Umfeld."""
    a = np.empty((H, W), np.float32)
    dy = np.pi * R_KM / H
    for j in prange(H):
        cp = max(np.cos((0.5 - (j + 0.5) / H) * np.pi), 0.08)
        for i in range(W):
            su = 0.0
            for r in range(12):
                w = r * 0.5235987
                hoechst = 0.0
                for e in (2, 5, 10):
                    ii = int(i + np.cos(w) * e / cp) % W
                    jj = min(H - 1, max(0, int(j + np.sin(w) * e)))
                    t = (h[jj, ii] - h[j, i]) / (e * dy) * 9.0
                    if t > hoechst:
                        hoechst = t
                su += hoechst / np.sqrt(1 + hoechst * hoechst)
            a[j, i] = 1.0 - 0.72 * su / 12
    return a


def auf(a, inter=cv2.INTER_CUBIC):
    return cv2.resize(a, (W, H), interpolation=inter)


if __name__ == "__main__":
    t0 = time.time()
    d = np.load(AUS + "relief.npz")
    skala = 5.2 / np.percentile(d["h"][d["land"] > 0], 99.5)
    h = auf(d["h"] * skala)
    land = auf(d["land"])
    lA = auf(np.log10(np.maximum(d["A"], 1.0)).astype(np.float32), cv2.INTER_LINEAR)
    zi = np.random.default_rng(3)
    def weich(f): return cv2.resize(zi.normal(0, 1, (H // f, W // f)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    mx, my = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    lA = cv2.remap(lA, mx + 3.2 * weich(16) + 1.6 * weich(6), my + 3.2 * weich(16) + 1.6 * weich(6), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    del mx, my
    wer = auf(d["wer"].astype(np.uint8), cv2.INTER_NEAREST).astype(np.int8)
    # feine Kueste: Rauschen auf der Hoehe des Strands
    h = np.where(land > 0, np.maximum(h, 0.004), 0).astype(np.float32)
    steil = cv2.GaussianBlur(neigung(h, W, H), (0, 0), 1.2) * 9.0
    print("bereit", round(time.time() - t0, 1), "steil", np.percentile(steil[land > 0], [50, 90, 99]), flush=True)
    front = glatte_kurve(FRONT, 14)
    rgb, meer, feuer, det = malen(W, H, h, land, lA, steil, wer, front)
    h = np.where(land > 0, np.maximum(h + det, 0.004), 0).astype(np.float32)
    print("gemalt", round(time.time() - t0, 1), flush=True)

    rnd = np.random.default_rng(12)
    def auf_land(n, l0, l1, b0, b1, wo=None):
        lo, la = [], []
        while len(lo) < n:
            l = np.radians(rnd.uniform(l0, l1, 4000)); b = np.arcsin(rnd.uniform(np.sin(np.radians(b0)), np.sin(np.radians(b1)), 4000))
            jj = ((0.5 - b / np.pi) * H).astype(int).clip(0, H - 1); ii = ((l / (2 * np.pi) + 0.5) * W).astype(int) % W
            ok = land[jj, ii] > 0
            if wo is not None:
                ok &= wer[jj, ii] == wo
            lo += list(l[ok]); la += list(b[ok])
        return np.array(lo[:n]), np.array(la[:n])
    # alte grosse Krater
    lo, la = auf_land(26, -180, 180, -65, 60)
    r = rnd.pareto(2.2, 26) * 26 + 24
    krater(h, rgb, lo, la, np.minimum(r, 120), np.minimum(r, 120) * 0.012, np.full(26, 0.18), np.array([1.0, 1.0, 1.0]))
    # HALDE: das Trichterland
    lo, la = auf_land(1500, 5, 90, -75, -20, HALDE)
    r = np.minimum(rnd.pareto(1.9, 1500) * 6 + 5, 62)
    krater(h, rgb, lo, la, r, r * 0.020, np.clip(rnd.uniform(0.2, 0.75, 1500), 0, 1), np.array([0.80, 0.86, 0.90]))
    # entlang der Front, dicht und schwarz
    n = 2100
    q = rnd.integers(0, len(front), n)
    st = rnd.normal(0, 1, (n, 2)) * np.radians(np.array([3.4, 1.8]))
    lo, la = front[q, 0] + st[:, 0], front[q, 1] + st[:, 1]
    r = np.minimum(rnd.pareto(2.6, n) * 2.4 + 2.2, 17)
    krater(h, rgb, lo, la, r, r * 0.016, rnd.uniform(0.15, 0.62, n), np.array([0.86, 0.90, 0.92]))
    print("Krater", round(time.time() - t0, 1), flush=True)

    nm = normalen(h, W, H, 7.5)
    ao = cv2.GaussianBlur(verdeckung(h, W, H), (0, 0), 0.8)
    ao = np.where(land > 0, ao, 1.0)
    rgb *= (0.45 + 0.55 * ao)[..., None]
    rgb = np.clip(rgb, 0, 1)

    # ── Lichter: Staedte an Kuesten und Fluessen, verbunden durch Trassen
    L = np.zeros((H, W, 3), np.float32)
    amber, orange, tuerkis, weiss = (1.0, .66, .27), (1.0, .42, .15), (.16, .80, .95), (1.0, .82, .58)
    staedte = []
    def stadt(lon, lat, gross, farbe):
        staedte.append((lon, lat, gross, farbe))
    plan = [(VELD, 1150, None), (MARSCH, 420, amber), (SINTER, 760, tuerkis), (HALDE, 210, orange),
            (FIRN, 120, weiss), (FERN1, 260, amber), (FERN2, 120, orange), (INSEL, 40, weiss)]
    gew = 0.75 * np.exp(-((land - 0.05) / 0.07) ** 2) + 0.10 + 1.8 * np.clip((lA - 3.9) / 1.2, 0, 1)
    gew *= np.exp(-steil * 2.2) * (land > 0.004) * np.cos((0.5 - (np.arange(H) + 0.5) / H) * np.pi)[:, None]
    for k, n, farbe in plan:
        g = np.where(wer == k, gew, 0)[::4, ::4].astype(np.float64).ravel()
        g /= g.sum()
        for q in rnd.choice(g.size, n, replace=False, p=g):
            j, i = divmod(int(q), W // 4)
            lo, la = ((i * 4 + 2) / W - 0.5) * 2 * np.pi, (0.5 - (j * 4 + 2) / H) * np.pi
            f = farbe
            if f is None:
                e = np.argmin((front[:, 1] - la) ** 2)
                f = amber if lo < front[e, 0] else orange
            stadt(lo, la, min(1.0, 0.03 + rnd.pareto(1.25) * 0.022), f)
    def punkt(lon, lat, farbe, kraft, gr=1):
        j = int((0.5 - lat / np.pi) * H); i = int((lon / (2 * np.pi) + 0.5) * W)
        if 0 <= j < H and land[j, i % W] > 0:
            L[j, i % W] += np.array(farbe, np.float32) * kraft
    for lo, la, g, f in staedte:
        s = np.radians(0.07 + 0.95 * g)
        laeufer = [(0.0, 0.0, rnd.uniform(0, 2 * np.pi), 1.0) for _ in range(int(3 + 16 * g))]
        budget = int(26 + 6500 * g ** 1.5)
        schritt = s * 0.028
        while laeufer and budget > 0:
            neu = []
            for (u, v, w, k_) in laeufer:
                for _ in range(rnd.integers(6, 16)):
                    w += rnd.normal(0, 0.17)
                    u += np.cos(w) * schritt; v += np.sin(w) * schritt
                    e = np.hypot(u, v) / s
                    if rnd.random() < 0.80:
                        punkt(lo + u / np.cos(la), la + v, f, k_ * np.exp(-1.1 * e) * rnd.uniform(0.15, 1.0))
                    budget -= 1
                if budget > 0 and np.hypot(u, v) < s * rnd.uniform(0.4, 1.6):
                    neu.append((u, v, w + rnd.normal(0, 0.3), k_ * 0.93))
                    if rnd.random() < 0.55:
                        neu.append((u, v, w + rnd.choice([-1.45, 1.45]) + rnd.normal(0, 0.2), k_ * 0.75))
            rnd.shuffle(neu)
            laeufer = neu[:int(10 + 60 * g)]
    # Trassen zu den naechsten zwei Nachbarn desselben Kontinents
    P = np.array([(s[0], s[1]) for s in staedte])
    for a, (lo, la, g, f) in enumerate(staedte):
        dd = np.hypot((P[:, 0] - lo) * np.cos(la), P[:, 1] - la)
        for b in np.argsort(dd)[1:3]:
            if dd[b] > np.radians(5):
                continue
            m = int(dd[b] / np.radians(0.05))
            off = rnd.normal(0, 1, 5) * dd[b] * 0.06
            for t in np.linspace(0, 1, m):
                bi = np.interp(t, [0, .2, .4, .6, .8, 1], [0, *off[:4], 0])
                if rnd.random() < 0.30:
                    punkt(lo + (P[b, 0] - lo) * t + bi, la + (P[b, 1] - la) * t - bi * 0.6, f, rnd.uniform(0.02, 0.10))
    glanz = cv2.GaussianBlur(L, (0, 0), 0.62) * 2.0 + cv2.GaussianBlur(L, (0, 0), 2.0) * 0.8 + cv2.GaussianBlur(L, (0, 0), 7) * 0.5
    licht = 1 - np.exp(-glanz * 0.80)
    fe = cv2.GaussianBlur(feuer, (0, 0), 1.0) * 0.9 + cv2.GaussianBlur(feuer, (0, 0), 6) * 0.55 + cv2.GaussianBlur(feuer, (0, 0), 24) * 0.45
    fe = np.clip(fe, 0, 1)
    print("Lichter", round(time.time() - t0, 1), "Staedte", len(staedte), flush=True)

    # ── Sektoren: verbogene Zellen je Kontinent
    WS, HS = 4096, 2048
    wer4 = cv2.resize(wer.astype(np.uint8), (WS, HS), interpolation=cv2.INTER_NEAREST)
    land4 = cv2.resize(land, (WS, HS), interpolation=cv2.INTER_AREA)
    anzahl = {VELD: 15, FIRN: 8, MARSCH: 7, SINTER: 8, HALDE: 7, FERN1: 7, FERN2: 6, SUED: 4, INSEL: 1}
    import sektoren
    sid, rand, mitten = sektoren.teilen(wer4, land4, anzahl)
    np.savez(AUS + "karten.npz", rgb=(rgb * 255 + 0.5).astype(np.uint8), meer=(np.clip(meer, 0, 1) * 255).astype(np.uint8),
             nm=((nm * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8), licht=(licht * 255).astype(np.uint8),
             feuer=(fe * 255).astype(np.uint8), sid=sid, rand=rand, mitten=mitten,
             staedte=np.array([(a, b, g) for a, b, g, _ in staedte]), front=front)
    cv2.imwrite(AUS + "probe_rgb.jpg", cv2.resize((rgb[..., ::-1] * 255).astype(np.uint8), (2048, 1024), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(AUS + "probe_licht.jpg", cv2.resize((np.clip(licht + fe[..., None] * np.array([1, .35, .08]), 0, 1)[..., ::-1] * 255).astype(np.uint8), (2048, 1024), interpolation=cv2.INTER_AREA))
    print("fertig", round(time.time() - t0, 1), flush=True)
