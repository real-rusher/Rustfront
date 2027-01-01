"""Aufriss des Wandlers fuer das Emailleschild: von der Seite aufgeschnitten, man sieht in die Raeume. Und der Blick von oben, wie im Spiel."""
import sys; W_=sys.argv[1]; Q=len(sys.argv)>2; sys.argv=["mech5.py","nichts"]; exec(open("/home/claude/konzept/l5/mech5.py").read().split('if __name__=="__main__":')[0])
RAUS="/home/claude/konzept/l5/roh/"
def speichern(n):
    p=RAUS+n+".exr"; rendern(p); im=bpy.data.images.load(p); b,h=im.size; a=np.empty(b*h*4,np.float32); im.pixels.foreach_get(a); np.save(p[:-4]+".npy",a.reshape(h,b,4)[::-1].astype(np.float16)); os.remove(p); print(n,b,h,"fertig",flush=True)
import os
f=.4 if Q else 1; s=neu(int(1240*f),int(1700*f),16 if Q else 48,durchsichtig=True); s.render.image_settings.file_format="OPEN_EXR"; s.render.image_settings.color_mode="RGBA"; s.cycles.use_light_tree=False; teile.leeren(); S.clear(); random.seed(3)
F1=(.36,.20,.055); F2=(.11,.10,.085)
S.update(lack=lack("a",F1,abrieb=.35,rost=.35,skala=9,schmutz=.5,kante=.004),zweit=lack("b",F2,abrieb=.4,rost=.3,skala=9,kante=.004),metall=stahl("c",rost=.35,skala=10,hell=.8),gummi=einfach("d",(.02,.02,.02),.7),dunkel=einfach("e",(.02,.02,.02),.5),licht=leucht("f",(1.,.55,.16),3),holz=einfach("g",(.2,.1,.04)),stoffbahn=einfach("h",F2),messing=einfach("i",(.6,.36,.12),.3,1.),glas=einfach("j",(.02,.05,.05),.1),haut=einfach("k",(.4,.2,.12)),glut=leucht("l",(1,.25,.04),5))
S["wand"]=einfach("wand",(.30,.24,.16),.8,0,.1,60); S["gruen"]=einfach("gr",(.08,.13,.09),.6); S["blau"]=einfach("bl",(.05,.13,.17),.6); S["rot"]=einfach("ro",(.32,.04,.02),.5); S["weiss"]=einfach("we",(.6,.55,.45),.7); S["schnitt"]=einfach("schn",(.50,.36,.16),.6)
def setz(f,T):
    vor=set(bpy.data.objects); f(); bpy.context.view_layer.update(); [setattr(o,"matrix_world",T@o.matrix_world) for o in bpy.data.objects if o not in vor]
import math
H0=[(.05,.19,.12),(-.09,.02,-.14)]
for s_,(tx,kx,fx) in zip((1,1),H0):
    H=Vector((-.02,.165 if s_==1 and tx>0 else .165,.445)); a1=math.atan2(kx-H.x,.2); K_=H+Vector((math.sin(a1)*.215,0,-math.cos(a1)*.215)); a2=math.atan2(fx-K_.x,K_.z-.046); F=K_+Vector((math.sin(a2)*.205,0,-math.cos(a2)*.205)); q=Matrix.Translation((0,.0 if tx>0 else -.05,0)); sp_=Matrix.Scale(-1,4,Vector((0,1,0)))
    setz(lambda:dick(schenkel,1.5,1.4) if 0 else schenkel(),q@Matrix.Translation(H)@Matrix.Rotation(-a1,4,"Y")@sp_@Matrix.Diagonal((1.5,1.4,1,1))); setz(wade,q@Matrix.Translation(K_)@Matrix.Rotation(-a2,4,"Y")@sp_@Matrix.Diagonal((1.45,1.35,1,1))); setz(fuss,q@Matrix.Translation((F.x,H.y,.046))@sp_@Matrix.Diagonal((1.3,1.25,1,1)))
rumpf(); mast(); bug_fenster(); auf_werft(); zwei=set(bpy.data.objects)
for o in bpy.data.objects: 
    if o.name.startswith("Rumpf"): m=o.modifiers.new("Dick","SOLIDIFY"); m.thickness=.006; m.offset=-1
# Raeume: Boeden und Waende, dahinter warmes Licht
def boden(x0,x1,z): K((x0+x1)/2,.055,z,x1-x0,.13,.006,"schnitt",0)
def wand(x,z0,z1): K(x,.055,(z0+z1)/2,.006,.13,z1-z0,"schnitt",0)
def rueck(x0,x1,z0,z1,m): K((x0+x1)/2,.105,(z0+z1)/2,x1-x0,.004,z1-z0,m,0)
def lamp(x,z,k=.05,c=(1.,.66,.34)): licht("POINT",(x,.030,z-.004),None,k*3.2,c,.010); kugel(x,.05,z+.004,.0028,S["licht"])
def figur(x,z,m="gruen",h=.030,y=.025): Z(x,y,z+h*.30,h*.13,h*.60,m,e=10,f=.001); kugel(x,y,z+h*.76,h*.16,S["haut"]); kugel(x,y,z+h*.82,h*.17,S[m],.7)
# Rumpfdeck E1 (z .585 - .66), Unterdeck E0 (.50 - .58)
boden(-.352,.345,.582); boden(-.30,.27,.500)
for x in (-.215,-.075,.075,.225): wand(x,.583,.662)
for x in (-.15,.03,.155): wand(x,.500,.580)
rueck(-.352,-.215,.583,.662,"rot"); rueck(-.215,-.075,.583,.662,"wand"); rueck(-.075,.075,.583,.662,"gruen"); rueck(.075,.225,.583,.662,"wand"); rueck(.225,.340,.583,.690,"blau")
rueck(-.30,-.15,.47,.580,"gruen"); rueck(-.15,.03,.45,.580,"wand"); rueck(.03,.155,.45,.580,"blau"); rueck(.155,.27,.47,.580,"wand")
# Maschinenraum
Z(-.285,.05,.622,.030,.075,"metall","X",24); Z(-.245,.05,.622,.022,.012,"glut","X",24,0); [ring((-.31+k*.018,.05,.622),.031,.0025,S["messing"],dreh=(0,PI/2,0),ecken=24) for k in range(3)]; lamp(-.27,.652,.04,(1.,.4,.12)); figur(-.232,.585,"rot")
# Werkstatt
K(-.150,.055,.603,.075,.045,.005,"holz",.001); [K(-.150+q*.032,.055,.594,.004,.04,.018,"metall",0) for q in(-1,1)]; K(-.165,.05,.611,.016,.014,.011,"metall",.002); K(-.135,.05,.610,.012,.012,.009,"rot",.001); [Z(-.185+k*.012,.10,.640,.0016,.022,"metall",e=8,f=0) for k in range(7)]; figur(-.110,.585); lamp(-.145,.653)
# Ausruestung / Spinde
for k in range(7): K(-.060+k*.0165,.09,.612,.014,.018,.054,"zweit",.002)
K(.055,.05,.598,.020,.03,.026,"holz",.002); lamp(.0,.653); figur(.020,.585,"zweit")
# Funk
for k in range(4): K(.100+k*.026,.085,.622,.024,.025,.040+.010*(k%2),"dunkel",.002); 
for k in range(9): kugel(.093+k*.013,.070,.620+.012*(k%3),.0022,S["licht"])
K(.150,.06,.600,.085,.03,.004,"holz",0); figur(.195,.585,"blau"); lamp(.155,.655)
# Kapselschacht vorn unten und Raum davor
Z(.262,.05,.625,.016,.060,"messing",e=20,f=.004); Z(.297,.05,.625,.016,.060,"messing",e=20,f=.004); kugel(.262,.05,.655,.015,S["messing"]); kugel(.297,.05,.655,.015,S["messing"]); lamp(.28,.672,.03,(.4,.9,1.))
# Unterdeck
[Z(-.265+k*.030,.055,.522,.0105,.040,m,e=16) for k,m in enumerate(("rot","rot","blau","blau"))]; lamp(-.22,.570,.03)
K(-.095,.055,.518,.060,.040,.022,"lack",.004); [Z(-.115+k*.020,.034,.508,.008,.010,"gummi","Y",14) for k in range(3)]; Z(-.060,.055,.524,.003,.045,"metall","X",8); K(-.020,.055,.515,.035,.04,.024,"holz",.002); lamp(-.06,.572,.04); figur(.010,.503,"gruen",.028)
[(K(.060,.07,.512+q*.026,.044,.04,.004,"metall",0),K(.060,.07,.517+q*.026,.042,.038,.006,"weiss",.002),K(.115,.07,.512+q*.026,.044,.04,.004,"metall",0),K(.115,.07,.517+q*.026,.042,.038,.006,"weiss",.002)) for q in range(3)]; lamp(.088,.573,.03)
[K(.180+k*.026,.06,.512,.022,.03,.020,m,.002) for k,m in enumerate(("holz","zweit","holz"))]; K(.19,.06,.532,.022,.03,.018,"holz",.002); lamp(.21,.570,.03)
# Kartenraum im Bug mit Globus
boden(.300,.405,.694); rueck(.302,.380,.697,.800,"gruen"); Z(.345,.04,.706,.022,.018,"metall",e=28); kugel(.345,.04,.728,.0185,S["blau"]); figur(.318,.697,"gruen",.030); lamp(.345,.785,.06); K(.309,.07,.715,.008,.03,.030,"zweit",.001); K(.3135,.07,.720,.001,.02,.014,"licht",0)
# Aufbau: Bruecke und Lager
boden(-.27,.02,.712); wand(-.125,.668,.710); rueck(-.268,.018,.668,.764,"wand"); lamp(-.20,.756); lamp(-.05,.756); K(-.19,.06,.722,.08,.03,.012,"holz",.002); figur(-.215,.715); figur(-.165,.715,"blau"); [K(-.06+k*.024,.07,.728,.020,.03,.026,"zweit",.002) for k in range(3)]; figur(.005,.715,"rot"); lamp(-.20,.704,.02); lamp(-.05,.704,.02)
# Kamera von der Seite, schneidet bei y=0 auf
k=kamera((.01,-3,.545),(.01,0,.545),ortho=1.20); k.data.clip_start=3.0; k.data.clip_end=9
licht("AREA",(.4,-1.4,1.8),(0,0,.6),22,(1,.88,.7),1.0); licht("AREA",(-1.2,-1.6,.6),(0,0,.6),9,(.7,.82,1),1.4); s.world.node_tree.nodes["Background"].inputs[0].default_value=(.10,.10,.10,1); speichern("aufriss"+("_v" if Q else ""))
