import sys; sys.argv=["raum5.py","start"]; q=open("raum5.py").read(); exec(q.split("if WAS in A:")[0]); i=q.index("    # Masse fuer den Browser"); j=q.index("; exr(WAS)"); masse=q[i:j].replace("\n    ","\n")[4:]; import textwrap; MA=textwrap.dedent(q[i:j]+'\n')
import random as _r
for WAS in ["start","karte","term_a","funk","bank","schott","term_b"]:
    if WAS in("start","term_b"): szene(64,64,1); alles(); _netz.clear()
    a=A[WAS]; l,r,u,o=a["f"]; kam=kamera5(a); bpy.context.view_layer.update(); tiefe(a,WAS); exec(MA)
