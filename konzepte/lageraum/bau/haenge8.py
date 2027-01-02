"""Alles, was im Raum haengt, als eigene Bilder: Lampe, Ketten, Fahnen, Kabel. Dazu der Raum ohne sie.
   Erst damit koennen sie schwingen, ohne dass der Schriftzug dahinter mitwabert. Aufruf: haenge8.py <start|karte> [schau|grund|maske|dinge|tiefe ...]"""
import sys; ANS=sys.argv[1]; WASALLES=sys.argv[2:] or ["grund","maske","dinge","tiefe"]; sys.argv=["raum5.py",ANS]
sys.path.insert(0,"/home/claude/konzept/l5"); q_=open("/home/claude/konzept/l5/raum5.py").read(); exec(q_.split("if WAS in A:")[0]); import bau, pickle
H={}                                                                 # Name -> Liste der Objekte
_k0=bau.kabel; _nr=[0]; KAB=[]
def _kabel(p,r=.03,mat=None,*a,**k):
    o=_k0(p,r,mat,*a,**k)
    if len(p)==3 and p[0][2]>4.5 and abs(p[2][1]-p[0][1]-1.6)<1e-4: _nr[0]+=1; n="kabel%d"%_nr[0]; H[n]=[o if o is not None else bpy.context.scene.collection.objects[-1]]; KAB.append([list(x) for x in p])
    return o
bau.kabel=_kabel
_h0=haengelampe
def _lampe(): vor=set(bpy.data.objects); _h0(); H["lampe"]=[o for o in bpy.data.objects if o not in vor and o.type!="LIGHT"]
haengelampe=_lampe
def sammeln():
    H["fahne_l"]=[o for o in bpy.data.objects if o.name.startswith("Fahne") and o.location.x<0]; H["fahne_r"]=[o for o in bpy.data.objects if o.name.startswith("Fahne") and o.location.x>0]
    for n,x,y in(("kette_r",2.9,4.3),("kette_l",-1.9,3.6)): H[n]=[o for o in bpy.data.objects if o.type in("MESH","CURVE") and abs(o.matrix_world.translation.x-x)<.02 and abs(o.matrix_world.translation.y-y)<.02 and o.matrix_world.translation.z>2.9 and max(o.dimensions)<.2]
def kasten_im_bild(objs,a,rand=10):
    """Rahmen im Bild (Punkte): i0,i1,j0,j1"""
    l,r,u,o=a["f"]; m=kam.matrix_world.inverted(); X=[];Y=[];T=[]; dg=bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        e=ob.evaluated_get(dg); me=e.to_mesh()
        for v in me.vertices:
            p=m@(ob.matrix_world@v.co)
            if p.z<-.1: X.append(p.x/-p.z); Y.append(p.y/-p.z); T.append(-p.z)
        e.to_mesh_clear()
    if not X: return None
    B,HH=bpy.context.scene.render.resolution_x,bpy.context.scene.render.resolution_y; i0,i1=(min(X)-l)/(r-l)*B-rand,(max(X)-l)/(r-l)*B+rand; j0,j1=(o-max(Y))/(o-u)*HH-rand,(o-min(Y))/(o-u)*HH+rand
    k=[max(0,int(i0)),min(B,int(i1)+1),max(0,int(j0)),min(HH,int(j1)+1)]; return (k,min(T),max(T)) if k[1]-k[0]>4 and k[3]-k[2]>4 else None
def rahmen(k):
    s=bpy.context.scene.render; B,HH=s.resolution_x,s.resolution_y; s.use_border=True; s.use_crop_to_border=True; s.border_min_x,s.border_max_x=k[0]/B,k[1]/B; s.border_min_y,s.border_max_y=1-k[3]/HH,1-k[2]/HH
def knips(name):
    p=RAUS+name+".exr"; t=time.time(); rendern(p); im=bpy.data.images.load(p); b,h=im.size; a=np.empty(b*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,b,4)[::-1].astype(np.float16); bpy.data.images.remove(im); os.remove(p); print(name,b,h,"fertig",round(time.time()-t),"s",flush=True); return a
a=A[ANS]; l,r,u,o=a["f"]; b,h=int(round((r-l)*a["ppt"])),int(round((o-u)*a["ppt"])); s=szene(b,h,12); alles(); sammeln(); kam=kamera5(a); print("gebaut",len(bpy.data.objects),{n:len(v) for n,v in H.items()},flush=True)
RA={n:kasten_im_bild(v,a) for n,v in H.items()}; RA={n:v for n,v in RA.items() if v}; [print("  ",n,v[0],round(v[1],2),round(v[2],2)) for n,v in RA.items()]
ALLE=[o for v in H.values() for o in v]; json.dump(dict(rahmen={n:dict(k=v[0],t=[v[1],v[2]]) for n,v in RA.items()},kabel=KAB,b=b,h=h),open(RAUS+f"haenge_{ANS}.json","w"))
if "schau" in WASALLES: sys.exit()
ganz=[min(v[0][0] for v in RA.values()),max(v[0][1] for v in RA.values()),min(v[0][2] for v in RA.values()),max(v[0][3] for v in RA.values())]
if "grund" in WASALLES:
    for o in ALLE: o.visible_camera=False
    ganz=[max(0,ganz[0]-16),min(b,ganz[1]+16),max(0,ganz[2]-16),min(h,ganz[3]+16)]; rahmen(ganz); np.save(RAUS+f"grund_{ANS}.npy",knips("grund_"+ANS)); json.dump(ganz,open(RAUS+f"grund_{ANS}.json","w")); [setattr(o,"visible_camera",True) for o in ALLE]
if "dinge" in WASALLES:                                              # jedes Ding ganz, auch dort, wo ein Rohr davor liegt; was davor liegt, steht in "vorn"
    fest=[o for o in bpy.context.scene.objects if o not in set(ALLE) and o.type not in("LIGHT","CAMERA")]
    for o in fest: o.visible_camera=False
    s.cycles.samples=24
    for n,(k,_,_) in RA.items():
        for o in ALLE: o.visible_camera=False
        for o in H[n]: o.visible_camera=True
        rahmen(k); np.save(RAUS+f"ding_{ANS}_{n}.npy",knips(f"ding_{ANS}_{n}"))
    for o in fest+ALLE: o.visible_camera=True
if "vorn" in WASALLES:
    """Wo etwas Festes vor dem Ding liegt: 1 = frei, 0 = verdeckt, mit RAND Punkten Luft rundherum, damit es auch beim Schwingen stimmt"""
    from mathutils.bvhtree import BVHTree; from scipy.ndimage import distance_transform_edt as dt
    RAND=20; l,r,u,ob_=a["f"]; h=bpy.context.scene.render.resolution_y; b=bpy.context.scene.render.resolution_x; halten={n:None for n in RA}; dg=bpy.context.evaluated_depsgraph_get()
    def baum(objs):
        V_=[];T=[];n=0
        for ob in objs:
            e=ob.evaluated_get(dg); me=e.to_mesh(); me.calc_loop_triangles(); w=ob.matrix_world; V_+=[w@v.co for v in me.vertices]; T+=[tuple(i+n for i in t.vertices) for t in me.loop_triangles]; n+=len(me.vertices); e.to_mesh_clear()
        return BVHTree.FromPolygons(V_,T,all_triangles=True)
    for n in RA: halten[n]=baum(H[n])
    for o in ALLE: o.hide_render=True; o.name="Haengt_"+o.name
    st=set(ALLE); alt=bpy.context.scene.objects
    for o in ALLE: bpy.context.scene.collection.objects.unlink(o) if o.name in bpy.context.scene.collection.objects else [c.objects.unlink(o) for c in list(o.users_collection)]
    bpy.context.view_layer.update(); _netz.clear(); S_,_=netz(); m=kam.matrix_world; q3=m.to_3x3(); p0=m.translation.copy()
    for n,(k,_,_) in RA.items():
        t=time.time(); x0,x1,y0,y1=k[0]-RAND,k[1]+RAND,k[2]-RAND,k[3]+RAND; hh,bb=(y1-y0)*2,(x1-x0)*2; I=np.zeros((hh,bb),np.float32); F=np.zeros((hh,bb),np.float32)
        for j in range(hh):
            ky=ob_-(y0+(j+.5)/2)/h*(ob_-u)
            for i in range(bb):
                d=q3@Vector((l+(x0+(i+.5)/2)/b*(r-l),ky,-1)); L=d.length; d=d/L; e=halten[n].ray_cast(p0,d)[3]; I[j,i]=e/L if e is not None else 0; e=S_.ray_cast(p0,d)[3]; F[j,i]=e/L if e is not None else 99
        ix=dt(I==0,return_distances=False,return_indices=True); D=I[ix[0],ix[1]]; f=(F>D-.03).astype(np.float32); f=f.reshape(hh//2,2,bb//2,2).mean((1,3)); np.save(RAUS+f"vorn_{ANS}_{n}.npy",f.astype(np.float16)); print("vorn",n,f.shape,"frei",round(float(f.mean()),3),round(time.time()-t),"s",flush=True)
if "maske" in WASALLES:
    import textwrap; t_=q_[q_.index("    ziel=WAS[6:]"):q_.index("elif WAS==\"pano\"")]; t_=textwrap.dedent(t_).replace("alles(); kam","alles(); sammeln(); [bpy.data.objects.remove(o) for v in H.values() for o in v]; kam").replace('exr("maske_"+ziel)','np.save(RAUS+"maske_"+ziel+"_ohne.npy",knips("maske_"+ziel+"_ohne"))'); WAS="maske_"+ANS; Q=""; H.clear(); KAB.clear(); _nr[0]=0; _netz.clear(); exec(t_); WAS=ANS
if "tiefe" in WASALLES and "maske" in WASALLES:
    _netz.clear(); bpy.context.view_layer.update(); tiefe(a,ANS+"_ohne")
elif "tiefe" in WASALLES:
    for o in ALLE: bpy.data.objects.remove(o)
    _netz.clear(); bpy.context.view_layer.update(); tiefe(a,ANS+"_ohne")
