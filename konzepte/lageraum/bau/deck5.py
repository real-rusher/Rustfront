"""Derselbe Kartenraum von oben, so wie das Spiel ihn zeigen wird. Aufruf: deck5.py"""
import sys; sys.argv=["raum5","deck"]; sys.path.insert(0,"/home/claude/konzept/l5"); from raum5 import *
B,H,PM=800,450,46.0                                    # Punkte, Punkte je Meter
s=szene(B,H,48); alles(); s.render.film_transparent=False
gl=ERG["globus"]; gl.data.materials.clear(); n=Netz("GlobusOben"); d=n.k("ShaderNodeBsdfPrincipled"); q=n.rausch(2.6,8,.6); n.l(n.misch(n.rampe(q,(.48,0.),(.52,1.)),(.03,.09,.09),(.42,.25,.10)),d.inputs["Base Color"]); d.inputs["Roughness"].default_value=.4; n.l(d.outputs[0],n.raus.inputs[0]); gl.data.materials.append(n.m)
# Nachbarraeume: Gang hinter der Tuer, Treppe, Kisten
for i in range(-6,7):
    for j in range(-3,0): kasten(i*1.5,-5.9+j*1.5+1.0,-.03,1.485,1.485,.06,M["riffel"],.008,seg=2)
for x in (-9.6,9.6): kasten(x,-6.7,.6,.3,3.4,1.2,M["gruen2"],.02)
kasten(-5.6,-5.05,.6,8.2,.34,1.2,M["gruen2"],.02); kasten(5.6,-5.05,.6,8.2,.34,1.2,M["gruen2"],.02); kasten(0,-8.35,.6,19,.34,1.2,M["gruen2"],.02)
for x in range(-9,10): niet((x*1.0,-5.05,1.2),.05,M["blank"],dreh=(0,0,0)); niet((x*1.0,-8.35,1.2),.05,M["blank"],dreh=(0,0,0))
for x,y,b,t,h,m,w in ((-6.6,-5.75,1.1,.8,.8,"holz",.05),(-5.5,-5.65,.8,.7,.6,"gruen",-.1),(6.9,-7.7,1.3,.8,.9,"gelb",.02),(8.3,-7.6,.9,.9,.7,"holz",.2),(-8.4,-7.6,1.2,.9,.9,"beige",0),(4.6,-5.7,.7,.6,.6,"rot",.1)): kasten(x,y,h/2,b,t,h,M[m],.02,dreh=(0,0,w)); [kasten(x,y,h/2+q*h*.3,b+.02,t+.02,.05,M["eisen"],.005,dreh=(0,0,w)) for q in (-1,1)]
for k in range(9): kasten(-3.2+k*.16,-7.6,.05+k*.02,.12,1.1,.05,M["blank"],.006)
rohr(0,-8.05,.35,.09,18,M["kupfer"],"X"); rohr(0,-7.8,.30,.05,18,M["rostig"],"X")
for x in (-7.5,-2.5,2.5,7.5): licht("AREA",(x,-6.7,3.2),(x,-6.7,0),60,(1.,.70,.40),.8)
licht("AREA",(0,-1.5,6.5),(0,-1.5,0),420,(1.,.86,.68),9,9); licht("AREA",(-4,5,6),(0,-1,0),90,(.6,.75,1.),4)
bpy.context.view_layer.update()
# Decke und alles Hohe weg
for o in list(bpy.data.objects):
    if o.type not in("MESH","CURVE","FONT"): continue
    z=[(o.matrix_world@Vector(c)).z for c in o.bound_box]
    if max(z)>3.0 and o.name!="Globus": o.hide_render=True
for o in bpy.data.objects:
    if o.type=="LIGHT" and o.data.type=="SPOT": o.data.energy*=.35
c=bpy.data.cameras.new("Oben"); c.type="ORTHO"; c.ortho_scale=B/PM; o=bpy.data.objects.new("Oben",c); bpy.context.scene.collection.objects.link(o); o.location=(0,-3.55,14); s.camera=o; exr("deck")
