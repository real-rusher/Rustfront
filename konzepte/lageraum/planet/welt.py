"""Der Planet des neuen Menues: Kontinente, Gebirge, Fluesse, Farben, Lichter.

Alles gerechnet, nichts geladen. Die Hoehen entstehen wie in der Geologie:
Land hebt sich, Fluesse schneiden sich ein (Stream-Power-Gesetz, implizit
geloest). Daraus kommen Talnetze, wie man sie aus dem Orbit kennt.
"""
import sys
import time
import numpy as np
from numba import njit, prange

AUS = "/home/claude/konzept/planet/"
R_KM = 3000.0

# Name, Laenge, Breite, Halbachsen (Grad), Drehung, Staerke
KONTINENTE = [
    ("VELD",    1.0,   4.0, 47.0, 29.0,  14.0, 1.00),
    ("FIRN",  -14.0,  66.0, 40.0, 15.0,   4.0, 0.90),
    ("MARSCH", 74.0,  27.0, 22.0, 27.0, -20.0, 0.95),
    ("SINTER",-72.0,  12.0, 19.0, 28.0,  18.0, 0.92),
    ("HALDE",  44.0, -47.0, 27.0, 16.0, -14.0, 0.92),
    ("FERN1", 158.0,   8.0, 33.0, 25.0,  30.0, 0.95),
    ("FERN2",-140.0, -38.0, 30.0, 18.0,  -8.0, 0.92),
    ("SUED",  -30.0, -88.0, 24.0, 17.0,   0.0, 0.80),
    ("INSEL", -32.0, -36.0, 13.0,  7.0,  35.0, 0.66),
]


@njit(inline="always")
def _h(x, y, z, s):
    n = (x * 374761393 + y * 668265263 + z * 2147483647 + s * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 2246822519) & 0xFFFFFFFF
    return (n ^ (n >> 13)) & 0xFFFFFFFF


@njit(inline="always")
def _g(h, x, y, z):
    h = h & 15
    u = x if h < 8 else y
    v = y if h < 4 else (x if (h == 12 or h == 14) else z)
    return (u if (h & 1) == 0 else -u) + (v if (h & 2) == 0 else -v)


@njit(fastmath=True)
def rauschen(x, y, z, s):
    fx, fy, fz = np.floor(x), np.floor(y), np.floor(z)
    ix, iy, iz = int(fx), int(fy), int(fz)
    x -= fx; y -= fy; z -= fz
    u = x * x * x * (x * (x * 6 - 15) + 10)
    v = y * y * y * (y * (y * 6 - 15) + 10)
    w = z * z * z * (z * (z * 6 - 15) + 10)
    a = _g(_h(ix, iy, iz, s), x, y, z)
    b = _g(_h(ix + 1, iy, iz, s), x - 1, y, z)
    c = _g(_h(ix, iy + 1, iz, s), x, y - 1, z)
    d = _g(_h(ix + 1, iy + 1, iz, s), x - 1, y - 1, z)
    e = _g(_h(ix, iy, iz + 1, s), x, y, z - 1)
    f = _g(_h(ix + 1, iy, iz + 1, s), x - 1, y, z - 1)
    g = _g(_h(ix, iy + 1, iz + 1, s), x, y - 1, z - 1)
    h = _g(_h(ix + 1, iy + 1, iz + 1, s), x - 1, y - 1, z - 1)
    p = a + u * (b - a); q = c + u * (d - c)
    r = e + u * (f - e); t = g + u * (h - g)
    p = p + v * (q - p); r = r + v * (t - r)
    return p + w * (r - p)


@njit(fastmath=True)
def fbm(x, y, z, okt, s, gain=0.5, lac=2.03):
    a, su, n = 1.0, 0.0, 0.0
    for i in range(okt):
        su += a * rauschen(x, y, z, s + i * 17)
        n += a
        a *= gain
        x = x * lac + 11.3; y = y * lac - 7.1; z = z * lac + 3.7
    return su / n


@njit(fastmath=True)
def grat(x, y, z, okt, s, gain=0.55, lac=2.07):
    a, su, n, vor = 1.0, 0.0, 0.0, 1.0
    for i in range(okt):
        r = 1.0 - abs(rauschen(x, y, z, s + i * 23)) * 1.7
        r = r * r if r > 0 else 0.0
        su += a * r * vor
        n += a
        vor = min(1.0, r * 1.6)
        a *= gain
        x = x * lac + 5.1; y = y * lac + 9.7; z = z * lac - 4.3
    return su / n


@njit(inline="always")
def glatt(a, b, x):
    t = (x - a) / (b - a)
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return t * t * (3 - 2 * t)


@njit(parallel=True, fastmath=True)
def grundform(W, H, K):
    """Land-Maske (positiv = Land) und Hebung."""
    land = np.empty((H, W), np.float32)
    heb = np.empty((H, W), np.float32)
    welcher = np.empty((H, W), np.int8)
    for j in prange(H):
        phi = (0.5 - (j + 0.5) / H) * np.pi
        cp, sp = np.cos(phi), np.sin(phi)
        for i in range(W):
            lam = ((i + 0.5) / W - 0.5) * 2 * np.pi
            x, y, z = cp * np.sin(lam), sp, cp * np.cos(lam)
            # verbogene Koordinaten: keine Ellipsen, sondern Kuesten
            wx = x + 0.30 * fbm(x * 1.7, y * 1.7, z * 1.7, 5, 11) + 0.10 * fbm(x * 5, y * 5, z * 5, 4, 71)
            wy = y + 0.30 * fbm(x * 1.7, y * 1.7, z * 1.7, 5, 31) + 0.10 * fbm(x * 5, y * 5, z * 5, 4, 81)
            wz = z + 0.30 * fbm(x * 1.7, y * 1.7, z * 1.7, 5, 51) + 0.10 * fbm(x * 5, y * 5, z * 5, 4, 91)
            q = np.sqrt(wx * wx + wy * wy + wz * wz)
            wx /= q; wy /= q; wz /= q
            best, wer = -9.0, 0
            for k in range(K.shape[0]):
                l0, p0, a, b, d, st = K[k]
                # Tangentialebene um die Mitte
                cl, sl, c0, s0 = np.cos(l0), np.sin(l0), np.cos(p0), np.sin(p0)
                ox = wx * cl - wz * sl
                oz = wx * sl + wz * cl
                oy = wy * c0 - oz * s0
                tz = wy * s0 + oz * c0
                w = np.arccos(max(-1.0, min(1.0, tz)))
                n = np.sqrt(ox * ox + oy * oy) + 1e-9
                ex, ey = ox / n * w, oy / n * w
                rx = ex * np.cos(d) + ey * np.sin(d)
                ry = -ex * np.sin(d) + ey * np.cos(d)
                e = st - np.sqrt((rx / a) ** 2 + (ry / b) ** 2)
                if e > best:
                    best, wer = e, k
            f = best + 0.62 * fbm(x * 2.7, y * 2.7, z * 2.7, 10, 101, 0.56)
            # Inselketten vor den Kuesten: nur im flachen Wasser
            if f < 0.05 and f > -0.42:
                f += 0.34 * glatt(0.42, 0.80, grat(x * 5.2, y * 5.2, z * 5.2, 5, 151)) * glatt(-0.42, -0.10, f)
            # ein Binnenmeer und eine Meerenge in VELD
            land[j, i] = f
            welcher[j, i] = wer
            # Gebirgsguertel: Grate, verbogen, nur im Land
            g = grat(wx * 2.3 + 1.7, wy * 2.3, wz * 2.3 - 0.9, 6, 201)
            gross = glatt(-0.18, 0.28, fbm(x * 1.6 + 4, y * 1.6, z * 1.6, 3, 301))
            kueste = glatt(0.0, 0.16, f)
            heb[j, i] = kueste * (0.10 + 1.15 * gross * glatt(0.28, 0.80, g) + 0.22 * glatt(0.1, 0.7, f))
    return land, heb, welcher


@njit(parallel=True)
def empfaenger(h, meer, dxs, dy):
    H, W = h.shape
    rec = np.empty(H * W, np.int32)
    lang = np.empty(H * W, np.float32)
    for j in prange(H):
        dx = dxs[j]
        dd = np.sqrt(dx * dx + dy * dy)
        for i in range(W):
            n = j * W + i
            rec[n] = n
            lang[n] = dy
            if meer[j, i]:
                continue
            best = 0.0
            for b in range(-1, 2):
                jj = j + b
                if jj < 0 or jj >= H:
                    continue
                for a in range(-1, 2):
                    if a == 0 and b == 0:
                        continue
                    ii = (i + a) % W
                    l = dd if (a != 0 and b != 0) else (dx if b == 0 else dy)
                    s = (h[j, i] - h[jj, ii]) / l
                    if s > best:
                        best = s
                        rec[n] = jj * W + ii
                        lang[n] = l
    return rec, lang


@njit
def einzug(rec, order, flaeche):
    A = flaeche.copy()
    for k in range(order.size - 1, -1, -1):
        n = order[k]
        r = rec[n]
        if r != n:
            A[r] += A[n]
    return A


@njit
def loesen(h, rec, lang, order, A, heb, meer, K, dt, m):
    for k in range(order.size):
        n = order[k]
        if meer[n]:
            continue
        r = rec[n]
        if r == n:
            h[n] += dt * heb[n] * 0.2
            continue
        F = K * dt * A[n] ** m / lang[n]
        h[n] = (h[n] + dt * heb[n] + F * h[r]) / (1.0 + F)


@njit
def _rauf(hv, hn, g, v, n):
    i = g
    while i > 0:
        p = (i - 1) >> 1
        if hv[p] <= v:
            break
        hv[i] = hv[p]; hn[i] = hn[p]
        i = p
    hv[i] = v; hn[i] = n


@njit
def _raus(hv, hn, g):
    v0, n0 = hv[0], hn[0]
    g -= 1
    v, n = hv[g], hn[g]
    i = 0
    while True:
        c = 2 * i + 1
        if c >= g:
            break
        if c + 1 < g and hv[c + 1] < hv[c]:
            c += 1
        if hv[c] >= v:
            break
        hv[i] = hv[c]; hn[i] = hn[c]
        i = c
    hv[i] = v; hn[i] = n
    return v0, n0, g


@njit
def fuellen(h, meer, eps):
    """Senken bis zum Ueberlauf fuellen, damit jeder Fluss das Meer findet."""
    H, W = h.shape
    N = H * W
    aus = h.copy().ravel()
    fertig = np.zeros(N, np.uint8)
    hv = np.empty(N, np.float32)
    hn = np.empty(N, np.int32)
    g = 0
    for j in range(H):
        for i in range(W):
            if meer[j, i]:
                n = j * W + i
                fertig[n] = 1
                rand = False
                for b in range(-1, 2):
                    jj = j + b
                    if 0 <= jj < H:
                        for a in range(-1, 2):
                            if not meer[jj, (i + a) % W]:
                                rand = True
                if rand:
                    _rauf(hv, hn, g, aus[n], n); g += 1
    while g > 0:
        v, n, g = _raus(hv, hn, g)
        j, i = n // W, n % W
        for b in range(-1, 2):
            jj = j + b
            if jj < 0 or jj >= H:
                continue
            for a in range(-1, 2):
                m = jj * W + (i + a) % W
                if fertig[m]:
                    continue
                fertig[m] = 1
                if aus[m] < v + eps:
                    aus[m] = v + eps
                _rauf(hv, hn, g, aus[m], m); g += 1
    return aus.reshape(H, W)


def erodieren(h, heb, meer, schritte, dt, K, fuell_alle=6, m=0.48):
    H, W = h.shape
    phi = (0.5 - (np.arange(H) + 0.5) / H) * np.pi
    dy = np.pi * R_KM / H
    dxs = np.maximum(2 * np.pi * R_KM / W * np.cos(phi), dy * 0.12).astype(np.float32)
    fl = np.repeat((dxs * dy)[:, None], W, 1).astype(np.float64).ravel()
    A = None
    for s in range(schritte):
        if s % fuell_alle == 0:
            h = fuellen(h, meer, 1e-4)
        rec, lang = empfaenger(h, meer, dxs, dy)
        order = np.argsort(h.ravel(), kind="stable").astype(np.int32)
        A = einzug(rec, order, fl)
        f = h.ravel().copy()
        loesen(f, rec, lang, order, A, heb.ravel(), meer.ravel(), K, dt, m)
        h = f.reshape(H, W)
        h[meer] = np.minimum(h[meer], 0)
    return h, A.reshape(H, W)


def hoch(a, W, H):
    import cv2
    return cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)


@njit(parallel=True, fastmath=True)
def feinheit(W, H, f, okt, s, gain):
    aus = np.empty((H, W), np.float32)
    for j in prange(H):
        phi = (0.5 - (j + 0.5) / H) * np.pi
        cp, sp = np.cos(phi), np.sin(phi)
        for i in range(W):
            lam = ((i + 0.5) / W - 0.5) * 2 * np.pi
            aus[j, i] = fbm(cp * np.sin(lam) * f, sp * f, cp * np.cos(lam) * f, okt, s, gain)
    return aus


if __name__ == "__main__":
    t = time.time()
    K = np.array([[np.radians(l), np.radians(p), np.radians(a), np.radians(b), np.radians(d), s]
                  for _, l, p, a, b, d, s in KONTINENTE])
    W, H = 2048, 1024
    land, heb, wer = grundform(W, H, K)
    print("Form", round(time.time() - t, 1), "Land:", round(float((land > 0).mean()), 3), flush=True)
    meer = land <= 0
    h = np.where(meer, 0, 0.05 + 0.3 * land + 0.25 * feinheit(W, H, 14.0, 6, 401, 0.55)).astype(np.float32)
    h = np.maximum(h, np.where(meer, 0, 0.01)).astype(np.float32)
    h, A = erodieren(h, heb, meer, 42, 0.30, 0.42)
    print("grob", round(time.time() - t, 1), h.max(), flush=True)
    # feiner nachrechnen: Kuesten neu aus der Formel, Hoehen hochgerechnet
    W2, H2 = 4096, 2048
    land2, heb2, wer2 = grundform(W2, H2, K)
    meer2 = land2 <= 0
    h2 = hoch(h, W2, H2)
    h2 = h2 + 0.10 * feinheit(W2, H2, 60.0, 5, 501, 0.55) * np.clip(h2, 0.1, 1.5)
    h2 = np.where(meer2, 0, np.maximum(h2, 0.012)).astype(np.float32)
    h2, A2 = erodieren(h2, heb2, meer2, 16, 0.10, 0.42, 5)
    print("fein", round(time.time() - t, 1), h2.max(), np.percentile(h2[~meer2], [10, 50, 90, 99]), flush=True)
    np.savez(AUS + "relief.npz", h=h2.astype(np.float32), A=A2.astype(np.float32),
             land=land2, heb=heb2, wer=wer2)
    import cv2
    g = np.where(meer2, 0, 60 + 195 * np.clip(h2 / np.percentile(h2, 99.7), 0, 1))
    cv2.imwrite(AUS + "probe_h.png", cv2.resize(g.astype(np.uint8), (2048, 1024), interpolation=cv2.INTER_AREA))
