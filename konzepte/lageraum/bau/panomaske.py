"""Maske zum Rundbild: Rot = vor dem Globus, Gruen = Himmel im Fenster, Blau = Fahnenstoff. Reine Strahlen, kein Rendern."""
import sys; sys.argv=["raum5","panomaske"]; sys.path.insert(0,"/home/claude/konzept/l5"); from raum5 import *
from mathutils.bvhtree import BVHTree
import time
s=szene(64,32,1); alles(); dg=bpy.context.evaluated_depsgraph_get(); V_=[];T=[];A_=[];n=0
for o in bpy.context.scene.objects:
    if o.type not in("MESH","CURVE","FONT") or o.name.startswith("Globus"): continue
    e=o.evaluated_get(dg); me=e.to_mesh()
    if me is None or not len(me.vertices): continue
    me.calc_loop_triangles(); c=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",c); w=np.array(o.matrix_world,np.float32); V_.append(c.reshape(-1,3)@w[:3,:3].T+w[:3,3]); t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get("vertices",t); T.append(t.reshape(-1,3)+n); n+=len(me.vertices)
    tuch=o.name.startswith("Fahne") or any(m and m.name.startswith("Fahnenstoff") for m in o.data.materials); A_.append(np.full(len(me.loop_triangles),1 if o.name.startswith("Himmel") else 2 if tuch else 0,np.uint8)); e.to_mesh_clear()
A_=np.concatenate(A_); print("Dreiecke",len(A_),"Himmel",(A_==1).sum(),"Fahne",(A_==2).sum(),flush=True); b=BVHTree.FromPolygons(np.concatenate(V_).tolist(),np.concatenate(T).tolist(),all_triangles=True)
B,H=2048,1024; M_=np.zeros((H,B,3),np.uint8); O=Vector((0,-3.40,1.70)); t0=time.time(); Gy=G.y; rc=b.ray_cast; A_=A_.tolist()
for j in range(int(H*.18),int(H*.86)):
    la=(.5-(j+.5)/H)*PI; cl=math.cos(la); sl=math.sin(la)
    for i in range(int(B*.18),int(B*.82)):
        lo=((i+.5)/B-.5)*2*PI; p,_,ix,di=rc(O,Vector((math.sin(lo)*cl,math.cos(lo)*cl,sl)))
        if p is None: continue
        a=A_[ix]
        if a==1: M_[j,i,1]=255
        elif a==2: M_[j,i,2]=255
        if a!=1 and p.y<Gy: M_[j,i,0]=255
np.save(RAUS+"maske_pano.npy",M_); print("fertig",round(time.time()-t0),"s",M_.reshape(-1,3).mean(0))
