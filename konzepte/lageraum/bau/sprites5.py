"""Bedienteile als freigestellte Bilder: Rahmen am Schwenkarm, Leuchttasten, Etiketten, Lampen. Genau von vorn gesehen."""
import sys, os, json; sys.path.insert(0,"/home/claude/konzept/l5"); from bau import *; import numpy as np
from teile import _rev
RAUS="/home/claude/konzept/l5/roh/"; WAS=sys.argv[1]; Q=len(sys.argv)>2
def szene(b,h,ppm,proben=64):
    """Bildmitte = Nullpunkt, b x h Meter, ppm Bildpunkte je Meter, Kamera leicht perspektivisch."""
    f=.4 if Q else 1; s=neu(int(b*ppm*f),int(h*ppm*f),20 if Q else proben,durchsichtig=True); s.render.image_settings.file_format="OPEN_EXR"; s.render.image_settings.color_depth="16"; s.render.image_settings.color_mode="RGBA"; s.cycles.use_light_tree=False; random.seed(5); stoffe()
    s.world.node_tree.nodes["Background"].inputs[0].default_value=(.030,.032,.040,1); d=3.2; k=kamera((0,-d,0),(0,0,0),d*36/b); k.data.sensor_width=36; k.data.sensor_fit="HORIZONTAL"; return s
def lichter(g=1.0):
    licht("AREA",(-.9*g,-1.5*g,1.5*g),(0,0,0),34*g*g,(1.,.78,.52),.5*g); licht("AREA",(1.6*g,-1.2*g,.3*g),(0,0,0),9*g*g,(.45,.66,1.),.9*g); licht("AREA",(0,-1.0*g,-1.6*g),(0,0,0),6*g*g,(1.,.42,.14),1.2*g,.4*g); licht("AREA",(0,.3*g,1.4*g),(0,-.2,0),12*g*g,(1.,.7,.4),1.4*g,.2*g)
def speichern(n):
    p=RAUS+"s_"+n+".exr"; rendern(p); im=bpy.data.images.load(p); b,h=im.size; a=np.empty(b*h*4,np.float32); im.pixels.foreach_get(a); np.save(p[:-4]+".npy",a.reshape(h,b,4)[::-1].astype(np.float16)); os.remove(p); print(n,b,h,"fertig",flush=True)
def fern(name,b,h,ppm):
    """Kopf des Fernschreibers: Papierbahn zwischen Schienen, oben die Rolle, unten Platz fuer Leuchttasten."""
    B,H=b+.30,h+.52; szene(B,H,ppm); z=.02          # Papiermitte
    kasten(0,.08,z-.03,b+.17,.10,h+.24,M["gruen"],.022)
    for s in (-1,1):
        kasten(s*(b/2+.036),.0,z,.050,.07,h+.10,M["blank"],.010)
        for q in range(9): schraube((s*(b/2+.036),-.037,z-h/2+.03+q*(h-.06)/8),.0095,M["messing"],w=q)
        rohr(s*(b/2+.105),.0,z+h/2+.058,.040,.045,M["schwarz"],"X",ecken=32,fase=.008); [kasten(s*(b/2+.105),-.040*math.cos(k*.7),z+h/2+.058+.040*math.sin(k*.7),.046,.004,.004,M["blank"],0) for k in range(-1,2)]
    flaeche(0,.020,z,b,h,M["papier"])
    kasten(0,.045,z+h/2+.145,b+.21,.22,.135,M["gruen"],.028,seg=5); kasten(0,-.02,z+h/2+.055,b+.03,.05,.045,M["dunkel"],.010); rohr(0,-.018,z+h/2+.040,.018,b+.01,M["gummi"],"X"); rohr(0,.05,z+h/2+.225,.050,b-.04,M["papier"],"X",ecken=64)
    kasten(0,-.069,z+h/2+.148,.30,.006,.055,M["messing"],.003); schrift("FERNSCHREIBER 14",(0,-.0735,z+h/2+.138),.030,.0008,M["schwarz"],fase=0,aus="CENTER",font="barlow-condensed-latin-700-normal.ttf")
    for x,m in ((-.235,"amber"),(.235,"teal")): lampe_klein(x,-.068,z+h/2+.148,.0105,True,m)
    for x in (-b/2-.06,b/2+.06): schraube((x,-.067,z+h/2+.185),.011,M["blank"],w=x); schraube((x,-.067,z+h/2+.105),.011,M["blank"],w=x*3)
    zu=z-h/2-.125; kasten(0,.035,zu,b+.21,.20,.19,M["gruen"],.026,seg=5); kasten(0,-.068,zu,b+.10,.012,.115,M["schwarz"],.006)
    for s in (-1,1): schraube((s*(b/2+.078),-.067,zu+.06),.011,M["blank"],w=s); schraube((s*(b/2+.078),-.067,zu-.06),.011,M["blank"],w=s*2)
    kabel([(b/2+.06,.06,z+h/2+.20),(b/2+.14,.10,z+h/2+.24),(b/2+.10,.3,z+h/2+.5)],.013,M["gummi"])
    lichter(1.0); speichern(name); json.dump(dict(B=B,H=H,papier=[-b/2,z+h/2,b/2,z-h/2],tasten=[-(b+.10)/2,zu+.0575,(b+.10)/2,zu-.0575]),open(RAUS+"mass_s_"+name+".json","w"))
def rahmen(name,b,h,ppm,stangen=True):
    """Stahltafel mit dunklem Feld; darauf malt der Browser die Leuchttasten."""
    B,H=b+.24,h+.30; szene(B,H,ppm)
    kasten(0,.05,0,b+.13,.07,h+.13,M["gruen"],.022,seg=4); rundrahmen(b,h,.012,.040,.045,.0,0,M["blank"],.008); flaeche(0,.012,0,b+.01,h+.01,M["dunkel"])
    for sx in (-1,1):
        n=max(2,int(h/.16))
        for q in range(n+1): schraube((sx*(b/2+.022),-.032,-h/2+q*h/n),.0095,M["messing"],w=q)
        n=max(2,int(b/.16))
        for q in range(1,n): schraube((-b/2+q*b/n,-.032,sx*(h/2+.022)),.0095,M["messing"],w=q)
        if stangen: rohr(sx*(b/2-.05),.07,h/2+.12,.016,.24,M["blank"]); rohr(sx*(b/2-.05),.07,h/2+.075,.026,.03,M["messing"])
    lichter(1.0); speichern(name); json.dump(dict(B=B,H=H,feld=[-b/2,h/2,b/2,-h/2]),open(RAUS+"mass_s_"+name+".json","w"))
def taste(name,b,h,ppm,an):
    """Leuchttaste: Milchglas im Stahlrahmen. an: hinterleuchtet."""
    szene(b,h,ppm,96); r=.004
    rundrahmen(b-.0110,h-.0110,.0045,.0042,.013,.0,0,M["blank"],.0013); kasten(0,.012,0,b-.004,.012,h-.004,M["schwarz"],.003)
    n=Netz("Milchglas"); p=n.k("ShaderNodeBsdfPrincipled"); q=n.rausch(30,4,.5); p.inputs["Roughness"].default_value=.24
    if an:
        o=n.ort("Object"); sx=n.k("ShaderNodeSeparateXYZ"); n.l(o,sx.inputs[0]); x=n.rech("ABSOLUTE",n.rech("DIVIDE",sx.outputs[0],b/2)); z=n.rech("ABSOLUTE",n.rech("DIVIDE",sx.outputs[2],h/2)); f=n.rech("SUBTRACT",1.0,n.rech("ADD",n.rech("MULTIPLY",n.rech("POWER",x,4.),.45),n.rech("MULTIPLY",n.rech("POWER",z,2.5),.45))); 
        n.wert(p.inputs["Base Color"],(.75,.52,.26)); p.inputs["Emission Color"].default_value=(1.,.42,.07,1); n.l(n.rech("MULTIPLY",f,.62),p.inputs["Emission Strength"])
    else: n.wert(p.inputs["Base Color"],n.misch(q,(.17,.145,.105),(.22,.19,.14)))
    n.l(p.outputs[0],n.raus.inputs[0]); kasten(0,-.001 if an else -.004,0,b-.0135,.012,h-.0135,n.m,.0026,seg=4)
    lichter(.5); speichern(name)
def etikett(name,b,h,ppm):
    """Metallrahmen mit Papierstreifen dahinter, wie an alten Schubladen."""
    szene(b,h,ppm,96); flaeche(0,.0035,0,b-.006,h-.006,M["papier"]); rundrahmen(b-.0086,h-.0086,.0022,.0034,.005,.0,0,M["messing"],.0010)
    lichter(.5); speichern(name)
def lampe(name,an,ppm=5200,farbe="amber"):
    szene(.030,.030,ppm,96); rohr(0,.0,0,.0135,.008,M["blank"],"Y",ecken=48,fase=.0015); rohr(0,-.004,0,.0115,.008,M["schwarz"],"Y",ecken=48,fase=.001)
    c=dict(amber=(1.,.50,.12),teal=(.12,.95,.75),rot=(1.,.08,.03))[farbe]; n=Netz("L"); p=n.k("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value=(*[x*.35+.01 for x in c],1); p.inputs["Roughness"].default_value=.12
    if an: p.inputs["Emission Color"].default_value=(*c,1); p.inputs["Emission Strength"].default_value=1.4
    n.l(p.outputs[0],n.raus.inputs[0]); kugel(0,-.006,0,.0095,n.m); lichter(.5); speichern(name)
def lineal(name,b,h,ppm):
    """Ablesefenster: zwei duenne Messingschienen mit rotem Zeiger, faehrt auf der Papierbahn auf und ab."""
    szene(b,h,ppm,96)
    for s in (-1,1): rohr(0,-.004,s*(h/2-.006),.0032,b-.016,M["messing"],"X",ecken=20); kasten(s*(b/2-.008),-.003,0,.012,.010,h-.004,M["messing"],.003); schraube((s*(b/2-.008),-.008,0),.0032,M["eisen"],w=s)
    bm=bmesh.new(); v=[bm.verts.new(q) for q in ((-b/2+.016,-.006,.0085),(-b/2+.016,-.006,-.0085),(-b/2+.032,-.006,0))]; bm.faces.new(v); me=bpy.data.meshes.new("Z"); bm.to_mesh(me); bm.free(); me.materials.append(M["rot"]); o=bpy.data.objects.new("Z",me); bpy.context.scene.collection.objects.link(o); m=o.modifiers.new("S","SOLIDIFY"); m.thickness=.003
    lichter(.5); speichern(name)
L=dict(fern_q=lambda:fern("fern_q",.64,.80,1180),fern_h=lambda:fern("fern_h",.72,.50,1300),start_q=lambda:rahmen("start_q",.42,.66,1300),start_h=lambda:rahmen("start_h",.74,.62,1250),bank_h=lambda:rahmen("bank_h",.74,.66,1250,False),
 taste_aus=lambda:taste("taste_aus",.300,.064,3200,False),taste_an=lambda:taste("taste_an",.300,.064,3200,True),kurz_aus=lambda:taste("kurz_aus",.120,.052,4200,False),kurz_an=lambda:taste("kurz_an",.120,.052,4200,True),
 etikett=lambda:etikett("etikett",.260,.040,3600),lampe_aus=lambda:lampe("lampe_aus",False),lampe_an=lambda:lampe("lampe_an",True),lampe_teal=lambda:lampe("lampe_teal",True,farbe="teal"),lampe_rot=lambda:lampe("lampe_rot",True,farbe="rot"),lineal=lambda:lineal("lineal",.66,.060,1800))
for n in (L if WAS=="alles" else WAS.split(",")): L[n]()
