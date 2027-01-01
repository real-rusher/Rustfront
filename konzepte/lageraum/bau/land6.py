"""Das Land vor dem Bugfenster, in drei Lagen: fern (Tafelberge, Ruinenstadt), A und B (Wracks, Masten, Anlagen).
   Je Lage werden Grundfarbe, Abendlicht, Mittagslicht, Umgebungslicht, Entfernung und Lichter einzeln gerechnet, der Browser mischt daraus jede Tageszeit.
   1 Einheit = 100 m, Auge in 62 m Hoehe, Blick nach +Y. Aufruf: land6.py fern|<motiv> [v]"""
import sys,math,random,time; sys.path.insert(0,"/home/claude/konzept/l5"); import mw6; from mw6 import *; import mech6a as MA, mech6b as MB; import numpy as np
from gestell6 import GESTELL
import schau6
WAS=sys.argv[1]; V_=len(sys.argv)>2; RAUS="/home/claude/konzept/l5/roh/"; AUGE=.62; WEIT=6.5; DICHT=256          # DICHT: Bildpunkte je 100 m
# Motiv: Breite, Hoehe ueber und unter dem Fusspunkt
MOTIV=dict(koloss=(2.5,1.42,.24),krabbe=(2.5,1.25,.24),bulle=(2.7,1.20,.24),kopf=(2.3,1.15,.24),raff=(2.1,1.45,.20),stadt=(2.0,1.75,.20),block=(1.5,1.15,.18),bunker=(1.8,.80,.20),mast=(.75,.64,.08),mastk=(.95,.50,.08),bahn=(3.0,.85,.16),panzer=(1.5,.20,.16),rohr=(3.0,.34,.12),radar=(1.7,1.35,.20),kran=(1.9,1.45,.16))
mw6.anfang(); s=bpy.context.scene; s.render.film_transparent=True; s.render.image_settings.file_format="OPEN_EXR"; s.render.image_settings.color_depth="16"; s.render.image_settings.color_mode="RGBA"; s.cycles.use_denoising=False; s.cycles.use_adaptive_sampling=False; s.view_settings.view_transform="Raw"
if WAS=="fern": B,H=(2560,256) if not V_ else (1280,128); TX=(-1,1); TY=(-.035,.165)
else: mb,mh,mt=MOTIV[WAS]; f=DICHT if not V_ else DICHT//2; B,H=round(mb*f),round((mh+mt)*f); TX=(-mb/2/WEIT,mb/2/WEIT); TY=((-AUGE-mt)/WEIT,(mh-AUGE)/WEIT)
s.render.resolution_x,s.render.resolution_y=B,H
rs=np.random.default_rng(7)
def rausch(x,y,sa=0):
    def h(i,j): v=np.sin(i*127.1+j*311.7+sa*74.7)*43758.5453; return v-np.floor(v)
    i,j=np.floor(x),np.floor(y); f,g=x-i,y-j; f=f*f*(3-2*f); g=g*g*(3-2*g); return (h(i,j)*(1-f)+h(i+1,j)*f)*(1-g)+(h(i,j+1)*(1-f)+h(i+1,j+1)*f)*g
def fbm(x,y,o=5,sa=0): return sum(rausch(x*2.03**k+k*9.1,y*2.03**k-k*5.3,sa)*.5**(k+1) for k in range(o))
# Stoffe: Farbe (linear), Lichtermaske
FA=dict(lack=(.30,.135,.055),zweit=(.085,.070,.060),metall=(.13,.115,.10),blank=(.26,.24,.21),dunkel=(.035,.030,.027),gummi=(.03,.028,.026),messing=(.22,.13,.05),holz=(.16,.095,.05),licht=(.05,.04,.03),glut=(.05,.02,.01),energie=(.05,.06,.06),warn=(.30,.17,.03),glas=(.02,.03,.03),stoffbahn=(.3,.1,.05),haut=(.3,.2,.1),sand=(.40,.215,.105),fels=(.36,.175,.090),beton=(.235,.190,.150),mauer=(.27,.225,.180),rost=(.27,.105,.040),blech=(.42,.36,.29),asche=(.10,.075,.060))
for k in FA:
    if k not in S: S[k]=bpy.data.materials.new(k)
TOT=True
def stoff(m,art):
    """Materialien fuer einen Durchgang umschalten."""
    m.use_nodes=True; t=m.node_tree; t.nodes.clear(); o=t.nodes.new("ShaderNodeOutputMaterial"); k=t.nodes.new; l=t.links.new; n=m.name.split(".")[0]; f=FA.get(n,(.3,.2,.1))
    if n=="unten": h_=k("ShaderNodeHoldout"); l(h_.outputs[0],o.inputs[0]); return
    def rech(op,a,b=0): q=k("ShaderNodeMath"); q.operation=op; [l(v,q.inputs[i]) if hasattr(v,"links") else setattr(q.inputs[i],"default_value",v) for i,v in enumerate((a,b))]; return q.outputs[0]
    g=k("ShaderNodeNewGeometry"); al=None
    if n=="sand":                                                # Huegel laufen am Rand aus, damit der Boden des Browsers anschliesst
        at=k("ShaderNodeAttribute"); at.attribute_name="rand"; al=at.outputs["Fac"]
    if art in("farbe","tiefe"):
        e=k("ShaderNodeEmission")
        if art=="farbe":
            tx=k("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value={"beton":9,"mauer":9,"fels":3,"sand":14,"blech":5}.get(n,30); tx.inputs["Detail"].default_value=6; l(g.outputs["Position"],tx.inputs["Vector"]); r=k("ShaderNodeMix"); r.data_type="RGBA"; r.inputs[6].default_value=(*[c*.55 for c in f],1); r.inputs[7].default_value=(*[min(1,c*1.45) for c in f],1); l(rech("MULTIPLY",rech("SUBTRACT",tx.outputs[0],.28),2.2),r.inputs[0]); c=r.outputs[2]; sx=k("ShaderNodeSeparateXYZ"); l(g.outputs["Position"],sx.inputs[0])
            if n=="fels": w=rech("SINE",rech("ADD",rech("MULTIPLY",sx.outputs[2],9.5),rech("MULTIPLY",tx.outputs[0],5))); q=k("ShaderNodeMix"); q.data_type="RGBA"; l(rech("MULTIPLY",rech("ADD",w,1),.34),q.inputs[0]); l(c,q.inputs[6]); q.inputs[7].default_value=(.50,.30,.17,1); c=q.outputs[2]
            if n in("lack","zweit","metall","blank","blech"): q=k("ShaderNodeMix"); q.data_type="RGBA"; l(rech("GREATER_THAN",tx.outputs[0],.52),q.inputs[0]); l(c,q.inputs[6]); q.inputs[7].default_value=(.24,.10,.042,1); c=q.outputs[2]
            if n=="beton": a=rech("MULTIPLY",rech("LESS_THAN",rech("FRACT",rech("MULTIPLY",rech("ADD",sx.outputs[0],sx.outputs[1]),22)),.50),rech("LESS_THAN",rech("FRACT",rech("MULTIPLY",sx.outputs[2],26)),.52)); q=k("ShaderNodeMix"); q.data_type="RGBA"; l(a,q.inputs[0]); l(c,q.inputs[6]); q.inputs[7].default_value=(.045,.036,.032,1); c=q.outputs[2]
            l(c,e.inputs[0])
        else:
            cd=k("ShaderNodeCameraData"); cb=k("ShaderNodeCombineColor"); l(rech("DIVIDE",rech("LOGARITHM",cd.outputs["View Z Depth"],2.0),8.0),cb.inputs[0])      # log2(Entfernung in 100 m) / 8
            if n=="beton":
                sx=k("ShaderNodeSeparateXYZ"); l(g.outputs["Position"],sx.inputs[0]); u=rech("MULTIPLY",rech("ADD",sx.outputs[0],sx.outputs[1]),22); z=rech("MULTIPLY",sx.outputs[2],26); a=rech("MULTIPLY",rech("LESS_THAN",rech("FRACT",u),.50),rech("LESS_THAN",rech("FRACT",z),.52)); wn=k("ShaderNodeTexWhiteNoise"); wn.noise_dimensions="2D"; cx=k("ShaderNodeCombineXYZ"); l(rech("FLOOR",u),cx.inputs[0]); l(rech("FLOOR",z),cx.inputs[1]); l(cx.outputs[0],wn.inputs["Vector"]); l(rech("MULTIPLY",a,rech("GREATER_THAN",wn.outputs[0],.972 if WAS=="fern" else .955)),cb.inputs[1])
            elif TOT: cb.inputs[1].default_value=0
            else: cb.inputs[1].default_value={"licht":1,"glut":.8,"energie":.5}.get(n,0)
            cb.inputs[2].default_value=1 if n in("sand","fels") else 0
            l(cb.outputs[0],e.inputs[0])
        sh=e.outputs[0]
    else: d=k("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value=(1,1,1,1); sh=d.outputs[0]
    if al is not None: tr=k("ShaderNodeBsdfTransparent"); mx=k("ShaderNodeMixShader"); l(al,mx.inputs[0]); l(tr.outputs[0],mx.inputs[1]); l(sh,mx.inputs[2]); sh=mx.outputs[0]
    l(sh,o.inputs[0])
def gitter(x0,x1,y0,y1,nx,ny,f,mat,rand=None):
    X,Y=np.meshgrid(np.linspace(x0,x1,nx),np.linspace(y0,y1,ny)); Z_=f(X,Y); me=bpy.data.meshes.new("G"); me.from_pydata(np.stack([X,Y,Z_],-1).reshape(-1,3).tolist(),[],[(j*nx+i,j*nx+i+1,(j+1)*nx+i+1,(j+1)*nx+i) for j in range(ny-1) for i in range(nx-1)]); me.polygons.foreach_set("use_smooth",[True]*len(me.polygons)); o=bpy.data.objects.new("G",me); bpy.context.scene.collection.objects.link(o); me.materials.append(S[mat])
    if rand is not None: a=me.attributes.new("rand","FLOAT","POINT"); a.data.foreach_set("value",rand(X,Y,Z_).ravel().astype(np.float32))
    return o
def huegel(x,y,r,h,sa=0,mat="sand",n=70,f=1.0):
    """Sandhuegel um ein Wrack; der Rand blendet aus."""
    q=lambda X,Y: np.hypot((X-x)/r,(Y-y)/(r*.55*f)); return gitter(x-r,x+r,y-r*.55*f,y+r*.55*f,n,n//2,lambda X,Y: h*np.clip(1-q(X,Y)**2,0,1)**1.3*(.75+.6*fbm(X*9/r,Y*9/r,4,sa))-.004,mat,lambda X,Y,Z: np.clip((1-q(X,Y)-.05+.25*(fbm(X*14/r,Y*14/r,4,sa+3)-.5))*2.6,0,1))
def ruine(x,y,b,t,h,n=6,sa=0,mat="beton"):
    """Haus mit abgebrochener Krone: ein Raster aus Pfeilern, jeder anders hoch."""
    r=random.Random(sa); bx,by=b/n,t/max(2,n//2); 
    for i in range(n):
        for j in range(max(2,n//2)):
            k=.5+.5*math.sin(i*1.3+sa)+.35*r.random(); z=h*(.55+.45*min(1,k*.75)) if r.random()>.10 else h*.3*r.random(); K(x-b/2+(i+.5)*bx,y-t/2+(j+.5)*by,z/2,bx*1.002,by*1.002,z,mat,0)
            if r.random()<.20: stab((x-b/2+(i+.5)*bx,y-t/2+(j+.5)*by,z),(x-b/2+(i+.5)*bx+r.uniform(-.01,.01),y,z+r.uniform(.02,.07)),.0016,"metall",5)
def mast(x,y,h,w=0):
    """Gittermast fuer Strom."""
    f=lambda z: h*.10*(1-z/h*.82)
    for a in range(4):
        sx,sy=((1,1),(-1,1),(-1,-1),(1,-1))[a]; tx,ty=((-1,1),(-1,-1),(1,-1),(1,1))[a]; stab((x+sx*f(0),y+sy*f(0),0),(x+sx*f(h),y+sy*f(h),h),h*.006,"metall",5)
        for k in range(7): z0,z1=h*k/7,h*(k+1)/7; stab((x+sx*f(z0),y+sy*f(z0),z0),(x+tx*f(z1),y+ty*f(z1),z1),h*.0035,"metall",4)
    for z,l in((.74,.26),(.90,.20)): [stab((x-h*l,y,h*z),(x+h*l,y,h*z),h*.006,"metall",4)]; [stab((x+q*h*l,y,h*z),(x,y,h*(z+.07)),h*.0035,"metall",4) for q in(-1,1)]
def seile(p,q,h,n=10):
    for dx,z in((-.26,.74),(.26,.74),(-.20,.90),(.20,.90)):
        a,b=Vector((p[0]+dx*h,p[1],h*z)),Vector((q[0]+dx*h,q[1],h*z)); l=[a.lerp(b,k/n)-Vector((0,0,h*.22*math.sin(math.pi*k/n))) for k in range(n+1)]; zug(l,h*.0020,"gummi",3)
def wrack(was,x,y,gr,dreh,kipp,roll,tief,ohne=()):
    """Toter Mech aus den Teilen des Spielers, halb im Sand."""
    T=Matrix.Translation((x,y,-tief))@Matrix.Rotation(dreh,4,"Z")@Matrix.Rotation(kipp,4,"Y")@Matrix.Rotation(roll,4,"X")@Matrix.Scale(gr,4); unter(lambda: schau6.mech(*was),T)
def rohrleitung(p,r): zug(p,r,"rost",10); [Z(q[0],q[1],q[2]/2,r*.5,q[2],"metall",e=6,f=0) for q in p]
def tank(x,y,r,h): Z(x,y,h/2,r,h,"rost",e=26,f=.002); [Z(x,y,h*q,r*1.02,h*.03,"metall",e=26,f=0) for q in(.33,.66,.97)]; stab((x+r,y-r*.2,0),(x+r*.2,y-r,h),h*.01,"metall",4)
def raffinerie(x,y,k=1.0):
    [tank(x+dx*k,y+dy*k,r*k,h*k) for dx,dy,r,h in((-.34,.05,.10,.16),(-.12,.12,.10,.16),(.10,.02,.085,.20),(.34,.10,.12,.12))]
    for dx,h in((-.22,.62),(.0,.78),(.22,.50)): schlot_(x+dx*k,y+.2*k,h*k,.020*k)
    for z in(.08,.14,.22): rohrleitung([(x+(-.45+q*.15)*k,y-.06*k,z*k) for q in range(7)],.009*k)
    [stab((x+q*.13*k,y+.1*k,0),(x+q*.13*k,y+.1*k,.34*k),.006*k,"metall",5) for q in range(-3,4)]; [stab((x-.40*k,y+.1*k,z*k),(x+.40*k,y+.1*k,z*k),.005*k,"metall",5) for z in(.17,.34)]
def schlot_(x,y,h,r): Z(x,y,h/2,r,h,"beton",e=18,f=0); [Z(x,y,h*q,r*1.12,h*.02,"rost",e=18,f=0) for q in(.5,.8,.97)]
random.seed(9)
P=lambda az,y: az*y
if WAS=="fern":
    def berge(X,Y):
        a=X/Y; f=fbm(a*3.1+5,Y*.018,5,1); t=np.clip((f-.47)*9,0,1); t2=np.clip((fbm(a*6.3+2,Y*.04,5,4)-.50)*10,0,1); riss=fbm(a*46,Y*.25,4,2); h=(t*4.6+t2*2.2)*(1-.30*riss)*np.clip((Y-44)/16,0,1); return h+fbm(a*20,Y*.2,4,8)*.5-.3
    gitter(-112,112,42,104,900,120,berge,"fels")
    def dach(X,Y): a=X/Y; return 1.7*np.clip((fbm(a*9+1,Y*.10,5,12)-.52)*8,0,1)*(1-.3*fbm(a*60,Y*.4,3,5))*np.exp(-((a-.60)/.20)**2)+1.4*np.clip((fbm(a*9+4,Y*.1,5,13)-.50)*8,0,1)*np.exp(-((a+.62)/.16)**2)-.15
    gitter(-34,34,24,36,700,70,dach,"fels")
    r=random.Random(5)
    for c,w,hm,n in((-.34,.15,3.2,46),(.30,.17,3.8,60),(.0,.10,2.2,18)):
        for k in range(n):
            y=r.uniform(36,43); a=r.gauss(c,w*.5); h=max(.35,r.gauss(1,.45)*hm*math.exp(-((a-c)/w)**2)*(.5 if k%3 else 1)); b=r.uniform(.45,1.1); ruine(a*y,y,b,b*.8,h,r.choice((3,4,5,6)),k*7+int(c*100))
    for a,h in((-.305,6.2),(.345,5.4)):                            # zwei Tuerme, die alles ueberragen
        y=39; x=a*y; [stab((x+q*.55,y,0),(x+q*.12,y,h),.085,"metall",6) for q in(-1,1)]; [stab((x-.5+.07*k,y,h*k/9),(x+.5-.07*k,y,h*(k+1)/9),.045,"metall",5) for k in range(9)]; [stab((x+.5-.07*k,y,h*k/9),(x-.5+.07*k,y,h*(k+1)/9),.045,"metall",5) for k in range(9)]; Z(x,y,h*.72,.72,.22,"rost",e=24,f=0); Z(x,y,h*.92,.42,.16,"rost",e=24,f=0); stab((x,y,h),(x+.2,y,h+1.3),.05,"metall",6)
    # Abgestuerzter Ring weit hinten
    y=58; ring((P(.20,y),y,1.2),7.0,.42,S["metall"],dreh=(1.42,.35,.25),ecken=90,flach=1.6); [stab((P(.20,y)+7*math.cos(q),y,1.2+7*math.sin(q)*.98),(P(.20,y)+6.0*math.cos(q),y,1.2+6.0*math.sin(q)*.98),.20,"rost",6) for q in [k*.22 for k in range(15)]]
def leiche(x,y,d,k=1.0):
    """Ausgebrannter Panzer, halb zugeweht."""
    K(x,y,.018*k,.085*k,.045*k,.022*k,"lack",.004,(0,.10,d)); K(x,y,.036*k,.040*k,.032*k,.018*k,"zweit",.003,(0,.10,d+.5)); stab((x,y,.038*k),(x+.07*k*math.cos(d+.5),y+.07*k*math.sin(d+.5),.046*k),.003*k,"metall",6); huegel(x,y-.02,.12*k,.016*k,int(y*90+x*50),"sand",26)
def igel(x,y,k=1.0): stab((x-.02*k,y,-.01),(x+.02*k,y,.05*k),.0035*k,"metall",5); stab((x+.02*k,y-.02,-.01),(x-.02*k,y+.02,.05*k),.0035*k,"metall",5); stab((x,y+.02,-.01),(x+.004,y-.02,.05*k),.0035*k,"metall",5)
W=WEIT; r=random.Random(3)
if WAS=="koloss": huegel(0,W-.12,1.2,.20,1); wrack((0,2,1,3,1,1),0,W,1.08,-1.95,.26,-.14,.20); huegel(-.30,W-.48,.62,.11,2); huegel(.55,W-.35,.45,.07,5); leiche(-.85,W-.30,.5); leiche(.95,W-.25,2.4); stab((.62,W-.3,.02),(.80,W-.2,.26),.018,"metall",8)
elif WAS=="krabbe": huegel(0,W-.1,1.2,.15,4); wrack((2,1,3,5,2,3),-.05,W,1.18,-.9,.20,.26,.08); huegel(.35,W-.45,.6,.10,5); huegel(-.55,W-.42,.5,.07,6); leiche(.92,W-.35,1.1)
elif WAS=="bulle": wrack((3,3,6,0,4,0),-.25,W+.1,1.15,-2.2,1.18,.10,-.18); huegel(-.1,W-.16,1.25,.20,8); huegel(.55,W-.42,.6,.12,9); huegel(-.75,W-.4,.5,.09,10); leiche(.95,W-.3,.2)
elif WAS=="kopf":
    T=Matrix.Translation((-.28,W,.16))@Matrix.Rotation(-1.05,4,"Z")@Matrix.Rotation(-.30,4,"Y")@Matrix.Rotation(.26,4,"X")@Matrix.Scale(5.2,4); unter(MB.h2,T)
    T=Matrix.Translation((.62,W+.05,-.10))@Matrix.Rotation(-1.75,4,"Z")@Matrix.Rotation(-2.45,4,"Y")@Matrix.Scale(2.7,4); unter(MB.a3,T)
    huegel(0,W-.12,1.1,.17,11); huegel(-.45,W-.46,.5,.10,12); huegel(.62,W-.36,.45,.10,13)
elif WAS=="raff": huegel(0,W+.05,1.04,.045,3); raffinerie(0,W,1.72); huegel(.5,W-.5,.5,.05,14); leiche(-.7,W-.55,1.0); stab((.72,W-.2,0),(.90,W-.3,.42),.020,"rost",8)
elif WAS=="stadt": ruine(-.42,W+.1,.62,.42,1.30,6,11); ruine(.32,W+.25,.50,.45,1.72,5,12); ruine(.72,W-.05,.40,.35,.72,4,13); ruine(-.05,W-.28,.42,.25,.40,5,17); huegel(0,W-.3,.98,.10,7); huegel(-.5,W-.5,.45,.05,15); stab((.05,W,.0),(.30,W+.05,1.05),.012,"metall",5)
elif WAS=="block": T=Matrix.Translation((0,W,-.05))@Matrix.Rotation(.20,4,"Y")@Matrix.Translation((0,-W,0)); unter(lambda: ruine(0,W,.62,.34,1.12,6,21),T); K(-.45,W-.25,.07,.42,.22,.14,"beton",.01,(.1,.25,.3)); huegel(.0,W-.2,.74,.12,16)
elif WAS=="bunker": K(0,W,.16,1.15,.5,.32,"mauer",.03); K(0,W-.12,.36,.72,.34,.13,"mauer",.02); [K(-.40+k*.16,W-.26,.20,.09,.03,.05,"dunkel",0) for k in range(6)]; huegel(0,W-.18,.89,.13,8); Z(.12,W,.47,.16,.09,"metall",e=22); K(.12,W,.53,.24,.22,.10,"lack",.02); [stab((.12+q,W,.54),(.62+q,W-.45,.64),.018,"metall",10) for q in(-.04,.04)]; [igel(-.8+k*.12,W-.62+.05*math.sin(k*2)) for k in range(14)]
elif WAS=="mast": mast(0,W,.62); huegel(0,W-.04,.2,.02,2)
elif WAS=="mastk": T=Matrix.Translation((-.25,W,0))@Matrix.Rotation(.95,4,"Y")@Matrix.Translation((0,-W,0)); unter(lambda: mast(0,W,.62),T); huegel(-.1,W-.05,.42,.05,3)
elif WAS=="bahn":
    for k in range(9):
        x=-1.36+k*.34; 
        if k==5: continue
        K(x,W,.20,.07,.16,.40,"mauer",.006); K(x,W,.40,.13,.24,.04,"mauer",.004)
    K(-.72,W,.44,1.42,.20,.05,"mauer",.004); K(1.02,W,.44,.84,.20,.05,"mauer",.004); K(.22,W-.02,.30,.52,.19,.05,"mauer",.004,(.05,.62,0)); [stab((-1.44,W+q,.475),(-.02,W+q,.475),.006,"metall",4) for q in(-.05,.05)]
    for k in range(4): K(-1.18+k*.285,W,.545,.265,.12,.13,"lack" if k%2 else "rost",.010); K(-1.18+k*.285,W,.615,.24,.10,.02,"zweit",.004)
    K(-.02,W-.02,.50,.28,.12,.13,"lack",.010,(.05,.42,0)); K(.24,W-.10,.10,.28,.12,.13,"rost",.010,(.3,.9,.3)); [huegel(-1.2+k*.5,W-.1,.34,.05+.03*math.sin(k),k+30) for k in range(6)]
elif WAS=="panzer":
    for k in range(7): x=-.62+k*.2+r.uniform(-.05,.05); leiche(x,W+r.uniform(-.45,.35),r.uniform(0,6.2),r.uniform(1.0,1.35))
    [igel(-.66+k*.11,W-.55+.05*math.sin(k*1.7),1.1) for k in range(13)]
elif WAS=="rohr": rohrleitung([(-1.45,W,.14),(-.9,W-.02,.15),(-.3,W+.03,.15),(.12,W,.15)],.055); rohrleitung([(.42,W-.05,.06),(.85,W,.15),(1.45,W+.05,.15)],.055); stab((.145,W,.15),(.175,W,.15),.064,"metall",14); [huegel(-1.2+k*.6,W-.06,.34,.06,k+40) for k in range(5)]
elif WAS=="radar":
    T=Matrix.Translation((-.05,W,.50))@Matrix.Rotation(-1.9,4,"Z")@Matrix.Rotation(.95,4,"Y"); n=28
    def schuessel():
        me=bpy.data.meshes.new("S"); V=[(0,0,0)]+[(R_*math.cos(a*2*PI/n),R_*math.sin(a*2*PI/n),.62*R_*R_) for R_ in(.18,.36,.54,.72) for a in range(n)]; F=[(0,1+a,1+(a+1)%n) for a in range(n)]+[(1+k*n+a,1+(k+1)*n+a,1+(k+1)*n+(a+1)%n,1+k*n+(a+1)%n) for k in range(3) for a in range(n) if not(k==2 and a in(3,4,5,11,19,20)) and not(k==1 and a in(4,19))]; me.from_pydata(V,[],F); me.materials.append(S["blech"]); o=bpy.data.objects.new("S",me); bpy.context.scene.collection.objects.link(o); setz(o) if "setz" in globals() else None
        for a in range(0,n,2): q=a*2*PI/n; [stab((R0*math.cos(q),R0*math.sin(q),.62*R0*R0-.03),(R1*math.cos(q),R1*math.sin(q),.62*R1*R1-.03),.008,"rost",4) for R0,R1 in((.02,.36),(.36,.72))]
        [stab((.66*math.cos(q),.66*math.sin(q),.27),(0,0,.62),.010,"metall",5) for q in(.3,2.4,4.5)]; Z(0,0,.64,.05,.10,"rost",e=14)
    unter(schuessel,T); [stab((q*.30,W+.15,0),(-.02,W,.46),.028,"metall",6) for q in(-1,1)]; stab((0,W-.35,0),(-.02,W,.46),.028,"metall",6); K(.55,W-.05,.10,.40,.26,.20,"mauer",.01); huegel(0,W-.1,.84,.11,18); huegel(.4,W-.4,.4,.06,19)
elif WAS=="kran":
    for x in(-.34,.34):
        for y in(-.12,.12): stab((x*1.25,W+y*1.3,0),(x,W+y,.78),.030,"lack",4)
        stab((x*1.14,W-.14,.36),(x*1.14,W+.14,.36),.016,"lack",4); [stab((x*1.25,W+q*.15,0),(x,W-q*.12,.78),.010,"metall",4) for q in(-1,1)]
    [stab((-.40,W+q,.80),(.40,W+q,.80),.030,"lack",4) for q in(-.12,.12)]; [stab((-.92,W+q,.92),(.52,W+q,.92),.016,"lack",4) for q in(-.06,.06)]; [stab((-.92,W+q,1.04),(.52,W+q,1.04),.016,"lack",4) for q in(-.06,.06)]; [(stab((-.92+k*.12,W-.06,.92),(-.86+k*.12,W-.06,1.04),.008,"metall",4),stab((-.86+k*.12,W-.06,1.04),(-.80+k*.12,W-.06,.92),.008,"metall",4)) for k in range(12)]
    stab((.16,W,1.04),(.10,W,1.40),.026,"lack",4); stab((.10,W,1.38),(-.88,W,1.05),.007,"gummi",4); stab((.10,W,1.38),(.50,W,1.05),.007,"gummi",4); K(.34,W,.98,.22,.20,.16,"zweit",.01); stab((-.66,W,.92),(-.66,W,.30),.005,"gummi",4); K(-.66,W,.24,.30,.13,.13,"rost",.008,(0,.12,.1)); [K(-.62+k*.30,W-.38+.06*math.sin(k*2),.065,.28,.12,.13,("rost","lack","zweit")[k%3],.006,(0,.03*k,.3*math.sin(k))) for k in range(5)]; huegel(0,W-.25,.95,.07,20)
if WAS!="fern":                                                        # was unter dem Boden liegt, verschwindet
    hm=bpy.data.materials.new("unten"); bpy.ops.mesh.primitive_plane_add(size=60,location=(0,W,-.002)); bpy.context.object.data.materials.append(hm)
else: hm=bpy.data.materials.new("unten"); bpy.ops.mesh.primitive_plane_add(size=600,location=(0,0,-.02)); bpy.context.object.data.materials.append(hm)
# Kamera: geradliniges Bild, Tangens -1..1 und -.176.. .105
c=bpy.data.cameras.new("K"); k=bpy.data.objects.new("K",c); bpy.context.scene.collection.objects.link(k); k.location=(0,0,AUGE); k.rotation_euler=(PI/2,0,0); c.sensor_fit="HORIZONTAL"; c.sensor_width=36; c.lens=36/(TX[1]-TX[0]); c.shift_y=(TY[0]+TY[1])/2/(TX[1]-TX[0]); c.clip_end=400; c.clip_start=.5; s.camera=k
w=bpy.data.worlds.new("W"); w.use_nodes=True; s.world=w; hg=w.node_tree.nodes["Background"]; sonne=bpy.data.lights.new("S","SUN"); so=bpy.data.objects.new("S",sonne); bpy.context.scene.collection.objects.link(so); print("gebaut",len(bpy.data.objects),flush=True)
ERG={}; import os
def gang(n,art,spp,welt,sn,rich=(0,-1,-1),win=.01):
    for m in bpy.data.materials: stoff(m,art)
    hg.inputs[0].default_value=(1,1,1,1); hg.inputs[1].default_value=welt; sonne.energy=sn; sonne.angle=win; so.rotation_euler=Vector(rich).to_track_quat("-Z","Y").to_euler(); s.cycles.samples=spp if not V_ else max(4,spp//3); s.cycles.max_bounces=0 if art!="licht" else 1; s.cycles.transparent_max_bounces=8; s.cycles.diffuse_bounces=0 if sn else 1
    p=RAUS+"land.exr" if n=="" else RAUS+"land_%s.exr"%n; s.render.filepath=p; t=time.time(); bpy.ops.render.render(write_still=True); im=bpy.data.images.load(p); a=np.empty(im.size[0]*im.size[1]*4,np.float32); im.pixels.foreach_get(a); ERG[n]=a.reshape(im.size[1],im.size[0],4)[::-1]; bpy.data.images.remove(im); os.remove(p); print(n,round(time.time()-t),"s",flush=True)
gang("farbe","farbe",16,0,0); gang("tiefe","tiefe",16,0,0); gang("abend","licht",24,0,3.14159,(.88,.24,-.36) if WAS!="fern" else (.86,.10,-.26),.02); gang("mittag","licht",20,0,3.14159,(.35,.45,-1),.02); gang("um","licht",40,1,0)
np.savez_compressed(RAUS+"land_%s.npz"%WAS,**{k:v.astype(np.float16) for k,v in ERG.items()}); print("fertig",WAS)
