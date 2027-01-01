"""Werkzeug fuer den neuen Mech: Platten, Kolben, Rohre, Gelaender. Vorne +X, links +Y, oben +Z. Ganze Maschine etwa 1 hoch."""
import sys, json, math, random, gzip, base64
sys.path.insert(0,"/home/claude/konzept/l5"); from bau import *; from teile import _rev; import numpy as np
from mathutils.bvhtree import BVHTree
STOFF={"lack":0,"metall":1,"gummi":2,"zweit":3,"dunkel":4,"licht":5,"holz":6,"stoffbahn":7,"messing":9,"glas":10,"haut":11,"glut":12,"energie":13,"blank":14,"warn":15}
S={}
def anfang():
    neu(100,100,1); S.clear(); S.update({k:bpy.data.materials.new(k) for k in STOFF})
anfang()
def K(x,y,z,a,b,c,m="lack",f=.003,d=(0,0,0),seg=1): return kasten(x,y,z,a,b,c,S[m],f,d,seg)
def Z(x,y,z,r,l,m="metall",a="Z",e=16,f=.002): return rohr(x,y,z,r,l,S[m],a,e,f)
def H(p,m="lack",f=.004,seg=1):
    """Panzerplatte: konvexe Huelle aus Punkten, Kanten gebrochen."""
    bm=bmesh.new(); [bm.verts.new(q) for q in p]; bmesh.ops.convex_hull(bm,input=bm.verts); bmesh.ops.dissolve_limit(bm,angle_limit=.02,verts=bm.verts,edges=bm.edges); me=bpy.data.meshes.new("H"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("H",me); bpy.context.scene.collection.objects.link(o); me.materials.append(S[m]); me.polygons.foreach_set("use_smooth",[True]*len(me.polygons))
    if f: q=o.modifiers.new("F","BEVEL"); q.width=f; q.segments=seg; q.limit_method="ANGLE"; q.angle_limit=math.radians(18)
    o.modifiers.new("N","WEIGHTED_NORMAL"); return o
def sym(p): return [(x,s*y,z) for x,y,z in p for s in (-1,1)]
def spieg(p,s): return [(x,s*y,z) for x,y,z in p]
def block(x0,x1,b,z0,z1,m="lack",f=.004,ox0=None,ox1=None,ob=None,y=0):
    """Quader, oben anders breit (ob) und anders lang (ox0..ox1)."""
    ox0=x0 if ox0 is None else ox0; ox1=x1 if ox1 is None else ox1; ob=b if ob is None else ob
    return H([(x0,y-b,z0),(x0,y+b,z0),(x1,y-b,z0),(x1,y+b,z0),(ox0,y-ob,z1),(ox0,y+ob,z1),(ox1,y-ob,z1),(ox1,y+ob,z1)],m,f)
def stab(a,b,r,m="metall",e=8,f=0):
    a,b=Vector(a),Vector(b); v=b-a; o=Z(*((a+b)/2),r,v.length,m,e=e,f=f); o.rotation_euler=v.to_track_quat("Z","Y").to_euler(); return o
def zug(p,r=.0022,m="metall",e=6): [stab(a,b,r,m,e) for a,b in zip(p,p[1:])]
def kolben(a,b,r=.008,t=.55,m="dunkel"):
    """Hydraulik: dicke Huelse, blanke Stange."""
    a,b=Vector(a),Vector(b); stab(a,a.lerp(b,t),r,m,12,.0015); stab(a.lerp(b,t-.04),a.lerp(b,t),r*1.18,"metall",12,.001); stab(a.lerp(b,t),b,r*.52,"blank",10); kugel(*a,r*1.15,S["metall"],ecken=10); kugel(*b,r*.95,S["metall"],ecken=10)
def schlauch(p,r=.006,m="gummi",n=5):
    P=[Vector(q) for q in p]; l=[]
    for i in range(len(P)-1):
        p0,p1,p2,p3=P[max(0,i-1)],P[i],P[i+1],P[min(len(P)-1,i+2)]
        for k in range(n): t=k/n; l.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    l.append(P[-1]); zug(l,r,m,8)
def nieten(a,b,n,r=.0032,d=(PI/2,0,0),m="metall"):
    a,b=Vector(a),Vector(b)
    for k in range(n): q=a.lerp(b,(k+.5)/n); _rev([(r,-r*.2),(r*.9,r*.35),(r*.45,r*.75),(.0002,r*.85)],6,"N",tuple(q),d,S[m],False)
def licht_(x,y,z,a=.003,b=.009,c=.012,m="licht"): K(x,y,z,a,b,c,m,0)
def reihe(x,y,z,n,dx,dy=0,a=.007,c=.011,wand="y",m="licht",luecke=5):
    """Reihe kleiner Fenster; manche sind dunkel."""
    for k in range(n): K(x+k*dx,y+k*dy,z,*((a,.003,c) if wand=="y" else (.003,a,c)),m if (k*7+int(abs(z)*977))%luecke else "dunkel",0)
def schlitze(x,y,z,n,dz,a,b,m="dunkel",d=(0,0,0),c=.005): [K(x,y,z+k*dz,a,b,c,m,0,d) for k in range(n)]
def strahler(x,y,z,r=.011,a="X"): Z(x,y,z,r,.016,"dunkel",a,14,.002); v={"X":(.0085,0,0),"Y":(0,.0085,0)}[a]; o=Z(x+v[0],y+v[1],z+v[2],r*.82,.002,"licht",a,14,0); o["gl"]=1
def gelaender(p,h=.020,n=1):
    P=[Vector(q) for q in p]
    for a,b in zip(P,P[1:]):
        m=max(1,int((b-a).length/.030)); [stab(a.lerp(b,k/m),a.lerp(b,k/m)+Vector((0,0,h)),.0011,"metall",5) for k in range(m+1)]
        for q in (1,.55): stab(a+Vector((0,0,h*q)),b+Vector((0,0,h*q)),.0010,"metall",5)
def leiter(a,b,w=(0,.010,0)):
    a,b,w=Vector(a),Vector(b),Vector(w); [stab(a+w*s,b+w*s,.0011,"metall",5) for s in (-.5,.5)]; n=int((b-a).length/.012); [stab(a.lerp(b,k/n)-w*.5,a.lerp(b,k/n)+w*.5,.0009,"metall",5) for k in range(n)]
def schlot(x,y,z,h,r,m="metall",e=20,glut=True):
    Z(x,y,z+h/2,r,h,m,e=e,f=.002); Z(x,y,z+.006,r*1.25,.014,"metall",e=e,f=.002); [Z(x,y,z+h*q,r*1.08,.006,"dunkel",e=e,f=.001) for q in (.35,.68)]; Z(x,y,z+h-.008,r*1.16,.018,"zweit",e=e,f=.002); o=Z(x,y,z+h+.0015,r*.84,.002,"glut" if glut else "gummi",e=e,f=0); o["ra"]=r
def zahl(t,x,y,z,g,dreh,m="zweit",dick=.0012):
    """Beschriftung als flaches Blech."""
    import os; c=bpy.data.curves.new("T","FONT"); c.body=t; c.font=bpy.data.fonts.load("/home/claude/konzept/fonts/ttf/"+ZF,check_existing=True) if os.path.exists("/home/claude/konzept/fonts/ttf/"+ZF) else c.font; c.size=g; c.extrude=dick; c.align_x="CENTER"; c.align_y="CENTER"; c.resolution_u=2; o=bpy.data.objects.new("T",c); bpy.context.scene.collection.objects.link(o); o.location=(x,y,z); o.rotation_euler=dreh; bpy.context.view_layer.update(); me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); q=bpy.data.objects.new("T",me); q.matrix_world=o.matrix_world.copy(); bpy.data.objects.remove(o); bpy.context.scene.collection.objects.link(q); me.materials.clear(); me.materials.append(S[m]); return q
ZF="big-shoulders-display-latin-900-normal.ttf"
def unter(f,T):
    """Etwas bauen und dann als Ganzes verschieben, drehen, spiegeln."""
    vor=set(bpy.data.objects); f(); bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o not in vor: o.matrix_world=T@o.matrix_world
SPIEGEL=Matrix.Scale(-1,4,Vector((0,1,0)))
def beidseits(f): unter(lambda: f(1),Matrix.Identity(4)); unter(lambda: f(1),SPIEGEL)
ACHS={"x":Matrix.Rotation(PI/2,4,"Y"),"-x":Matrix.Rotation(-PI/2,4,"Y"),"y":Matrix.Rotation(-PI/2,4,"X")}
# ── Ausgeben ──
def sammeln(weite=.26):
    dg=bpy.context.evaluated_depsgraph_get(); V=[];Nn=[];St=[];Ka=[]
    for o in bpy.context.scene.objects:
        if o.type!="MESH": continue
        e=o.evaluated_get(dg); me=e.to_mesh(); 
        if not len(me.polygons): e.to_mesh_clear(); continue
        me.calc_loop_triangles(); w=np.array(o.matrix_world,np.float32); nw=np.linalg.inv(w[:3,:3]).T; sp=np.linalg.det(w[:3,:3])<0; s=[STOFF[m.name] for m in (o.data.materials or [])]
        co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",co); co=co.reshape(-1,3)@w[:3,:3].T+w[:3,3]; nl=np.empty(len(me.loops)*3,np.float32); me.corner_normals.foreach_get("vector",nl); nl=nl.reshape(-1,3)@nw.T; nl/=np.linalg.norm(nl,axis=1,keepdims=True)+1e-9
        lt=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get("loops",lt); vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get("vertex_index",vi); mi=np.empty(len(me.loop_triangles),np.int32); me.loop_triangles.foreach_get("material_index",mi); pi=np.empty(len(me.loop_triangles),np.int32); me.loop_triangles.foreach_get("polygon_index",pi)
        fl=np.empty(len(me.polygons),np.float32); me.polygons.foreach_get("area",fl)
        if sp: lt=lt.reshape(-1,3)[:,::-1].ravel()
        p=co[vi[lt]]; q=p.reshape(-1,3,3); lg=np.max(np.linalg.norm(q-np.roll(q,1,1),axis=2),1); hh=2*fl[pi]/np.maximum(lg,1e-6)      # Hoehe der Flaeche ueber ihrer laengsten Kante: schmal heisst Fase
        Ka.append(np.repeat((hh<.0085)&(lg>.006),3)); V.append(p); Nn.append(nl[lt]); St.append(np.repeat(np.array(s)[np.clip(mi,0,len(s)-1)],3)); e.to_mesh_clear()
    V=np.concatenate(V).astype(np.float32); Nn=np.concatenate(Nn).astype(np.float32); St=np.concatenate(St).astype(np.uint8); Ka=np.concatenate(Ka); f=np.linalg.norm(np.cross(V[1::3]-V[::3],V[2::3]-V[::3]),axis=1)>1e-9; f=np.repeat(f,3); V,Nn,St,Ka=V[f],Nn[f],St[f],Ka[f]
    t=BVHTree.FromPolygons(V.tolist(),[(i,i+1,i+2) for i in range(0,len(V),3)]); r=np.random.default_rng(1); d=r.normal(size=(24,3)); d/=np.linalg.norm(d,axis=1,keepdims=True); q=np.concatenate([np.round(V*260),np.round(Nn*4)],1).astype(np.int32); _,ix,inv=np.unique(q,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); a=np.empty(len(ix),np.float32)
    for k,i in enumerate(ix):
        n=Nn[i]; w=d*np.sign(d@n)[:,None]+n*.35; w/=np.linalg.norm(w,axis=1,keepdims=True); p=Vector(V[i]+n*.0022); tr=0
        for w_ in w:
            h=t.ray_cast(p,Vector(w_),weite)
            if h[0] is not None: tr+=1-h[3]/weite*.7
        a[k]=max(.08,1-tr/24*1.15)
    return V,Nn,a[inv],St,Ka
RAUS=[]; STROM=[]
def punkte():
    """Leuchtpunkte und Schlote des Bauteils: dort malt der Browser Schein und Rauch."""
    L=[];Q=[]
    for o in bpy.context.scene.objects:
        if o.type!="MESH" or not o.data.materials: continue
        m=o.data.materials[0].name; e=m=="energie" or (m=="glut" and "ra" not in o) or "gl" in o
        if not e and "ra" not in o: continue
        c=np.array([list(o.matrix_world@v.co) for v in o.data.vertices]); mi=(c.min(0)+c.max(0))/2; g=float(np.linalg.norm(c.max(0)-c.min(0)))/2
        if "ra" in o: Q.append([round(float(x),3) for x in mi]+[round(o["ra"],3)])
        elif g>.004: L.append([round(float(x),3) for x in mi]+[round(g,3),0 if m=="energie" else 1 if m=="glut" else 2])
    L.sort(key=lambda q:-q[3]); M=[]
    for q in L:                                                     # nahe beieinander heisst ein Schein
        if all(math.dist(q[:3],w[:3])>.6*max(q[3],w[3]) or q[4]!=w[4] for w in M): M.append(q)
    return M[:9],Q
def delta(a): a=a.astype(np.int64); d=np.diff(a,axis=0,prepend=np.zeros((1,)+a.shape[1:],np.int64)); return d
def teil(name,f,*a):
    """Bauteil bauen, Ecken zusammenfassen und als Differenzen ablegen: gepackt bleibt davon ein Drittel."""
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
    teile.leeren(); random.seed(4); f(*a); bpy.context.view_layer.update(); gl,ra=punkte(); V,Nn,A,St,Ka=sammeln(); fest=(St==0)|(St==3)|(St==15)|(St==1); Ka=Ka&fest
    q=np.concatenate([np.round(V*8192),np.round(Nn*40),np.round(A*20)[:,None],St[:,None],Ka[:,None]],1).astype(np.int32); _,ix,inv=np.unique(q,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); assert len(ix)<65536,(name,len(ix))
    p=np.round(V[ix]*16384).astype(np.int32); n=np.round(Nn[ix]*127).astype(np.int32); i=inv.astype(np.int32)
    STROM.append(np.concatenate([((delta(p[:,k])+32768)%65536-32768).astype("<i2").view(np.uint8) for k in range(3)]+[n[:,k].astype(np.int8).view(np.uint8) for k in range(3)]+[np.round(A[ix]*255).astype(np.uint8),St[ix],np.where(Ka[ix],0,127).astype(np.uint8)]+[((delta(i)+32768)%65536-32768).astype("<i2").view(np.uint8)]).tobytes()); 
    RAUS.append(dict(n=name,v=len(ix),i=len(i),z=[round(float(V[:,2].min()),3),round(float(V[:,2].max()),3)],b=round(float(np.abs(V[:,:2]).max()),3),**({"gl":gl} if gl else {}),**({"ra":ra} if ra else {}))); print(name,len(ix),"Ecken",len(i)//3,"Dreiecke",V.min(0).round(2),V.max(0).round(2),flush=True)
def schreiben(pfad,extra):
    kopf=dict(t=RAUS,**extra); roh=b"".join(STROM); g=gzip.compress(roh,9); json.dump(dict(v=2,kopf=kopf,d=base64.b64encode(g).decode()),open(pfad,"w"),separators=(",",":")); print("roh",len(roh)//1024,"KB, gepackt",len(g)//1024,"KB, Datei",__import__("os").path.getsize(pfad)//1024,"KB")
