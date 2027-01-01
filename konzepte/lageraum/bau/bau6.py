"""Alle Bauteile des neuen Mechs und die Fahrzeuge bauen und fuer den Browser packen."""
import sys; sys.path.insert(0,"/home/claude/konzept/l5"); import mw6; from mw6 import *; from teile import _rev; import mech6a as A, mech6b as Bb; from gestell6 import GESTELL
def dick(f,x,y): f(); bpy.context.view_layer.update(); [setattr(o,"matrix_world",Matrix.Diagonal((x,y,1,1))@o.matrix_world) for o in list(bpy.data.objects)]
L=[("c%d"%i,getattr(A,"c%d"%i)) for i in range(5)]+[("c4_ketten",A.c4_ketten),("k_schenkel",lambda:dick(A.k_schenkel,1.22,1.18)),("k_wade",lambda:dick(A.k_wade,1.22,1.18)),("k_fuss",lambda:dick(A.k_fuss,1.20,1.16))]+[(n,getattr(A,n)) for n in("l_schenkel","l_wade","l_fuss","s_schenkel","s_wade","b_schenkel","b_wade","b_fuss")]+[("%s%d"%(a,i),getattr(Bb,"%s%d"%(a,i))) for a,n in(("h",5),("a",7),("r",6),("p",3)) for i in range(n)]
for n,f in L: teil(n,f)
# Zinnfigur und Fahrzeuge wie bisher, jetzt mit abgestossenen Kanten
q=open("/home/claude/konzept/l5/mech5.py").read(); i=q.index("def zinn():"); j=q.index("# ── Ausgeben ──"); g=dict(globals()); q5=open("/home/claude/konzept/l5/mech5.py").read(); a=q5.index("def K(x,y,z"); b=q5.index("# ── Rumpf ──"); exec(q5[a:b],g); g["S"]=mw6.S; exec(q[i:j],g); teil("m_zinn",g["zinn"])
q=open("/home/claude/konzept/figuren.py").read(); a=q.index("def K(x,y,z"); b=q.index("def sammeln("); g=dict(globals()); g["M"]=mw6.S; exec(q[a:b].replace("bpy.context.collection","bpy.context.scene.collection"),g)
for n in("panzer","jagd","wagen","tross","werfer","spule","kopf"): teil(n,g["nadelkopf"] if n=="kopf" else g[n])
schreiben("/home/claude/konzept/l5/web/karten/figuren6.json",dict(gestell=GESTELL))
