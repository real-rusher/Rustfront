"""Schnelle Bauteile ohne bpy.ops: tausende Teile in Sekunden statt Minuten. Ersetzt die langsamen aus werk.py."""
import math, bpy
from mathutils import Vector, Euler, Matrix
import werk
def _obj(name,me,ort,dreh,mat,glatt=True):
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); o.location=ort; o.rotation_euler=dreh
    if glatt: me.polygons.foreach_set("use_smooth",[True]*len(me.polygons))
    if mat: me.materials.append(mat)
    return o
def _fase(o,w,seg,win=None):
    if w: m=o.modifiers.new("Fase","BEVEL"); m.width=w; m.segments=seg; m.limit_method="ANGLE"; m.harden_normals=False
    o.modifiers.new("N","WEIGHTED_NORMAL")
def kasten(x,y,z,bx,by,bz,mat=None,fase=0.012,dreh=(0,0,0),seg=3,name="Kasten"):
    a,b,c=bx/2,by/2,bz/2; me=bpy.data.meshes.new(name); me.from_pydata([(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)],[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]); o=_obj(name,me,(x,y,z),dreh,mat)
    if fase: _fase(o,min(fase,min(bx,by,bz)*.45),seg)
    else: me.polygons.foreach_set("use_smooth",[False]*6)
    return o
def rohr(x,y,z,r,l,mat=None,achse="Z",ecken=48,fase=0.006,name="Rohr"):
    vs=[]; h=l/2
    for s in (-h,h): vs+=[(math.cos(k*2*math.pi/ecken)*r,math.sin(k*2*math.pi/ecken)*r,s) for k in range(ecken)]
    fs=[(k,(k+1)%ecken,(k+1)%ecken+ecken,k+ecken) for k in range(ecken)]+[tuple(range(ecken-1,-1,-1)),tuple(range(ecken,2*ecken))]
    me=bpy.data.meshes.new(name); me.from_pydata(vs,[],fs); o=_obj(name,me,(x,y,z),{"Z":(0,0,0),"X":(0,math.pi/2,0),"Y":(math.pi/2,0,0)}[achse],mat); _fase(o,min(fase,r*.4,l*.4) if fase else 0,2); return o
def _rev(prof,ecken,name,ort,dreh,mat,zu=True):
    """Drehkoerper aus (r,z)-Profil."""
    vs=[(math.cos(k*2*math.pi/ecken)*r,math.sin(k*2*math.pi/ecken)*r,z) for r,z in prof for k in range(ecken)]; fs=[]
    for i in range(len(prof)-1): fs+=[(i*ecken+k,i*ecken+(k+1)%ecken,(i+1)*ecken+(k+1)%ecken,(i+1)*ecken+k) for k in range(ecken)]
    if zu: fs+=[tuple(range(ecken-1,-1,-1)),tuple(range((len(prof)-1)*ecken,len(prof)*ecken))]
    me=bpy.data.meshes.new(name); me.from_pydata(vs,[],fs); return _obj(name,me,ort,dreh,mat)
def kugel(x,y,z,r,mat,flach=1.0,ecken=32):
    n=ecken//2; p=[(max(1e-4,math.sin(math.pi*k/n))*r,-math.cos(math.pi*k/n)*r*flach) for k in range(n+1)]; return _rev(p,ecken,"Kugel",(x,y,z),(0,0,0),mat)
def kegel(x,y,z,r1,r2,h,mat,achse=(0,0,0),ecken=64,offen=False):
    if offen: d=.010; p=[(r1,-h/2),(r2,h/2),(max(1e-3,r2-d),h/2-d),(r1-d,-h/2),(r1,-h/2)]; o=_rev(p,ecken,"Kegel",(x,y,z),achse,mat,False)
    else: o=_rev([(r1,-h/2),(r2,h/2)],ecken,"Kegel",(x,y,z),achse,mat)
    e=o.modifiers.new("E","EDGE_SPLIT"); e.split_angle=math.radians(45); return o
_ringe={}
def ring(ort,r,dick,mat,dreh=(math.pi/2,0,0),ecken=96,flach=1.0):
    n=16 if dick<.03 else 24; vs=[]; fs=[]
    for i in range(ecken):
        a=i*2*math.pi/ecken
        for j in range(n): b=j*2*math.pi/n; q=r+dick*math.cos(b); vs.append((math.cos(a)*q,math.sin(a)*q,dick*math.sin(b)*flach))
    for i in range(ecken):
        for j in range(n): fs.append((i*n+j,((i+1)%ecken)*n+j,((i+1)%ecken)*n+(j+1)%n,i*n+(j+1)%n))
    me=bpy.data.meshes.new("Ring"); me.from_pydata(vs,[],fs); return _obj("Ring",me,ort,dreh,mat)
def flaeche(x,y,z,b,h,mat,dreh=(math.pi/2,0,0)):
    me=bpy.data.meshes.new("Flaeche"); me.from_pydata([(-b/2,-h/2,0),(b/2,-h/2,0),(b/2,h/2,0),(-b/2,h/2,0)],[],[(0,1,2,3)]); uv=me.uv_layers.new(); [setattr(uv.data[i],"uv",u) for i,u in enumerate(((0,0),(1,0),(1,1),(0,1)))]; return _obj("Flaeche",me,(x,y,z),dreh,mat,False)
_v={}
def _kopie(art,bau,ort,dreh,mass):
    if art not in _v or _v[art].name not in bpy.data.meshes: _v[art]=bau()
    o=bpy.data.objects.new(art,_v[art]); bpy.context.scene.collection.objects.link(o); o.location=ort; o.rotation_euler=dreh; o.scale=(mass,)*3; return o
def leeren(): _v.clear()
def niet(ort,r=0.03,mat=None,dreh=(math.pi/2,0,0)):
    def bau():
        n=12; pr=[(math.cos(k*math.pi/2/5),.55*math.sin(k*math.pi/2/5)) for k in range(6)]; pr[-1]=(1e-3,.55); vs=[(math.cos(k*2*math.pi/n)*q,math.sin(k*2*math.pi/n)*q,z) for q,z in pr for k in range(n)]; fs=[(i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k) for i in range(5) for k in range(n)]
        me=bpy.data.meshes.new("niet"); me.from_pydata(vs,[],fs); me.polygons.foreach_set("use_smooth",[True]*len(me.polygons)); me.materials.append(mat); return me
    return _kopie("niet"+(mat.name if mat else ""),bau,ort,dreh,r)
def schraube(ort,r=0.04,mat=None,dreh=(math.pi/2,0,0),w=0.0):
    def bau():
        vs=[];fs=[]
        def zyl(n,pr):
            b=len(vs); vs.extend((math.cos(k*2*math.pi/n)*q,math.sin(k*2*math.pi/n)*q,z) for q,z in pr for k in range(n)); fs.extend((b+i*n+k,b+i*n+(k+1)%n,b+(i+1)*n+(k+1)%n,b+(i+1)*n+k) for i in range(len(pr)-1) for k in range(n)); fs.append(tuple(b+(len(pr)-1)*n+k for k in range(n)))
        zyl(24,[(1.45,0),(1.45,.2),(1.36,.26)]); zyl(6,[(1.0,.2),(1.0,.78),(.88,.92)]); me=bpy.data.meshes.new("schraube"); me.from_pydata(vs,[],fs); me.materials.append(mat); return me
    e=Euler(dreh).to_matrix()@Euler((0,0,w)).to_matrix(); return _kopie("schraube"+(mat.name if mat else ""),bau,ort,e.to_euler(),r)
