"""Der Wandler: ein Schiffsrumpf auf Beinen, so gross wie ein Kirchturm. Aus Bauteilen, die der Spieler tauscht.
   Vorne +X, oben +Z, Hoehe etwa 1. Dazu die Fahrzeuge und eine Zinnfigur, alle ohne Plaettchen."""
import sys, json, struct, random, math
sys.path.insert(0,"/home/claude/konzept/l5"); from bau import *; from teile import _rev; import numpy as np
from mathutils.bvhtree import BVHTree
neu(100,100,1)
STOFF={"lack":0,"metall":1,"gummi":2,"zweit":3,"dunkel":4,"licht":5,"holz":6,"stoffbahn":7,"messing":9,"glas":10,"haut":11,"glut":12}
S={k:bpy.data.materials.new(k) for k in STOFF}
def K(x,y,z,a,b,c,m="lack",f=.004,d=(0,0,0),seg=2): return kasten(x,y,z,a,b,c,S[m],f,d,seg)
def Z(x,y,z,r,l,m="metall",a="Z",e=18,f=.002): return rohr(x,y,z,r,l,S[m],a,e,f)
def huelle_(p,m="lack",f=.004,seg=2):
    bm=bmesh.new(); [bm.verts.new(q) for q in p]; bmesh.ops.convex_hull(bm,input=bm.verts); me=bpy.data.meshes.new("K"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("K",me); bpy.context.scene.collection.objects.link(o); me.materials.append(S[m]); me.polygons.foreach_set("use_smooth",[True]*len(me.polygons))
    if f: q=o.modifiers.new("F","BEVEL"); q.width=f; q.segments=seg; q.limit_method="ANGLE"; q.angle_limit=math.radians(25)
    o.modifiers.new("N","WEIGHTED_NORMAL"); return o
def quader(x0,x1,b0,b1,z0,z1,m="lack",f=.004,xo0=None,xo1=None,y=0):
    xo0=x0 if xo0 is None else xo0; xo1=x1 if xo1 is None else xo1
    return huelle_([(x0,y-b0,z0),(x0,y+b0,z0),(x1,y-b0,z0),(x1,y+b0,z0),(xo0,y-b1,z1),(xo0,y+b1,z1),(xo1,y-b1,z1),(xo1,y+b1,z1)],m,f)
def N(x,y,z,r=.0035,d=(PI/2,0,0),m="metall"): return niet((x,y,z),r,S[m],d)
def tau(p,r=.0022,m="metall"): 
    P=[Vector(q) for q in p]
    for a,b in zip(P,P[1:]):
        v=b-a; o=Z(*((a+b)/2),r,v.length,m,e=6,f=0); o.rotation_euler=v.to_track_quat("Z","Y").to_euler()
def fenster(x,y,z,n,dx,s=.0085,h=.016,seite=1): 
    for k in range(n): K(x+k*dx,y,z,s,.004,h,"licht",0); K(x+k*dx,y+seite*.0012,z+h*.62,s*1.5,.006,.003,"metall",0)
# ── Rumpf ──
SPANT=[(-.36,.100,.110,.560,.690),(-.30,.135,.145,.490,.680),(-.18,.160,.172,.445,.668),(-.02,.168,.182,.430,.662),(.14,.160,.170,.436,.668),(.26,.128,.130,.458,.684),(.36,.070,.064,.496,.706),(.415,.018,.014,.545,.722)]
def spant(x):
    for a,b in zip(SPANT,SPANT[1:]):
        if a[0]<=x<=b[0]: t=(x-a[0])/(b[0]-a[0]); t=t*t*(3-2*t) if 0 else t; return [p+(q-p)*t for p,q in zip(a,b)]
    return SPANT[0] if x<SPANT[0][0] else SPANT[-1]
def bord(x,v):
    """Punkt auf der Bordwand: v 0 Kiel bis 1 Deck. Gibt halbe Breite und Hoehe."""
    _,bo,bm,zu,zo=spant(x); z=zu+(zo-zu)*v; q=.16+.84*math.sin(min(1,v*1.55)*PI/2) if v<.645 else 1; b=bm*q if v<.645 else bm+(bo-bm)*((v-.645)/.355)**1.2; return b,z
def rumpf():
    n=40; xs=[-.36+k*(.775)/n for k in range(n+1)]; vv=[k/16 for k in range(17)]; vs=[];fs=[]
    for x in xs:
        for s in (-1,1):
            for v in (vv if s<0 else reversed(vv)): b,z=bord(x,v); vs.append((x,s*b,z))
    m=len(vv)*2
    for i in range(n):
        for j in range(m-1): fs.append((i*m+j,i*m+j+1,(i+1)*m+j+1,(i+1)*m+j))
    fs+=[tuple(range(m)),tuple(n*m+j for j in reversed(range(m)))]
    # links: Kiel..Deck, rechts: Deck..Kiel  -> Deck zu, Kiel zu
    fs=[f for f in fs]; mitte=len(vv)-1
    me=bpy.data.meshes.new("Rumpf"); 
    vs2=[];
    for x in xs:
        for v in reversed(vv): b,z=bord(x,v); vs2.append((x,-b,z))
        for v in vv: b,z=bord(x,v); vs2.append((x,b,z))
    fs=[]; 
    for i in range(n):
        for j in range(m-1): fs.append((i*m+j,(i+1)*m+j,(i+1)*m+j+1,i*m+j+1))
        fs.append((i*m,i*m+m-1,(i+1)*m+m-1,(i+1)*m))
    fs+=[tuple(range(m)),tuple(n*m+j for j in reversed(range(m)))]
    me.from_pydata(vs2,[],fs); bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free(); me.polygons.foreach_set("use_smooth",[True]*len(me.polygons)); o=bpy.data.objects.new("Rumpf",me); bpy.context.scene.collection.objects.link(o); me.materials.append(S["lack"]); e=o.modifiers.new("E","EDGE_SPLIT"); e.split_angle=math.radians(38)
    # Bauchbinde in Zweitfarbe, Scheuerleisten, Nieten, Fensterreihen
    for s in (-1,1):
        for v,b_,h,m in ((.97,.012,.016,"metall"),(.70,.010,.034,"zweit"),(.46,.008,.008,"metall")):
            strang([(x,s*(bord(x,v)[0]+.002),bord(x,v)[1]) for x in [-.355+k*.03 for k in range(25)]+[.40]],h,b_,S[m],.002,breit=(0,0,1))
        for k in range(52): x=-.345+k*.0142; b,z=bord(x,.88); N(x,s*(b+.001),z,.0026,(s*-PI/2,0,0)); 
        for k in range(44): x=-.33+k*.0142; b,z=bord(x,.56); N(x,s*(b+.001),z,.0026,(s*-PI/2,0,0))
        for v,x0,nn in ((.80,-.31,30),(.58,-.28,24)):
            for k in range(nn):
                if (k*7+int(v*10))%5==0: continue
                x=x0+k*.0205; b,z=bord(x,v); K(x,s*(b+.001),z,.0085,.005,.013,"licht" if (k*5+int(v*30))%7 else "dunkel",0)
        # Luken, Rettungskapseln, Anker
        for x in (-.20,-.12,.06,.14): b,z=bord(x,.36); huelle_([(x+a*.020,s*(b+c),z+d*.024) for a in(-1,1) for c in(-.006,.010) for d in(-1,1)],"zweit",.003)
        b,z=bord(.33,.55); Z(.33,s*(b+.006),z,.014,.010,"metall","Y",20); tau([(.33,s*(b+.010),z),(.335,s*(b+.014),z-.07)],.0035); K(.335,s*(b+.014),z-.085,.034,.006,.007,"metall",.002); K(.335,s*(b+.014),z-.074,.007,.007,.028,"metall",.002)
        tau([(x,s*(bord(x,.99)[0]-.004),bord(x,1)[1]+.020) for x in [-.35+k*.05 for k in range(15)]],.0014)
        for k in range(15): x=-.35+k*.05; b,z=bord(x,1); Z(x,s*(b-.004),z+.010,.0013,.022,"metall",e=6,f=0)
    # Heck: Maschinenglut und Auspuff
    for k in range(5): K(-.364,0,.600+k*.016,.006,.150,.007,"glut" if k%2 else "metall",0)
    for y in (-.06,.06): Z(-.385,y,.565,.020,.06,"metall","X",20); Z(-.416,y,.565,.015,.004,"glut","X",20,0)
    # Kiel und Huefttraeger
    K(-.02,0,.425,.50,.030,.030,"metall",.006); K(-.02,0,.445,.20,.300,.045,"metall",.010)
    for y in (-.155,.155): Z(-.02,y,.445,.050,.05,"metall","Y",28,.006); Z(-.02,y*1.17,.445,.028,.012,"messing","Y",20)
    # Deck: Lueftung, Luken, Poller
    for x,y in ((-.30,.06),(-.30,-.06),(.24,.05),(.24,-.05)): z=bord(x,1)[1]; Z(x,y,z+.010,.013,.022,"metall",e=16); Z(x,y,z+.024,.017,.006,"zweit",e=16)
# ── Bug ──
def bug_fenster():
    """Die drei Spitzbogenfenster des Kartenraums: von hier schaut man hinaus."""
    huelle_([(.300,-.092,.690),(.300,.092,.690),(.418,-.040,.712),(.418,.040,.712),(.300,-.080,.830),(.300,.080,.830),(.392,-.036,.812),(.392,.036,.812),(.330,0,.880),(.372,0,.858)],"lack",.006,3)
    for k,y in enumerate((-.026,0,.026)):
        x=.4085-.004*abs(k-1); huelle_([(x-.010,y-.0085,.722),(x-.010,y+.0085,.722),(x+.003,y-.0085,.722),(x+.003,y+.0085,.722),(x-.010,y-.0085,.776),(x-.010,y+.0085,.776),(x-.003,y-.0085,.776),(x-.003,y+.0085,.776),(x-.012,y,.796),(x-.004,y,.796)],"licht",0); 
        for q in (-1,1): K(x+.001,y+q*.0105,.752,.008,.003,.066,"messing",.001,(0,-.10,0))
    for s in (-1,1):
        for k in range(4): K(.318+k*.018,s*(.0905-k*.0095),.755,.008,.006,.040,"licht",0,(0,0,s*-.48))
        tau([(.300,s*.085,.835),(.345,s*.010,.885)],.004,"messing")
    K(.345,0,.690,.150,.170,.012,"zweit",.004); Z(.335,0,.905,.004,.060,"messing",e=8); Z(.335,0,.940,.010,.012,"messing",e=14)
def bug_ramme():
    huelle_([(.300,-.090,.690),(.300,.090,.690),(.405,-.040,.708),(.405,.040,.708),(.300,-.075,.790),(.300,.075,.790),(.375,-.040,.775),(.375,.040,.775)],"lack",.006)
    for k,y in enumerate((-.024,0,.024)): K(.396,y,.750,.010,.014,.026,"licht",0,(0,-.35,0))
    huelle_([(.36,-.085,.500),(.36,.085,.500),(.505,0,.490),(.36,-.075,.690),(.36,.075,.690),(.480,0,.660)],"zweit",.006); 
    for z in (.53,.575,.62): 
        for s in (-1,1): K(.432,s*.038,z,.13,.012,.012,"metall",.003,(0,0,s*-.52))
    for k in range(4): huelle_([(.40+k*.026,-.006,.655-k*.004),(.40+k*.026,.006,.655-k*.004),(.42+k*.026,0,.652-k*.004),(.415+k*.026,0,.700-k*.006)],"metall",0)
def bug_laterne():
    huelle_([(.300,-.090,.690),(.300,.090,.690),(.405,-.045,.710),(.405,.045,.710),(.300,-.070,.770),(.300,.070,.770),(.375,-.045,.758),(.375,.045,.758)],"lack",.006)
    for k,y in enumerate((-.024,0,.024)): K(.396,y,.738,.010,.014,.020,"licht",0,(0,-.35,0))
    for y,z,r in ((-.052,.815,.030),(.052,.815,.030),(0,.840,.042)):
        o=Z(.345,y,z,r,.050,"zweit","X",28,.004); Z(.372,y,z,r*.86,.006,"licht","X",28,0); Z(.374,y,z,r+.002,.006,"messing","X",28,.001); K(.335,y,(z+.76)/2-.01,.016,.016,z-.76,"metall",.003)
        for q in range(-1,2): K(.377,y+q*r*.5,z,.003,.003,r*1.6,"metall",0)
# ── Aufbauten ──
def auf_werft():
    z=.664; quader(-.27,.02,.105,.095,z,.765,"lack",.005); K(-.125,0,.772,.31,.215,.012,"zweit",.003)
    for s in (-1,1): fenster(-.25,s*.102,.735,12,.022,seite=s); fenster(-.25,s*.104,.700,12,.022,seite=s)
    for x,y,h,r in ((-.225,.045,.30,.034),(-.150,.050,.245,.028),(-.215,-.045,.22,.026)):
        Z(x,y,.775+h/2,r,h,"lack",e=28,f=.003); Z(x,y,.775+h-.030,r*1.04,.030,"zweit",e=28,f=.002); Z(x,y,.775+h+.002,r*1.10,.010,"metall",e=28,f=.002); Z(x,y,.775+h+.004,r*.8,.010,"glut",e=24,f=0); Z(x,y,.79,r*1.25,.03,"metall",e=28)
        for q in range(4): Z(x,y,.82+q*h*.20,r*1.03,.004,"metall",e=28,f=0)
        tau([(x+r*1.1,y,.78),(x+r*1.1,y,.775+h*.9)],.002)
    # Kran
    Z(-.02,-.045,.80,.026,.08,"metall",e=24); K(-.02,-.045,.850,.050,.046,.040,"zweit",.005); K(.002,-.045,.852,.006,.036,.018,"licht",0)
    for s in (-1,1):
        tau([(-.02,-.045+s*.014,.868),(.255,-.045+s*.004,1.015)],.0036,"zweit"); tau([(-.02,-.045+s*.014,.892),(.255,-.045+s*.004,1.020)],.0026,"zweit")
        for k in range(9): t=k/9; tau([(-.02+.275*t,-.045+s*(.014-.010*t),.868+.147*t),(-.02+.275*(t+.055),-.045+s*(.014-.010*t),.892+.128*(t+.055))],.0016)
    tau([(-.045,-.045,.94),(.245,-.045,1.018)],.0014); tau([(-.045,-.045,.94),(-.08,-.045,.80)],.0014); tau([(-.02,-.045,.87),(-.045,-.045,.94)],.004,"zweit"); tau([(.250,-.045,1.015),(.250,-.045,.86)],.0012); K(.250,-.045,.848,.018,.014,.020,"messing",.004); ring((.250,-.045,.832),.008,.0025,S["metall"],ecken=16)
    for x,y,a,m in ((.10,.05,.042,"holz"),(.145,.045,.034,"zweit"),(.105,-.02,.030,"holz"),(.15,-.01,.028,"lack"),(.10,.05,.03,"holz")): K(x,y,z+a/2+(.042 if a==.03 else 0),a,a,a,m,.003)
def auf_dom():
    z=.664; quader(-.28,.10,.085,.080,z,.800,"lack",.005); huelle_([(-.29,-.092,.800),(-.29,.092,.800),(.11,-.092,.800),(.11,.092,.800),(-.28,0,.885),(.10,0,.885)],"zweit",.004)
    for s in (-1,1):
        for k in range(7):
            x=-.255+k*.054; huelle_([(x-.009,s*.0855,.705),(x+.009,s*.0855,.705),(x-.009,s*.0885,.705),(x+.009,s*.0885,.705),(x-.009,s*.084,.760),(x+.009,s*.084,.760),(x-.009,s*.087,.760),(x+.009,s*.087,.760),(x,s*.083,.780),(x,s*.086,.780)],"licht",0)
            huelle_([(x+.021,s*.085,.664),(x+.033,s*.085,.664),(x+.021,s*.125,.664),(x+.033,s*.125,.664),(x+.021,s*.083,.79),(x+.033,s*.083,.79),(x+.021,s*.100,.74),(x+.033,s*.100,.74)],"lack",.002); K(x+.027,s*.112,.755,.012,.012,.022,"metall",.002); huelle_([(x+.021,s*.106,.766),(x+.033,s*.106,.766),(x+.021,s*.118,.766),(x+.033,s*.118,.766),(x+.027,s*.112,.795)],"messing",0)
    # Hauptturm
    quader(-.27,-.13,.062,.058,.80,.960,"lack",.005); K(-.20,0,.965,.156,.136,.012,"zweit",.003); quader(-.255,-.145,.050,.046,.970,1.050,"lack",.004); huelle_([(-.262,-.056,1.050),(-.262,.056,1.050),(-.138,-.056,1.050),(-.138,.056,1.050),(-.20,0,1.250)],"zweit",.003)
    for a,(dx,dy) in enumerate(((.071,0),(-.071,0),(0,.063),(0,-.063))):
        for h_,zz in ((.050,.885),(.040,1.010)):
            q=.80 if zz>1 else 1; x,y=-.20+dx*q,dy*q
            for o_ in (-.014,.014): (K(x,y+o_,zz,.004,.013,h_,"licht",0) if dx else K(x+o_,y,zz,.013,.004,h_,"licht",0))
    Z(-.20,0,1.270,.0025,.05,"messing",e=8); Z(-.20,0,1.296,.008,.012,"messing",e=14); ring((-.129,0,.925),.018,.003,S["messing"],dreh=(0,PI/2,0),ecken=28); Z(-.129,0,.925,.016,.004,"licht","X",24,0)
    for x in (-.262,-.138):
        for y in (-.054,.054): Z(x,y,.99,.007,.05,"lack",e=10); huelle_([(x-.009,y-.009,1.015),(x+.009,y-.009,1.015),(x-.009,y+.009,1.015),(x+.009,y+.009,1.015),(x,y,1.065)],"messing",0)
    quader(.045,.095,.034,.032,.86,.93,"lack",.003); huelle_([(.040,-.038,.930),(.040,.038,.930),(.100,-.038,.930),(.100,.038,.930),(.07,0,1.020)],"zweit",.002); [K(.096,o_,.90,.004,.010,.030,"licht",0) for o_ in (-.012,.012)]
def auf_festung():
    z=.664; quader(-.27,.09,.115,.100,z,.745,"lack",.006); K(-.09,0,.750,.37,.215,.010,"metall",.003)
    for s in (-1,1): fenster(-.24,s*.111,.705,8,.040,.010,.010,s)
    Z(-.09,0,.768,.092,.030,"metall",e=36,f=.004); huelle_([(-.19,-.080,.785),(-.19,.080,.785),(.02,-.066,.785),(.02,.066,.785),(-.175,-.066,.860),(-.175,.066,.860),(-.03,-.050,.852),(-.03,.050,.852)],"lack",.006); K(-.11,0,.862,.09,.080,.010,"zweit",.003)
    for s in (-1,1):
        Z(.110,s*.030,.822,.0165,.22,"metall","X",24,.003); Z(.235,s*.030,.822,.0125,.12,"metall","X",20,.002); Z(.300,s*.030,.822,.0185,.035,"metall","X",24,.003); Z(.319,s*.030,.822,.010,.002,"dunkel","X",16,0); K(.012,s*.030,.822,.040,.044,.052,"zweit",.005)
        Z(-.235,s*.070,.772,.030,.024,"metall",e=24); huelle_([(-.262,s*.070-.024,.784),(-.262,s*.070+.024,.784),(-.208,s*.070-.020,.784),(-.208,s*.070+.020,.784),(-.255,s*.070-.018,.812),(-.255,s*.070+.018,.812),(-.218,s*.070-.014,.810),(-.218,s*.070+.014,.810)],"zweit",.003); [Z(-.180,s*.070+q*.008,.798,.0038,.06,"metall","X",10,0) for q in (-1,1)]
    Z(-.13,0,.905,.022,.08,"metall",e=20); K(-.13,0,.950,.060,.090,.016,"zweit",.003); K(-.098,0,.950,.004,.070,.008,"licht",0); tau([(-.15,.03,.955),(-.15,.03,1.10)],.0024); tau([(-.15,-.03,.955),(-.15,-.03,1.06)],.0020)
    ring((-.13,0,1.00),.034,.003,S["metall"],dreh=(0,PI/2,0),ecken=28)
# ── Seiten ──
def seit(s,f):
    vor=set(bpy.data.objects); f(); bpy.context.view_layer.update()
    if s<0:
        for o in bpy.data.objects:
            if o not in vor: o.matrix_world=Matrix.Scale(-1,4,Vector((0,1,0)))@o.matrix_world
def _arm(): Z(.09,.176,.610,.036,.044,"metall","Y",28,.005); Z(.09,.200,.610,.024,.012,"messing","Y",24)
def seite_geschuetz():
    _arm(); huelle_([(.02,.196,.575),(.02,.262,.575),(.17,.196,.575),(.17,.262,.575),(.03,.200,.655),(.03,.256,.655),(.15,.200,.655),(.15,.256,.655)],"lack",.006); K(.09,.230,.660,.11,.050,.010,"zweit",.003)
    for k in range(6): a=k*PI/3; Z(.235,.229+.0155*math.cos(a),.614+.0155*math.sin(a),.0062,.16,"metall","X",12,0)
    for x in (.18,.25,.305): Z(x,.229,.614,.026,.010,"metall","X",24,.002)
    tau([(.03,.215,.655),(-.05,.20,.66),(-.08,.165,.665)],.008,"gummi")
def seite_greifer():
    _arm(); K(.09,.225,.600,.060,.044,.070,"lack",.008); huelle_([(.07,.206,.545),(.07,.246,.545),(.115,.206,.545),(.115,.246,.545),(.19,.210,.44),(.19,.242,.44),(.225,.210,.455),(.225,.242,.455)],"zweit",.006); Z(.20,.226,.447,.026,.050,"metall","Y",24,.004); huelle_([(.185,.212,.43),(.185,.240,.43),(.222,.212,.44),(.222,.240,.44),(.20,.214,.345),(.20,.238,.345),(.235,.214,.35),(.235,.238,.35)],"lack",.005); tau([(.075,.226,.60),(.165,.226,.47)],.006)
    for k in range(3):
        a=k*2.094+.5; c,s_=math.cos(a),math.sin(a); x,y=.218,.226; tau([(x,y,.345),(x+c*.040,y+s_*.034,.318),(x+c*.046,y+s_*.040,.285),(x+c*.014,y+s_*.012,.255)],.0075,"metall")
    Z(.218,.226,.345,.022,.018,"metall",e=20)
def seite_schild():
    _arm(); huelle_([(-.08,.226,.44),(.24,.226,.46),(-.08,.250,.44),(.24,.250,.46),(-.11,.232,.62),(.27,.232,.62),(-.11,.262,.62),(.27,.262,.62),(-.06,.222,.735),(.22,.222,.735),(-.06,.242,.735),(.22,.242,.735)],"zweit",.008,3); K(.08,.258,.60,.20,.012,.020,"metall",.003); K(.08,.256,.52,.24,.012,.012,"metall",.003); K(.08,.250,.690,.20,.010,.012,"metall",.003)
    for k in range(12): N(-.08+k*.029,.266-abs(k-5.5)*.0002,.640,.0045,(-PI/2,0,0)); N(-.06+k*.025,.253,.475,.0045,(-PI/2,0,0))
    K(.08,.211,.61,.05,.04,.05,"metall",.006)
def seite_kapsel():
    """Abschussrohre: Von hier wird man als Kapsel in den Einsatz geschossen."""
    _arm(); K(.05,.226,.590,.150,.060,.060,"lack",.008)
    for k,x in enumerate((.012,.088)):
        vor=set(bpy.data.objects); Z(0,0,.09,.030,.26,"zweit" if k else "lack",e=28,f=.004); [Z(0,0,z,.0335,.012,"metall",e=28,f=.002) for z in (-.02,.06,.14,.21)]; Z(0,0,.222,.024,.004,"dunkel",e=24,f=0); Z(0,0,.205,.021,.05,"messing",e=24,f=.006); huelle_([(-.016,-.016,.225),(.016,-.016,.225),(-.016,.016,.225),(.016,.016,.225),(0,0,.256)],"messing",.004); bpy.context.view_layer.update()
        T=Matrix.Translation((x,.228,.63))@Matrix.Rotation(.42,4,"Y")
        for o in bpy.data.objects:
            if o not in vor: o.matrix_world=T@o.matrix_world
    tau([(.13,.226,.60),(.17,.21,.66),(.12,.17,.67)],.007,"gummi")
# ── Beine (je Teil um sein Gelenk gebaut) ──
def schenkel(l=.215):
    Z(0,.018,0,.052,.062,"lack","Y",30,.006); Z(0,.052,0,.034,.010,"messing","Y",24); huelle_([(-.038,-.008,-.010),(.040,-.008,-.010),(-.038,.046,-.010),(.040,.046,-.010),(-.026,-.004,-l+.02),(.032,-.004,-l+.02),(-.026,.042,-l+.02),(.032,.042,-l+.02)],"lack",.008,3); K(.040,.019,-l*.48,.012,.040,l*.55,"zweit",.004); tau([(-.040,.019,-.02),(-.034,.019,-l*.55)],.013); tau([(-.034,.019,-l*.5),(-.026,.019,-l+.01)],.008,"messing")
    for q in range(4): N(.047,.008,-.05-q*.028,.004,(0,PI/2,0)); N(.047,.030,-.05-q*.028,.004,(0,PI/2,0))
def wade(l=.205):
    Z(0,.019,0,.040,.066,"metall","Y",28,.005); Z(0,.054,0,.026,.008,"messing","Y",22); huelle_([(.020,-.004,.045),(.020,.042,.045),(.052,.000,.030),(.052,.038,.030),(.046,.002,-.035),(.046,.036,-.035)],"zweit",.006)
    huelle_([(-.030,-.006,-.015),(.034,-.006,-.015),(-.030,.044,-.015),(.034,.044,-.015),(-.052,-.022,-l*.62),(.050,-.022,-l*.62),(-.052,.060,-l*.62),(.050,.060,-l*.62),(-.044,-.014,-l+.022),(.042,-.014,-l+.022),(-.044,.052,-l+.022),(.042,.052,-l+.022)],"lack",.009,3)
    K(.0,.019,-l*.62,.112,.092,.016,"metall",.004); fenster(-.028,.061,-l*.45,4,.018,.007,.012,1); K(.053,.019,-l*.42,.006,.030,.050,"zweit",.003)
    for s in (-1,1): tau([(-.050,.019+s*.020,-.03),(-.048,.019+s*.024,-l+.02)],.0065)
def fuss():
    Z(0,.019,0,.034,.070,"metall","Y",26,.005); huelle_([(-.070,-.034,-.028),(.075,-.034,-.028),(-.070,.072,-.028),(.075,.072,-.028),(-.036,-.012,.012),(.040,-.012,.012),(-.036,.050,.012),(.040,.050,.012)],"lack",.008,3); K(.0,.019,-.036,.175,.132,.018,"metall",.006)
    for x,y,b in ((.098,-.026,.036),(.108,.019,.040),(.098,.064,.036),(-.094,-.010,.040),(-.094,.048,.040)): s=1 if x>0 else -1; huelle_([(x-s*.030,y-b/2,-.046),(x-s*.030,y+b/2,-.046),(x+s*.038,y-b/2.4,-.046),(x+s*.038,y+b/2.4,-.046),(x-s*.030,y-b/2.2,-.012),(x-s*.030,y+b/2.2,-.012),(x+s*.022,y-b/2.8,-.030),(x+s*.022,y+b/2.8,-.030)],"zweit",.005)
def schenkel4():
    Z(0,.010,0,.036,.044,"lack","Y",26,.005); Z(0,.034,0,.022,.008,"messing","Y",20); huelle_([(-.024,-.006,.0),(.024,-.006,.0),(-.024,.028,.0),(.024,.028,.0),(-.018,-.002,-.200),(.018,-.002,-.200),(-.018,.024,-.200),(.018,.024,-.200)],"lack",.006); K(0,.030,-.10,.024,.008,.12,"zweit",.002)
def wade4():
    Z(0,.011,0,.027,.046,"metall","Y",24,.004); huelle_([(-.020,-.004,-.01),(.020,-.004,-.01),(-.020,.026,-.01),(.020,.026,-.01),(-.030,-.012,-.12),(.030,-.012,-.12),(-.030,.034,-.12),(.030,.034,-.12),(-.022,-.006,-.190),(.022,-.006,-.190),(-.022,.028,-.190),(.022,.028,-.190)],"lack",.006); K(0,.011,-.12,.066,.052,.012,"metall",.003)
def fuss4():
    Z(0,.011,0,.024,.048,"metall","Y",22,.004); Z(0,.011,-.030,.058,.022,"lack",e=8,f=.006); Z(0,.011,-.043,.066,.010,"metall",e=8,f=.003)
    for k in range(4): a=k*PI/2+PI/4; huelle_([(math.cos(a+q)*r,.011+math.sin(a+q)*r,z) for r,z in((.040,-.02),(.085,-.046),(.040,-.046)) for q in(-.22,.22)],"zweit",.003)
def ketten():
    K(-.02,0,.335,.12,.30,.15,"metall",.012); K(-.02,0,.245,.40,.14,.07,"lack",.012)
    for s in (-1,1):
        for x0 in (-.215,.175):
            y=s*.205; huelle_([(x0+a*.165,y+q*.052,.155) for a in(-1,1) for q in(-1,1)]+[(x0+a*.120,y+q*.052,.002) for a in(-1,1) for q in(-1,1)]+[(x0+a*.105,y+q*.052,.232) for a in(-1,1) for q in(-1,1)],"gummi",.012,3)
            p=[(-.120,.0),(.120,.0),(.168,.155),(.108,.235),(-.108,.235),(-.168,.155),(-.120,.0)]
            for (ax,az),(bx,bz) in zip(p,p[1:]):
                n=max(2,int(math.hypot(bx-ax,bz-az)/.024)); w=math.atan2(bz-az,bx-ax)
                for k in range(n): t=(k+.5)/n; K(x0+ax+(bx-ax)*t,y,az+(bz-az)*t,.014,.112,.010,"metall",.002,(0,-w,0))
            for k in range(4): Z(x0-.105+k*.070,y+s*.050,.060,.032,.012,"metall","Y",24,.003); Z(x0-.105+k*.070,y+s*.058,.060,.014,.008,"messing","Y",16)
            for q in (-.105,.105): Z(x0+q,y+s*.050,.155,.040,.012,"metall","Y",26,.003); Z(x0+q,y+s*.058,.155,.018,.008,"messing","Y",18)
            K(x0,y+s*.050,.175,.17,.020,.060,"lack",.006); K(x0,y+s*.062,.175,.12,.004,.030,"zweit",.002); K(x0,y,.248,.23,.12,.014,"zweit",.004)
        K(-.02,s*.13,.27,.30,.05,.05,"metall",.008)
# ── Fahne und Schornsteinrauch entfallen in der Datei, beides malt der Browser ──
def mast(): Z(-.335,0,.80,.004,.24,"messing",e=10,f=0); Z(-.335,0,.925,.009,.010,"messing",e=14)
# ── Zinnfigur ──
def zinn():
    """Soldat als Zinnfigur, Hoehe 1. Farben: lack = Kleidung, zweit = Ruestung, messing bleibt."""
    Z(0,0,.012,.215,.024,"metall",e=48,f=.006); Z(0,0,.030,.195,.014,"holz",e=48,f=.004)
    for s in (-1,1):
        o=huelle_([(-.050,s*.030,.075),(.115,s*.030,.075),(-.050,s*.120,.075),(.115,s*.120,.075),(-.050,s*.034,.036),(.130,s*.034,.036),(-.050,s*.116,.036),(.130,s*.116,.036),(.030,s*.040,.115),(-.045,s*.040,.115),(.030,s*.108,.115),(-.045,s*.108,.115)],"dunkel",.012,3); huelle_([(-.045,s*.038,.10),(.040,s*.038,.10),(-.045,s*.112,.10),(.040,s*.112,.10),(-.042,s*.030,.29),(.050,s*.030,.29),(-.042,s*.112,.29),(.050,s*.112,.29)],"lack",.022,4); huelle_([(-.05,s*.022,.27),(.055,s*.022,.27),(-.05,s*.118,.27),(.055,s*.118,.27),(-.06,s*.012,.47),(.06,s*.012,.47),(-.06,s*.125,.47),(.06,s*.125,.47)],"lack",.026,4); huelle_([(.030,s*.040,.245),(.030,s*.104,.245),(.068,s*.046,.250),(.068,s*.098,.250),(.030,s*.040,.325),(.030,s*.104,.325),(.070,s*.050,.318),(.070,s*.094,.318)],"zweit",.012,3)
    huelle_([(-.070,-.130,.440),(.070,-.130,.440),(-.070,.130,.440),(.070,.130,.440),(-.066,-.118,.520),(.066,-.118,.520),(-.066,.118,.520),(.066,.118,.520)],"dunkel",.016,3); [K(.075,y,.485,.036,.046,.056,"zweit",.008) for y in (-.088,-.032,.032,.088)]; K(-.075,0,.485,.04,.17,.06,"zweit",.010)
    huelle_([(-.080,-.120,.505),(.076,-.120,.505),(-.080,.120,.505),(.076,.120,.505),(-.090,-.165,.690),(.088,-.158,.690),(-.090,.165,.690),(.088,.158,.690),(-.070,-.120,.755),(.060,-.120,.755),(-.070,.120,.755),(.060,.120,.755)],"lack",.030,4); huelle_([(.060,-.105,.540),(.060,.105,.540),(.104,-.090,.550),(.104,.090,.550),(.070,-.135,.690),(.070,.135,.690),(.118,-.110,.680),(.118,.110,.680),(.060,-.080,.740),(.060,.080,.740)],"zweit",.016,4)
    huelle_([(-.085,-.115,.520),(-.085,.115,.520),(-.185,-.100,.540),(-.185,.100,.540),(-.085,-.120,.740),(-.085,.120,.740),(-.180,-.105,.720),(-.180,.105,.720)],"dunkel",.018,3); rohr(-.13,0,.772,.040,.23,S["zweit"],"Y",20,.008); [K(-.135,y,.65,.12,.012,.26,"messing",.002) for y in (-.06,.06)]
    for s in (-1,1):
        huelle_([(-.050,s*.150,.660),(.050,s*.150,.660),(-.050,s*.225,.650),(.050,s*.225,.650),(-.046,s*.140,.755),(.046,s*.140,.755),(-.036,s*.210,.735),(.036,s*.210,.735)],"zweit",.018,4)
    # Arme halten das Gewehr schraeg vor der Brust
    def glied(a,b,r,m):
        a,b=Vector(a),Vector(b); v=b-a; o=_rev([(r*.7,-v.length/2-r*.4),(r,-v.length/2+r*.2),(r*.92,v.length/2-r*.2),(r*.6,v.length/2+r*.4)],18,"G",tuple((a+b)/2),tuple(v.to_track_quat("Z","Y").to_euler()),S[m]); return o
    glied((.0,-.190,.690),(.060,-.205,.545),.040,"lack"); glied((.060,-.205,.545),(.170,-.095,.560),.035,"lack"); kugel(.182,-.085,.563,.034,S["dunkel"]); glied((.0,.190,.690),(.075,.200,.560),.040,"lack"); glied((.075,.200,.560),(.190,.090,.620),.035,"lack"); kugel(.200,.080,.626,.034,S["dunkel"])
    v=Vector((.02,.30,.115)).normalized(); w=v.to_track_quat("X","Z").to_euler(); m=Vector((.200,.005,.595))
    def t_(d,h,a,b,c,mm,f=.005): q=v.to_track_quat("X","Z"); p=m+v*d+q@Vector((0,0,h)); o=K(*p,a,b,c,mm,f); o.rotation_euler=w; return o
    t_(-.03,0,.26,.036,.052,"metall",.007); t_(-.215,-.014,.13,.034,.066,"holz",.010); t_(.155,.004,.13,.034,.040,"holz",.008); t_(.27,.010,.17,.014,.014,"metall",.004); t_(.36,.010,.035,.022,.022,"metall",.004); t_(-.02,-.062,.044,.026,.085,"metall",.006); t_(-.11,-.050,.030,.028,.06,"dunkel",.006); t_(-.02,.045,.12,.022,.024,"dunkel",.005)
    # Kopf mit Helm und Schutzbrille
    Z(0,0,.775,.040,.06,"haut",e=20); kugel(.012,0,.850,.072,S["haut"],1.12); _rev([(.116,-.022),(.108,-.006),(.096,.014),(.090,.040),(.070,.066),(.040,.082),(.001,.088)],32,"Helm",(.0,0,.880),(0,0,0),S["zweit"]); ring((.0,0,.858),.114,.006,S["zweit"],dreh=(0,0,0),ecken=36); huelle_([(.055,-.062,.832),(.055,.062,.832),(.086,-.050,.834),(.086,.050,.834),(.055,-.062,.872),(.055,.062,.872),(.090,-.050,.870),(.090,.050,.870)],"dunkel",.010,3); K(.0885,0,.852,.006,.090,.026,"glas",.003); huelle_([(.040,-.046,.782),(.040,.046,.782),(.085,-.030,.790),(.085,.030,.790),(.045,-.050,.822),(.045,.050,.822),(.088,-.034,.820),(.088,.034,.820)],"lack",.012,3); ring((.0,0,.897),.096,.003,S["messing"],dreh=(0,0,0),ecken=36)
# ── Ausgeben ──
def sammeln(ao_an=True,weite=.30,boden=None):
    dg=bpy.context.evaluated_depsgraph_get(); V=[];Nn=[];St=[]
    for o in bpy.context.scene.objects:
        if o.type!="MESH": continue
        e=o.evaluated_get(dg); me=e.to_mesh(); me.calc_loop_triangles(); w=np.array(o.matrix_world,np.float32); nw=np.linalg.inv(w[:3,:3]).T; sp=np.linalg.det(w[:3,:3])<0; s=[STOFF[m.name] for m in (o.data.materials or [])]
        co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",co); co=co.reshape(-1,3)@w[:3,:3].T+w[:3,3]; nl=np.empty(len(me.loops)*3,np.float32); me.corner_normals.foreach_get("vector",nl); nl=nl.reshape(-1,3)@nw.T; nl/=np.linalg.norm(nl,axis=1,keepdims=True)+1e-9
        lt=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get("loops",lt); vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get("vertex_index",vi); mi=np.empty(len(me.loop_triangles),np.int32); me.loop_triangles.foreach_get("material_index",mi)
        if sp: lt=lt.reshape(-1,3)[:,::-1].ravel()
        V.append(co[vi[lt]]); Nn.append(nl[lt]); St.append(np.repeat(np.array(s)[np.clip(mi,0,len(s)-1)],3)); e.to_mesh_clear()
    V=np.concatenate(V).astype(np.float32); Nn=np.concatenate(Nn).astype(np.float32); St=np.concatenate(St).astype(np.uint8); ao=np.ones(len(V),np.float32)
    if ao_an:
        t=BVHTree.FromPolygons(V.tolist(),[(i,i+1,i+2) for i in range(0,len(V),3)]); r=np.random.default_rng(1); d=r.normal(size=(28,3)); d/=np.linalg.norm(d,axis=1,keepdims=True); q=np.concatenate([np.round(V*400),np.round(Nn*5)],1).astype(np.int32); _,ix,inv=np.unique(q,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); a=np.empty(len(ix),np.float32)
        for k,i in enumerate(ix):
            n=Nn[i]; w=d*np.sign(d@n)[:,None]+n*.35; w/=np.linalg.norm(w,axis=1,keepdims=True); p=Vector(V[i]+n*.0025); tr=0
            for w_ in w:
                h=t.ray_cast(p,Vector(w_),weite)
                if h[0] is not None: tr+=1-h[3]/weite*.7
            a[k]=max(.08,1-tr/28*1.15)
        ao=a[inv]
    return V,Nn,ao,St
raus=[]; dat=b""
def teil(name,f,*a,ao=True,mass=1.0):
    global dat
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
    teile.leeren(); random.seed(4); f(*a); bpy.context.view_layer.update(); V,Nn,A,St=sammeln(ao)
    V=V*mass; q=np.concatenate([np.round(V*9000),np.round(Nn*64),np.round(A*24)[:,None],St[:,None]],1).astype(np.int32); _,ix,inv=np.unique(q,axis=0,return_index=True,return_inverse=True); inv=inv.ravel()
    v=np.zeros(len(ix),np.dtype([("p","<i2",3),("s","u1"),("a","u1"),("n","i1",4)])); v["p"]=np.round(V[ix]*16384); v["s"]=St[ix]; v["a"]=np.round(A[ix]*255); v["n"][:,:3]=np.round(Nn[ix]*127); i=inv.astype("<u2") if len(ix)<65536 else None; assert i is not None,(name,len(ix))
    raus.append(dict(n=name,v=len(ix),i=len(i),o=len(dat))); dat+=v.tobytes(); dat+=i.tobytes(); dat+=b"\0"*((4-len(dat)%4)%4); print(name,len(ix),len(i)//3,V.min(0).round(2),V.max(0).round(2),flush=True)
def beide(f): f(); vor=list(bpy.data.objects); bpy.context.view_layer.update(); 
def dick(f,x,y):
    f(); bpy.context.view_layer.update()
    for o in list(bpy.data.objects): o.matrix_world=Matrix.Translation((0,.019,0))@Matrix.Diagonal((x,y,1,1))@Matrix.Translation((0,-.019,0))@o.matrix_world
def zweiseitig(f):
    f(); bpy.context.view_layer.update(); a=list(bpy.data.objects); 
    for o in a:
        q=o.copy(); bpy.context.scene.collection.objects.link(q); q.matrix_world=Matrix.Scale(-1,4,Vector((0,1,0)))@o.matrix_world
if __name__=="__main__":
    nur=sys.argv[1:] 
    L=[("m_rumpf",rumpf),("m_mast",mast),("m_bug0",bug_fenster),("m_bug1",bug_ramme),("m_bug2",bug_laterne),("m_auf0",auf_werft),("m_auf1",auf_dom),("m_auf2",auf_festung)]+[("m_seite%d"%i,(lambda f=f: zweiseitig(f))) for i,f in enumerate((seite_geschuetz,seite_greifer,seite_schild,seite_kapsel))]+[("m_schenkel",lambda:dick(schenkel,1.55,1.45)),("m_wade",lambda:dick(wade,1.45,1.35)),("m_fuss",lambda:dick(fuss,1.30,1.25)),("m_schenkel4",lambda:dick(schenkel4,1.6,1.6)),("m_wade4",lambda:dick(wade4,1.6,1.6)),("m_fuss4",lambda:dick(fuss4,1.35,1.35)),("m_ketten",ketten),("m_zinn",zinn)]
    for n,f in L:
        if not nur or n in nur: teil(n,f)
    # Fahrzeuge aus dem ersten Entwurf, jetzt ohne Plaettchen
    if not nur:
        q=open("/home/claude/konzept/figuren.py").read(); a=q.index("def K(x,y,z"); b=q.index("def sammeln("); g=dict(globals()); g["M"]=S; q=q[a:b].replace("bpy.context.collection","bpy.context.scene.collection"); import werk; g.update(kasten=kasten,rohr=rohr,ring=ring); exec(q,g)
        for n in ("panzer","jagd","wagen","tross","werfer","mech","spule","kopf"): teil(n,g["nadelkopf"] if n=="kopf" else g[n],ao=n!="kopf")
    kopf=json.dumps(raus).encode(); kopf+=b" "*((4-(len(kopf)+4)%4)%4); open("/home/claude/konzept/l5/roh/figuren5.bin","wb").write(struct.pack("<I",len(kopf))+kopf+dat); print(len(dat)//1024,"KB")
