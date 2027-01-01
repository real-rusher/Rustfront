"""Karten fuer die Webfassung: 4096 fuer Rechner, 2048 fuer Handys."""
import cv2, json, os
import numpy as np
from welt import AUS, KONTINENTE
Z = "/home/claude/konzept/web/karten/"
os.makedirs(Z, exist_ok=True)
d = np.load(AUS + "karten.npz"); wo = np.load(AUS + "wolken.npy")
Q444 = [cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
def ab(a, b): return cv2.resize(a, (b, b // 2), interpolation=cv2.INTER_AREA)
def jpg(n, a, q, voll=True): cv2.imwrite(Z + n + ".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, q] + (Q444 if voll else []))
land = (d["sid"] > 0).astype(np.uint8) * 255
for b, k in ((4096, "g"), (2048, "k")):
    jpg("tag_" + k, ab(d["rgb"], b)[..., ::-1], 86, False)
    nm = ab(d["nm"], b); me = ab(d["meer"], b)
    jpg("rel_" + k, np.dstack([me, nm[..., 1], nm[..., 0]]), 84 if b > 3000 else 88)
    jpg("nacht_" + k, ab(d["licht"], b)[..., ::-1], 84)
    jpg("wolken_" + k, ab(wo, b)[..., ::-1], 84)
r = ab(d["rand"], 2048); l = cv2.resize(land, (2048, 1024), interpolation=cv2.INTER_AREA); f = ab(d["feuer"], 2048)
f = np.where(f < 6, 0, f).astype(np.uint8)
cv2.imwrite(Z + "sektor.png", np.dstack([f, l, r]), [cv2.IMWRITE_PNG_COMPRESSION, 9])
cv2.imwrite(Z + "id.png", cv2.resize(d["sid"], (2048, 1024), interpolation=cv2.INTER_NEAREST))
m = d["mitten"]
json.dump([[int(a), int(k), round(float(np.degrees(lo)), 2), round(float(np.degrees(la)), 2)] for a, k, lo, la in m], open(Z + "sektoren.json", "w"))
print({f: os.path.getsize(Z + f) // 1024 for f in sorted(os.listdir(Z))}); print(m.shape, [k[0] for k in KONTINENTE])
