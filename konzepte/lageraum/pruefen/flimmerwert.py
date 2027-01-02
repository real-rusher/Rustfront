"""Vergleicht zwei Aufnahmen von flimmer.py: wie stark springen Helligkeit und Lage des Schriftzugs von Bild zu Bild hin und her?"""
import numpy as np, cv2, sys
for n in sys.argv[1:]:
    q=np.load(n); B=q["B"].astype(np.float32); g=B.mean(-1); g=g[:, :130, :480] if g.shape[1]>130 else g; m=g.mean((1,2)); h=cv2.createHanningWindow(g[0].shape[::-1],cv2.CV_32F); d=np.array([cv2.phaseCorrelate(g[i-1],g[i],h)[0] for i in range(1,len(g))]); E=[i for i,x in enumerate(q["W"][:,7]) if x>0]
    w=lambda v: float(np.mean(np.maximum(0,-v[1:]*v[:-1]))**.5)                                   # nur was im naechsten Bild gleich wieder umkehrt: das sieht man als Flimmern
    dh=np.diff(m)/m.mean()*100; print(n.split("/")[-1],len(g),"Bilder, Tritte bei",E,"| Helligkeit: groesster Sprung %.2f %%, Hin-und-her %.3f %%"%(np.abs(dh).max(),w(dh)),"| Lage: groesste Bewegung je Bild %.2f Punkte, Hin-und-her quer %.3f hoch %.3f Punkte"%(np.hypot(*d.T).max(),w(d[:,0]),w(d[:,1])))
