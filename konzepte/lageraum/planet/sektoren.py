"""Kontinente in Sektoren teilen: gleich grosse Zellen mit natuerlichen Grenzen."""
import numpy as np
import cv2
from numba import njit, prange
from welt import fbm


@njit(parallel=True, fastmath=True)
def verbogen(W, H):
    p = np.empty((H, W, 3), np.float32)
    for j in prange(H):
        phi = (0.5 - (j + 0.5) / H) * np.pi
        cp, sp = np.cos(phi), np.sin(phi)
        for i in range(W):
            lam = ((i + 0.5) / W - 0.5) * 2 * np.pi
            x, y, z = cp * np.sin(lam), sp, cp * np.cos(lam)
            p[j, i, 0] = x + 0.055 * fbm(x * 9, y * 9, z * 9, 5, 901, 0.55)
            p[j, i, 1] = y + 0.055 * fbm(x * 9, y * 9, z * 9, 5, 931, 0.55)
            p[j, i, 2] = z + 0.055 * fbm(x * 9, y * 9, z * 9, 5, 961, 0.55)
    return p


def teilen(wer, land, anzahl):
    H, W = wer.shape
    P = verbogen(W, H)
    cp = np.cos((0.5 - (np.arange(H) + 0.5) / H) * np.pi)
    sid = np.zeros((H, W), np.uint8)
    mitten = []
    nr = 1
    rnd = np.random.default_rng(4)
    for k, n in anzahl.items():
        m = (wer == k) & (land > 0)
        jj, ii = np.nonzero(m)
        w = cp[jj]
        q = rnd.choice(jj.size, min(9000, jj.size), replace=False, p=w / w.sum())
        S = P[jj[q], ii[q]]
        C = S[rnd.choice(len(S), n, replace=False)]
        for _ in range(60):                                # Lloyd: gleich grosse Zellen
            a = np.argmin(((S[:, None] - C[None]) ** 2).sum(-1), 1)
            C = np.array([S[a == c].mean(0) if (a == c).any() else C[c] for c in range(n)])
        # auch Wasser dicht vor der Kueste gehoert zum Sektor (Inseln nicht zerschneiden)
        m2 = (wer == k) & (land > -0.35)
        jj, ii = np.nonzero(m2)
        A = P[jj, ii]
        a = np.empty(len(A), np.int64)
        for s in range(0, len(A), 200000):
            a[s:s + 200000] = np.argmin(((A[s:s + 200000, None] - C[None]) ** 2).sum(-1), 1)
        sid[jj, ii] = (a + nr).astype(np.uint8)
        for c in range(n):
            v = C[c] / np.linalg.norm(C[c])
            mitten.append((nr + c, k, np.arctan2(v[0], v[2]), np.arcsin(v[1])))
        nr += n
    ganz = sid.copy()
    sid = np.where(land > 0, sid, 0).astype(np.uint8)
    # Abstand zur Sektorgrenze (nur zwischen Sektoren, nicht zur Kueste)
    g = np.zeros((H, W), np.uint8)
    for a, b in ((0, 1), (1, 0)):
        v = np.roll(ganz, (a, b), (0, 1))
        g |= ((v != ganz) & (v > 0) & (ganz > 0)).astype(np.uint8)
    d = cv2.distanceTransform(1 - g, cv2.DIST_L2, 5)
    rand = np.clip(d * 6, 0, 255).astype(np.uint8)
    return sid, rand, np.array(mitten)
