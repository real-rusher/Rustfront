"""Wolken, Staubsturm und Rauch der Front: von einem Windfeld mitgezogen."""
import time
import cv2
import numpy as np
from numba import njit, prange
from welt import AUS, fbm, grat, glatt

W, H = 4096, 2048
w, h = 1024, 512


@njit(parallel=True, fastmath=True)
def strom(w, h, wirbel):
    """Stromfunktion: Baender, Rauschen, Tiefdruckwirbel."""
    p = np.empty((h, w), np.float32)
    for j in prange(h):
        phi = (0.5 - (j + 0.5) / h) * np.pi
        cp, sp = np.cos(phi), np.sin(phi)
        for i in range(w):
            lam = ((i + 0.5) / w - 0.5) * 2 * np.pi
            x, y, z = cp * np.sin(lam), sp, cp * np.cos(lam)
            s = 0.055 * np.sin(phi * 5.0 + 0.4 * fbm(x * 2, y * 2, z * 2, 3, 1201))
            s += 0.135 * fbm(x * 2.0, y * 2.0, z * 2.0, 3, 1231, 0.42)
            for k in range(wirbel.shape[0]):
                l0, p0, r, st = wirbel[k]
                c = np.sin(p0) * sp + np.cos(p0) * cp * np.cos(lam - l0)
                d = np.arccos(max(-1.0, min(1.0, c))) / r
                s += st * np.exp(-d * d)
            p[j, i] = s
    return p


@njit(inline="always")
def bi(a, u, v):
    H, W = a.shape
    v = min(max(v, 0.0), H - 1.001)
    i0 = int(np.floor(u)); j0 = int(v)
    fx = u - i0; fy = v - j0
    i1 = (i0 + 1) % W; i0 = i0 % W
    return ((a[j0, i0] * (1 - fx) + a[j0, i1] * fx) * (1 - fy)
            + (a[j0 + 1, i0] * (1 - fx) + a[j0 + 1, i1] * fx) * fy)


@njit(parallel=True, fastmath=True)
def ziehen(W, H, ul, vl, wirbel, feuer, staub_l, staub_b):
    aus = np.empty((H, W, 3), np.float32)
    h, w = ul.shape
    fh, fw = feuer.shape
    for j in prange(H):
        phi0 = (0.5 - (j + 0.5) / H) * np.pi
        for i in range(W):
            lam0 = ((i + 0.5) / W - 0.5) * 2 * np.pi
            lam, phi = lam0, phi0
            rauch = 0.0
            pos = np.empty((4, 3))
            q = 0
            for s in range(72):
                u = (lam / (2 * np.pi) + 0.5) * w - 0.5
                v = (0.5 - phi / np.pi) * h - 0.5
                a = bi(ul, u, v); b = bi(vl, u, v)
                c = max(np.cos(phi), 0.12)
                lam -= a * 0.0125 / c
                phi -= b * 0.0125
                phi = min(1.553, max(-1.553, phi))
                if s < 34:
                    fv = bi(feuer, (lam / (2 * np.pi) + 0.5) * fw - 0.5, (0.5 - phi / np.pi) * fh - 0.5)
                    rauch += fv * np.exp(-s * 0.055)
                if s == 5 or s == 18 or s == 40 or s == 71:
                    cp = np.cos(phi)
                    pos[q, 0], pos[q, 1], pos[q, 2] = cp * np.sin(lam), np.sin(phi), cp * np.cos(lam)
                    q += 1
            # grobe Formen weit gezogen, feine nur kurz
            g = 1.00 * fbm(pos[3, 0] * 3.2, pos[3, 1] * 3.2, pos[3, 2] * 3.2, 4, 1301, 0.55)
            g += 0.62 * fbm(pos[2, 0] * 9.0, pos[2, 1] * 9.0, pos[2, 2] * 9.0, 4, 1331, 0.55)
            g += 0.46 * fbm(pos[1, 0] * 26, pos[1, 1] * 26, pos[1, 2] * 26, 4, 1361, 0.58)
            g += 0.36 * fbm(pos[0, 0] * 80, pos[0, 1] * 80, pos[0, 2] * 80, 4, 1391, 0.60)
            # Quellwolken: feine Koernung, kaum verzogen
            cx, cy, cz = pos[0, 0], pos[0, 1], pos[0, 2]
            ko = fbm(cx * 150, cy * 150, cz * 150, 4, 1511, 0.62)
            fl = fbm(cx * 13, cy * 13, cz * 13, 3, 1531, 0.5)
            g += 0.30 * ko + 0.34 * glatt(0.02, 0.36, fl) * (0.25 + ko)
            br = abs(np.degrees(phi0))
            # Guertel: feucht am Aequator-Rand und in mittleren Breiten, trocken bei VELD
            b0 = 0.05 + 0.20 * glatt(34, 50, br) - 0.16 * glatt(60, 76, br) - 0.15 * glatt(28, 8, br)
            for k in range(wirbel.shape[0]):
                l0, p0, r, st = wirbel[k]
                c = np.sin(p0) * np.sin(phi0) + np.cos(p0) * np.cos(phi0) * np.cos(lam0 - l0)
                d = np.arccos(max(-1.0, min(1.0, c))) / r
                b0 += 0.30 * np.exp(-d * d * 1.3) - 0.75 * np.exp(-(d / 0.075) ** 2)
            f = glatt(0.04, 0.86, g + b0 - 0.03)
            aus[j, i, 0] = f ** 1.35
            # Staubsturm
            c = np.sin(staub_b) * np.sin(phi0) + np.cos(staub_b) * np.cos(phi0) * np.cos(lam0 - staub_l)
            d = np.degrees(np.arccos(max(-1.0, min(1.0, c))))
            t = glatt(-0.18, 0.45, g * 0.9 + 0.55 * glatt(16, 2, d) - 0.12) * glatt(19, 7, d + 9 * fbm(pos[2, 0] * 4, pos[2, 1] * 4, pos[2, 2] * 4, 4, 1421))
            aus[j, i, 1] = t
            aus[j, i, 2] = 1 - np.exp(-rauch * (0.9 + 2.2 * max(0.0, 0.35 + fbm(pos[0, 0] * 60, pos[0, 1] * 60, pos[0, 2] * 60, 4, 1451, 0.6))))
    return aus


if __name__ == "__main__":
    t0 = time.time()
    g = np.radians
    wirbel = np.array([
        (g(-34), g(38), 0.24, -0.16), (g(48), g(44), 0.20, -0.13), (g(-52), g(-22), 0.17, 0.11),
        (g(18), g(-37), 0.19, 0.13), (g(82), g(-18), 0.15, 0.10), (g(118), g(36), 0.24, -0.15),
        (g(-112), g(28), 0.22, -0.14), (g(-165), g(-42), 0.24, 0.15), (g(112), g(-46), 0.20, 0.13),
        (g(-8), g(56), 0.15, -0.09), (g(-95), g(-52), 0.18, 0.12)], np.float64)
    p = strom(w, h, wirbel)
    dphi = np.pi / h
    phi = (0.5 - (np.arange(h) + 0.5) / h) * np.pi
    dy = -(np.gradient(p, axis=0)) / dphi                      # nach Norden positiv
    dx = (np.roll(p, -1, 1) - np.roll(p, 1, 1)) / 2 / (2 * np.pi / w) / np.maximum(np.cos(phi), 0.12)[:, None]
    ul, vl = (-dy).astype(np.float32), dx.astype(np.float32)
    ul += 0.13                                                  # Grundwind nach Osten: Rauch zieht rechts weg
    d = np.load(AUS + "karten.npz")
    fe = cv2.resize(d["feuer"], (2048, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    a = ziehen(W, H, ul, vl, wirbel, fe, g(31.0), g(9.0))
    a = np.clip(a, 0, 1)
    np.save(AUS + "wolken.npy", (a * 255 + 0.5).astype(np.uint8))
    cv2.imwrite(AUS + "probe_wolken.jpg", cv2.resize((a[..., ::-1] * 255).astype(np.uint8), (2048, 1024), interpolation=cv2.INTER_AREA))
    print("Wolken", round(time.time() - t0, 1), "Bedeckung", a.mean((0, 1)))
