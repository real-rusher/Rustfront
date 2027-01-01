"""Miniaturen fuer den Globus: einfache Gussfiguren nach den Fahrzeugen des Spiels. Raus kommt eine kleine Binaerdatei fuer den Browser.
   Masse: Laenge der Figur etwa 1, Oben ist +Z, vorne +X. Je Ecke: Ort, Normale, Verschattung, Stoff."""
import sys, json, struct
import numpy as np
from werk import *
import bmesh
neu(100,100,1)
STOFF={"lack":0,"metall":1,"gummi":2,"zweit":3,"sockel":4,"licht":5,"holz":6}
M={k:bpy.data.materials.new(k) for k in STOFF}
def K(x,y,z,a,b,c,m="lack",f=.012,d=(0,0,0)): return kasten(x,y,z,a,b,c,M[m],f,d,seg=2)
def Z(x,y,z,r,l,m="metall",a="Z",e=20,f=.006): return rohr(x,y,z,r,l,M[m],a,ecken=e,fase=f)
def keil(p,m="lack",f=.012):
    """Konvexe Huelle aus Punkten."""
    bm=bmesh.new(); [bm.verts.new(q) for q in p]; bmesh.ops.convex_hull(bm,input=bm.verts); me=bpy.data.meshes.new("K"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("K",me); bpy.context.collection.objects.link(o); o.data.materials.append(M[m]); q=o.modifiers.new("F","BEVEL"); q.width=f; q.segments=2; q.limit_method="ANGLE"
    for p_ in me.polygons: p_.use_smooth=True
    o.modifiers.new("N","WEIGHTED_NORMAL"); return o
def platte(x0,x1,b0,b1,z0,z1,m="lack",f=.012,xo0=None,xo1=None):
    xo0=x0 if xo0 is None else xo0; xo1=x1 if xo1 is None else xo1
    return keil([(x0,-b0,z0),(x0,b0,z0),(x1,-b0,z0),(x1,b0,z0),(xo0,-b1,z1),(xo0,b1,z1),(xo1,-b1,z1),(xo1,b1,z1)],m,f)
def kette(y,l=.86,h=.17,b=.13,z=.03):
    keil([(sx*l*.5,y+sy*b/2,z+h*.62) for sx in(-1,1) for sy in(-1,1)]+[(sx*l*.36,y+sy*b/2,z) for sx in(-1,1) for sy in(-1,1)]+[(sx*l*.44,y+sy*b/2,z+h) for sx in(-1,1) for sy in(-1,1)],"gummi",.02)
    for k in range(13): K(-l*.42+k*l*.07,y,z+h+.004,.030,b*1.04,.016,"gummi",.003)
    s=1 if y>0 else -1
    for k in range(5): Z(-l*.32+k*l*.16,y+s*(b/2+.006),z+.065,.052,.02,"metall","Y",16,.004)
def rad(x,y,r=.095,b=.085):
    Z(x,y,r+.0,r,b,"gummi","Y",22,.016); s=1 if y>0 else -1; Z(x,y+s*b*.5,r,r*.5,.02,"metall","Y",14,.004)
def luke(x,y,z,r=.07): Z(x,y,z,r,.022,"lack",e=22); Z(x,y,z+.014,r*.72,.012,"metall",e=22)
def panzer():
    for s in(-1,1): kette(s*.235)
    platte(-.43,.45,.18,.17,.08,.225,xo1=.33,xo0=-.40); 
    for k in range(5): K(-.36+k*.032,0,.232,.014,.22,.014,"metall",.002)
    platte(-.24,.16,.165,.115,.235,.355,xo0=-.20,xo1=.06); K(.14,0,.285,.10,.12,.085,"lack",.014); Z(.36,0,.290,.026,.40,"metall","X"); Z(.545,0,.290,.037,.075,"metall","X"); luke(-.09,.04,.362,.066); Z(-.16,-.08,.44,.004,.17,"metall",e=6,f=0); K(-.235,0,.300,.06,.20,.075,"zweit",.012); K(.30,.10,.235,.07,.05,.02,"zweit",.004)
def jagd():
    for s in(-1,1): kette(s*.235)
    platte(-.43,.44,.18,.17,.08,.20,xo1=.36); platte(-.26,.42,.19,.105,.20,.385,xo0=-.16,xo1=.12); Z(.44,.03,.275,.036,.30,"metall","X"); Z(.59,.03,.275,.046,.08,"metall","X"); luke(-.03,-.03,.392,.055)
    for s in(-1,1):
        for k in range(4): K(-.27+k*.17,s*.308,.15,.15,.016,.13,"zweit",.006)
def wagen():
    for x in(-.29,-.13,.27):
        for s in(-1,1): rad(x,s*.20)
    platte(-.42,.02,.165,.15,.09,.30); platte(.0,.20,.155,.12,.09,.345,xo0=.02,xo1=.10); platte(.18,.44,.135,.115,.09,.235,xo1=.41); keil([(.43,-.17,.06),(.43,.17,.06),(.50,0,.05),(.43,-.17,.20),(.43,.17,.20),(.50,0,.19)],"metall",.008)
    Z(-.21,0,.315,.105,.04,"metall",e=26); K(-.21,0,.355,.13,.10,.06,"lack",.014); 
    for s in(-1,1): Z(-.05,s*.022,.365,.011,.26,"metall","X",10)
    for s in(-1,1): Z(.445,s*.09,.16,.018,.012,"licht","X",12,.002)
def tross():
    for s in(-1,1): kette(s*.215,.52,.15,.10); 
    for o in list(bpy.context.scene.objects): 
        if not o.get("v"): o.location.x-=.17
    for s in(-1,1): rad(.31,s*.20,.095,.08)
    platte(-.46,.06,.175,.175,.16,.215); 
    for s in(-1,1): K(-.20,s*.175,.255,.52,.016,.09,"zweit",.005)
    platte(.05,.22,.155,.13,.12,.375,xo0=.06,xo1=.17); platte(.20,.46,.12,.105,.12,.255); K(.49,0,.15,.03,.32,.05,"metall",.006)
    platte(-.45,-.27,.15,.10,.215,.40,"zweit",.03); 
    for x,y,a,m in((-.19,.08,.10,"holz"),(-.06,.08,.11,"holz"),(-.06,-.06,.12,"lack")): K(x,y,.265,a,.11,.095,m,.008)
    for x,y in((-.20,-.10),(-.20,-.01)): Z(x,y,.27,.042,.11,"zweit",e=16)
def werfer():
    for s in(-1,1): kette(s*.215,.52,.15,.10)
    for o in list(bpy.context.scene.objects):
        if not o.get("v"): o.location.x-=.17
    for s in(-1,1): rad(.31,s*.20,.095,.08)
    platte(-.46,.06,.17,.165,.16,.225); platte(.05,.22,.155,.13,.12,.355,xo0=.06,xo1=.17); platte(.20,.46,.12,.105,.12,.255); Z(-.20,0,.24,.13,.05,"metall",e=26)
    w=.42
    for a in range(4):
        for b in range(2):
            y=-.105+a*.07; t=.0; x=-.20; z=.34+b*.07; o=Z(x-math.sin(w)*b*.0,y,z,.030,.42,"metall" if (a+b)%2 else "zweit","X",14,.004); o.rotation_euler=(0,math.pi/2-w,0); o.location=(x-math.sin(w)*b*.07,y,.335+math.cos(w)*b*.07)
    for s in(-1,1): K(-.20,s*.15,.31,.06,.02,.16,"lack",.006)
def mech():
    for s in(-1,1): K(.02,s*.17,.03,.26,.13,.06,"metall",.016); K(.09,s*.17,.07,.10,.15,.04,"metall",.01); Z(-.01,s*.17,.16,.042,.22,"metall"); K(-.02,s*.17,.27,.11,.11,.13,"lack",.02)
    platte(-.17,.16,.17,.15,.32,.56,xo0=-.14,xo1=.09); K(.13,0,.44,.06,.13,.08,"licht",.01); luke(-.03,0,.568,.07); 
    for s in(-1,1): Z(-.20,s*.075,.46,.052,.20,"zweit",e=18); K(.0,s*.225,.47,.15,.09,.15,"lack",.02)
    Z(.20,.235,.43,.026,.34,"metall","X"); Z(.36,.235,.43,.040,.07,"metall","X"); 
    for a in range(5): Z(.18,-.235+.024*math.cos(a*1.2566),.43+.024*math.sin(a*1.2566),.010,.32,"metall","X",8,.0)
    Z(.10,-.235,.43,.045,.12,"zweit","X"); Z(-.12,.12,.66,.004,.2,"metall",e=6,f=0)
def spule():
    for x in(-.31,0,.29):
        for s in(-1,1): rad(x,s*.20,.10,.10)
    platte(-.43,.30,.165,.145,.10,.27); platte(.28,.50,.15,.09,.10,.24,xo1=.38); keil([(.16,-.12,.27),(.16,.12,.27),(.42,0,.25),(.18,-.09,.35),(.18,.09,.35),(.34,0,.33)],"licht",.01)
    Z(-.10,0,.30,.15,.06,"metall",e=30); ring((-.10,0,.345),.115,.030,M["zweit"],dreh=(0,0,0),ecken=36); Z(-.10,0,.38,.045,.10,"licht",e=18); 
    for k in range(8): Z(-.10+math.cos(k*.785)*.115,math.sin(k*.785)*.115,.385,.013,.03,"metall",e=10,f=.002)
    for s in(-1,1):
        for k in range(3): Z(-.38+k*.05,s*.10,.285,.018,.03,"licht",e=12,f=.003)
def sockel(l=1.16,b=.70):
    o=K(0,0,-.030,l,b,.055,"sockel",.02); o.modifiers["Fase"].segments=3; o["v"]=1; o.data.materials[0]=M["sockel"]
def nadelkopf(): 
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1,segments=20,ring_count=12); o=bpy.context.object; o.data.materials.append(M["lack"]); [setattr(p,"use_smooth",True) for p in o.data.polygons]
def sammeln(verschattung=True):
    dg=bpy.context.evaluated_depsgraph_get(); V=[];N=[];S=[];T=[]
    for o in bpy.context.scene.objects:
        if o.type!="MESH": continue
        e=o.evaluated_get(dg); me=e.to_mesh(); me.calc_loop_triangles(); w=np.array(o.matrix_world,np.float32); nw=np.linalg.inv(w[:3,:3]).T; s=[STOFF[m.material.name] for m in e.material_slots]
        co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",co); co=co.reshape(-1,3)@w[:3,:3].T+w[:3,3]
        nl=np.empty(len(me.loops)*3,np.float32); me.corner_normals.foreach_get("vector",nl); nl=nl.reshape(-1,3)@nw.T; nl/=np.linalg.norm(nl,axis=1,keepdims=True)+1e-9
        for t in me.loop_triangles:
            for li in t.loops: V.append(co[me.loops[li].vertex_index]); N.append(nl[li]); S.append(s[t.material_index])
        e.to_mesh_clear()
    V=np.array(V,np.float32); N=np.array(N,np.float32); S=np.array(S,np.uint8); ao=np.ones(len(V),np.float32)
    if verschattung:
        from mathutils.bvhtree import BVHTree
        t=BVHTree.FromPolygons([tuple(v) for v in V],[(i,i+1,i+2) for i in range(0,len(V),3)]); r=np.random.default_rng(1); d=r.normal(size=(56,3)); d/=np.linalg.norm(d,axis=1,keepdims=True); merk={}
        for i in range(len(V)):
            k=(tuple(np.round(V[i],3)),tuple(np.round(N[i],1)))
            if k not in merk:
                q=d*np.sign(d@N[i])[:,None]+N[i]*.35; q/=np.linalg.norm(q,axis=1,keepdims=True); a=Vector(V[i]+N[i]*.006); tr=0
                for w_ in q:
                    h=t.ray_cast(a,Vector(w_),.45)
                    if h[0] is not None: tr+=1-h[3]/.45*.6
                    elif w_[2]<-.05: tr+=.5
                merk[k]=max(.10,1-tr/len(q)*1.25)
            ao[i]=merk[k]
    return V,N,ao,S
raus=[]; dat=b""
for name,bau,so in (("panzer",panzer,1),("jagd",jagd,1),("wagen",wagen,1),("tross",tross,1),("werfer",werfer,1),("mech",mech,1),("spule",spule,1),("kopf",nadelkopf,0)):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    if so: sockel(1.16 if name not in("mech",) else .78, .70)
    bau(); bpy.context.view_layer.update(); V,N,ao,S=sammeln(so)
    # gleiche Ecken zusammenlegen
    q=np.concatenate([np.round(V*4096),np.round(N*96),np.round(ao*40)[:,None],S[:,None]],1).astype(np.int32); _,ix,inv=np.unique(q,axis=0,return_index=True,return_inverse=True); inv=inv.ravel()
    v=np.zeros(len(ix),np.dtype([("p","<i2",3),("s","u1"),("a","u1"),("n","i1",4)])); v["p"]=np.round(V[ix]*16384); v["s"]=S[ix]; v["a"]=np.round(ao[ix]*255); v["n"][:,:3]=np.round(N[ix]*127); i=inv.astype("<u2"); assert len(ix)<65536
    raus.append(dict(n=name,v=len(ix),i=len(i),o=len(dat))); dat+=v.tobytes(); dat+=i.tobytes(); dat+=b"\0"*((4-len(dat)%4)%4); print(name,len(ix),len(i)//3,V.min(0).round(2),V.max(0).round(2),flush=True)
kopf=json.dumps(raus).encode(); kopf+=b" "*((4-(len(kopf)+4)%4)%4); open("figuren_quelle.bin","wb").write(struct.pack("<I",len(kopf))+kopf+dat); print(len(dat)//1024,"KB")
