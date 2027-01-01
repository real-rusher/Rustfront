"""Strahlen auf den Planeten: Boden, Meer, Wolken, Nacht und Atmosphaere."""
import sys
import time
import cv2
import numpy as np
from numba import njit, prange
from welt import AUS

LUT = (np.arange(256) / 255.0) ** 2.2
LUT = LUT.astype(np.float32)


def karten():
    d = np.load(AUS + "karten.npz")
    return dict(rgb=d["rgb"], meer=d["meer"], nm=d["nm"], licht=d["licht"], feuer=d["feuer"],
                sid=d["sid"], rand=d["rand"], wo=np.load(AUS + "wolken.npy"))


@njit(inline="always", fastmath=True)
def bi1(a, u, v, c):
    H, W = a.shape[0], a.shape[1]
    x = u * W - 0.5; y = v * H - 0.5
    y = min(max(y, 0.0), H - 1.001)
    i = int(np.floor(x)); j = int(y)
    fx = x - i; fy = y - j
    i0 = i % W; i1 = (i + 1) % W
    return ((a[j, i0, c] * (1 - fx) + a[j, i1, c] * fx) * (1 - fy)
            + (a[j + 1, i0, c] * (1 - fx) + a[j + 1, i1, c] * fx) * fy) / 255.0


@njit(inline="always", fastmath=True)
def dichte_weg(px, py, pz, dx, dy, dz, RA, HR, HM, n):
    """Optische Tiefe von einem Punkt bis zum Rand der Luft (Richtung Sonne)."""
    b = px * dx + py * dy + pz * dz
    c = px * px + py * py + pz * pz - RA * RA
    q = b * b - c
    if q < 0:
        return 0.0, 0.0, False
    t = -b + np.sqrt(q)
    # Erdschatten
    c2 = px * px + py * py + pz * pz - 1.0
    q2 = b * b - c2
    if q2 > 0 and -b - np.sqrt(q2) > 0:
        return 0.0, 0.0, True
    s = t / n
    r = m = 0.0
    for k in range(n):
        e = (k + 0.5) * s
        x, y, z = px + dx * e, py + dy * e, pz + dz * e
        hh = np.sqrt(x * x + y * y + z * z) - 1.0
        r += np.exp(-hh / HR); m += np.exp(-hh / HM)
    return r * s, m * s, False


@njit(parallel=True, fastmath=True)
def strahlen(B, Hh, mx, my, rad, lon0, lat0, roll, sonne, rgb, meer, nm, licht, feuer, wo, LUT,
             wolken, stadt, brand, wzug):
    """HDR-Bild. mx,my,rad: Mitte und Radius der Kugel in Pixeln."""
    aus = np.zeros((Hh, B, 4), np.float32)
    D = 6.0                                     # Kameraabstand in Radien
    RA = 1.050
    HR, HM = 0.0100, 0.0050
    bR = np.array([5.6, 12.5, 25.0]) * 0.40
    bM = 12.0
    f = rad * np.sqrt(D * D - 1.0)
    c0, s0, cl, sl = np.cos(lat0), np.sin(lat0), np.cos(lon0), np.sin(lon0)
    cr, sr = np.cos(roll), np.sin(roll)
    sx, sy, sz = sonne
    # Sonne in Planetenkoordinaten
    def_ = 0
    for j in prange(Hh):
        for i in range(B):
            u = (i + 0.5 - mx) / f; v = -(j + 0.5 - my) / f
            q = 1.0 / np.sqrt(u * u + v * v + 1)
            dx, dy, dz = u * q, v * q, -q
            b = D * dz
            tb = b * b - (D * D - RA * RA)
            if tb <= 0:
                continue
            t0 = -b - np.sqrt(tb); t1 = -b + np.sqrt(tb)
            th = b * b - (D * D - 1.0)
            treffer = th > 0
            if treffer:
                t1 = -b - np.sqrt(th)
            R = G = Bl = 0.0
            if treffer:
                x, y, z = dx * t1, dy * t1, D + dz * t1
                # Kamera -> Planet: Roll, Breite, Laenge
                x1 = x * cr - y * sr; y1 = x * sr + y * cr
                y2 = y1 * c0 + z * s0; z2 = -y1 * s0 + z * c0
                xp = x1 * cl + z2 * sl; zp = -x1 * sl + z2 * cl
                yp = y2
                lam = np.arctan2(xp, zp); phi = np.arcsin(max(-1.0, min(1.0, yp)))
                U = lam / (2 * np.pi) + 0.5; V = 0.5 - phi / np.pi
                nl = x * sx + y * sy + z * sz
                nv = -(x * dx + y * dy + z * dz)
                # Tangenten Ost und Nord im Planetenraum -> Kameraraum
                cph = max(np.cos(phi), 1e-4)
                ex, ey, ez = np.cos(lam), 0.0, -np.sin(lam)
                nx, ny, nz = -np.sin(phi) * np.sin(lam), cph, -np.sin(phi) * np.cos(lam)
                # Sonne in Tangenten: erst Sonne in den Planetenraum drehen
                a1 = sx * cr - sy * sr; a2 = sx * sr + sy * cr
                p2 = a2 * c0 + sz * s0; p3 = -a2 * s0 + sz * c0
                sxp = a1 * cl + p3 * sl; szp = -a1 * sl + p3 * cl; syp = p2
                so = ex * sxp + ez * szp
                sn = nx * sxp + ny * syp + nz * szp
                n1 = bi1(nm, U, V, 0) * 2 - 1; n2 = bi1(nm, U, V, 1) * 2 - 1
                n3 = np.sqrt(max(0.05, 1 - n1 * n1 - n2 * n2))
                nlb = n1 * so + n2 * sn + n3 * nl
                m = bi1(meer, U, V, 0)
                kr = LUT[int(bi1(rgb, U, V, 0) * 255)]; kg = LUT[int(bi1(rgb, U, V, 1) * 255)]; kb = LUT[int(bi1(rgb, U, V, 2) * 255)]
                # Licht der Sonne nach der Luft
                od, om, sch = dichte_weg(x * 1.0005, y * 1.0005, z * 1.0005, sx, sy, sz, RA, HR, HM, 8)
                tag = max(0.0, nl)
                if sch:
                    od = 0.35; om = 0.2
                TR = np.exp(-(bR[0] * od + bM * om)); TG = np.exp(-(bR[1] * od + bM * om)); TB = np.exp(-(bR[2] * od + bM * om))
                weich = 1.0 / (1.0 + np.exp(-nl * 34))                         # Daemmerung statt harter Kante
                di = max(0.0, nlb) * weich
                # Wolken und ihr Schatten
                Uw = U + wzug
                hoehe = 0.010
                inv = 1.0 / max(0.18, nl)
                us = Uw + so * hoehe * inv / cph / (2 * np.pi); vs = V - sn * hoehe * inv / np.pi
                ws = bi1(wo, us, vs, 0) * wolken
                ss = bi1(wo, us, vs, 1) * wolken
                schat = 1.0 - 0.80 * ws ** 0.8 - 0.25 * ss
                hm_r, hm_g, hm_b = 0.040, 0.055, 0.080
                amb = max(0.0, min(1.0, nl * 3 + 0.35)) * 0.55
                R = kr * (di * schat * TR * 3.4 + hm_r * amb)
                G = kg * (di * schat * TG * 3.4 + hm_g * amb)
                Bl = kb * (di * schat * TB * 3.4 + hm_b * amb)
                # Glanz auf dem Meer
                if m > 0.02 and nl > -0.05:
                    hx, hy, hz = sx - dx, sy - dy, sz - dz
                    hq = 1.0 / np.sqrt(hx * hx + hy * hy + hz * hz)
                    nh = max(0.0, (x * hx + y * hy + z * hz) * hq)
                    al = 0.19
                    d_ = al * al / (np.pi * ((nh * nh) * (al * al - 1) + 1) ** 2)
                    fr = 0.02 + 0.98 * (1 - max(0.0, nv)) ** 5
                    sp = d_ * fr * max(0.0, nl) / max(0.12, 4 * nv * 0.5) * 2.0 * m * schat
                    R += sp * TR; G += sp * TG; Bl += sp * TB
                # Wolken von oben, mit Selbstschatten
                w0 = bi1(wo, Uw, V, 0) * wolken
                if w0 > 0.004:
                    su = 0.0
                    for k in range(1, 6):
                        e = k * 0.0042 * min(4.0, inv)
                        su += bi1(wo, Uw + so * e / cph / (2 * np.pi), V - sn * e / np.pi, 0)
                    su = max(0.0, su / 5 - 0.35 * w0)
                    hell = np.exp(-2.1 * su) * (0.35 + 0.65 * weich)
                    l_ = max(0.0, nl * 0.88 + 0.12) * weich
                    cr_ = 0.86 * (l_ * hell * TR ** 0.8 * 3.4 + hm_r * amb * 1.3)
                    cg_ = 0.86 * (l_ * hell * TG ** 0.8 * 3.4 + hm_g * amb * 1.3)
                    cb_ = 0.87 * (l_ * hell * TB ** 0.8 * 3.4 + hm_b * amb * 1.3)
                    a = min(1.0, w0 * 1.08) ** 0.9 * 0.96
                    R += (cr_ - R) * a; G += (cg_ - G) * a; Bl += (cb_ - Bl) * a
                st = bi1(wo, Uw, V, 1) * wolken
                if st > 0.004:
                    l_ = max(0.0, nl * 0.9 + 0.1) * weich * 3.4 * 0.62
                    a = st * 0.86
                    R += (0.72 * l_ * TR - R) * a; G += (0.40 * l_ * TG - G) * a; Bl += (0.215 * l_ * TB - Bl) * a
                ra = bi1(wo, U, V, 2) * wolken
                if ra > 0.004:
                    l_ = max(0.0, nl * 0.9 + 0.1) * weich * 3.4
                    a = min(0.80, ra * 0.95)
                    R += (0.080 * l_ * TR - R) * a; G += (0.066 * l_ * TG - G) * a; Bl += (0.058 * l_ * TB - Bl) * a
                # Nacht: Staedte und Feuer
                na = 1.0 / (1.0 + np.exp((nl - 0.03) * 26))
                zu = 1.0 - 0.80 * min(1.0, w0 * 1.1)
                k_ = na * stadt * zu
                l0 = bi1(licht, U, V, 0); l1 = bi1(licht, U, V, 1); l2 = bi1(licht, U, V, 2)
                R += (l0 ** 1.35) * 1.7 * k_; G += (l1 ** 1.35) * 1.7 * k_; Bl += (l2 ** 1.35) * 1.7 * k_
                fe = bi1(feuer, U, V, 0) * brand * (0.02 + 0.98 * na) * (1 - 0.4 * min(1.0, w0))
                R += (fe ** 1.10) * 11.0; G += (fe ** 1.35) * 4.6; Bl += (fe ** 2.2) * 1.1
            # ── Luft davor
            n = 14
            ds = (t1 - t0) / n
            o1 = o2 = 0.0
            ar = ag = ab = mr = mg = mb = 0.0
            for k in range(n):
                e = t0 + (k + 0.5) * ds
                x, y, z = dx * e, dy * e, D + dz * e
                hh = np.sqrt(x * x + y * y + z * z) - 1.0
                r_ = np.exp(-hh / HR) * ds; m_ = np.exp(-hh / HM) * ds
                o1 += r_; o2 += m_
                q1, q2, sch = dichte_weg(x, y, z, sx, sy, sz, RA, HR, HM, 6)
                if sch:
                    continue
                e0 = np.exp(-(bR[0] * (o1 + q1) + bM * 1.1 * (o2 + q2)))
                e1 = np.exp(-(bR[1] * (o1 + q1) + bM * 1.1 * (o2 + q2)))
                e2 = np.exp(-(bR[2] * (o1 + q1) + bM * 1.1 * (o2 + q2)))
                ar += r_ * e0; ag += r_ * e1; ab += r_ * e2
                mr += m_ * e0; mg += m_ * e1; mb += m_ * e2
            mu = dx * sx + dy * sy + dz * sz
            # Nachtleuchten: die dunkle Seite behaelt eine hauchduenne Kante
            ng = 0.030 * min(o1, 0.35)
            pr = 3 / (16 * np.pi) * (1 + mu * mu)
            g = 0.72
            pm = 3 / (8 * np.pi) * ((1 - g * g) * (1 + mu * mu)) / ((2 + g * g) * (1 + g * g - 2 * g * mu) ** 1.5)
            I = 13.0
            T0 = np.exp(-(bR[0] * o1 + bM * 1.1 * o2)); T1 = np.exp(-(bR[1] * o1 + bM * 1.1 * o2)); T2 = np.exp(-(bR[2] * o1 + bM * 1.1 * o2))
            # leicht staubige Luft: Mie mit warmem Ton
            aus[j, i, 0] = ng * 0.55 + R * T0 + I * (ar * bR[0] * pr + mr * bM * 1.00 * pm)
            aus[j, i, 1] = ng * 0.80 + G * T1 + I * (ag * bR[1] * pr + mg * bM * 0.84 * pm)
            aus[j, i, 2] = ng * 1.25 + Bl * T2 + I * (ab * bR[2] * pr + mb * bM * 0.66 * pm)
            aus[j, i, 3] = 1.0 if treffer else 1.0 - (T0 + T1 + T2) / 3
    return aus


def filmisch(x, belichtung=1.0):
    """ACES-Naeherung (Narkowicz), dann sRGB."""
    x = np.maximum(x, 0) * belichtung
    def k(v):
        return (v * (2.51 * v + 0.03)) / (v * (2.43 * v + 0.59) + 0.14)
    # halb je Kanal, halb nach Helligkeit: Rostrot bleibt Rostrot statt Rosa
    l = (x @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None] + 1e-6
    y = 0.45 * k(x) + 0.55 * np.minimum(x * (k(l) / l), 1.4)
    return np.clip(y, 0, 1) ** (1 / 2.2)


def nachglanz(x, staerke=0.10, schwelle=0.9):
    """Linsenglanz: helle Stellen bluten weich aus."""
    hell = np.maximum(x - schwelle, 0)
    s = np.zeros_like(x)
    for r, k in ((4, 0.5), (12, 0.3), (36, 0.15), (90, 0.05)):
        q = max(1, r // 6)
        kl = cv2.resize(hell, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA)
        s += k * cv2.resize(cv2.GaussianBlur(kl, (0, 0), r / q), (x.shape[1], x.shape[0]), interpolation=cv2.INTER_LINEAR)
    return x + staerke * 10 * s


def sterne(B, H, seed=5, dichte=1.0):
    r = np.random.default_rng(seed)
    a = np.zeros((H, B, 3), np.float32)
    n = int(B * H / 1500 * dichte)
    x = r.integers(0, B, n); y = r.integers(0, H, n)
    k = np.minimum(r.pareto(1.35, n) * 0.018, 1.4)
    t = r.random(n)
    f = np.stack([0.80 + 0.35 * t, 0.86 + 0.08 * t, 1.12 - 0.42 * t], 1)
    a[y, x] = f * k[:, None]
    a = cv2.GaussianBlur(a, (0, 0), 0.62) * 2.0 + cv2.GaussianBlur(a, (0, 0), 2.4) * 0.5
    return a


def planet(K, B, H, mx, my, rad, lon=5.0, lat=8.0, roll=-12.0, sonne=(0.62, 0.42, 0.40), ssaa=2,
           wolken=1.0, stadt=1.0, brand=1.0, wzug=0.0):
    s = np.array(sonne, float); s /= np.linalg.norm(s)
    a = strahlen(B * ssaa, H * ssaa, mx * ssaa, my * ssaa, rad * ssaa, np.radians(lon), np.radians(lat),
                 np.radians(roll), (s[0], s[1], s[2]), K["rgb"], K["meer"][..., None], K["nm"], K["licht"],
                 K["feuer"][..., None], K["wo"], LUT, wolken, stadt, brand, wzug)
    return cv2.resize(a, (B, H), interpolation=cv2.INTER_AREA) if ssaa > 1 else a


def speichern(pfad, x):
    cv2.imwrite(pfad, (np.clip(x, 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8))


def szene(K, B, H, mx, my, rad, bel=0.95, st=True, **kw):
    a = planet(K, B, H, mx, my, rad, **kw)
    x = a[..., :3]
    if st:
        x = x + sterne(B, H) * (1 - a[..., 3:]) ** 3
    return filmisch(nachglanz(x, 0.05), bel)


if __name__ == "__main__":
    K = karten()
    zeile = []
    for so, lo, la, ro in (((0.86, 0.38, 0.10), 6, 8, -12), ((0.92, 0.30, -0.05), 2, 10, -14), ((0.80, 0.50, 0.22), 10, 12, -16),
                           ((-0.80, 0.42, 0.20), 6, 8, -12), ((0.55, 0.55, 0.45), -18, 14, -14), ((0.70, 0.35, 0.40), 34, -6, -14)):
        zeile.append(szene(K, 640, 600, 320, 300, 255, lon=lo, lat=la, roll=ro, sonne=so))
    speichern("/home/claude/konzept/render/wahl.png", np.vstack([np.hstack(zeile[:3]), np.hstack(zeile[3:])]))
