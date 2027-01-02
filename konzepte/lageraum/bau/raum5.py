"""Rendert die Ansichten des Kartenraums. Aufruf: raum5.py <ansicht> [v|m]   v = Vorschau, m = mittel"""
import sys, os, json, time
sys.path.insert(0,"/home/claude/konzept/l5"); from bau import *
import numpy as np
WAS=sys.argv[1]; Q=sys.argv[2] if len(sys.argv)>2 else ""; RAUS="/home/claude/konzept/l5/roh/"; os.makedirs(RAUS,exist_ok=True)
g_=lambda x: x*PI/180
# Plaetze: Ort, Drehung
PL=dict(term=((-2.95,4.05,0),g_(19)),funk=((-3.95,0.30,0),g_(90)),bank=((3.50,1.95,0),g_(-50)),schott=((0,-4.86,0),g_(180)),fern_l=((-1.275,-.64,0),g_(30)),fern_p=((0,-1.42,0),0.0))
def welt(platz,p): (o,w)=PL[platz]; return Matrix.Translation(o)@Matrix.Rotation(w,4,"Z")@Vector(p)
def blick(ort,ziel,l,r,u,o,ppt,schaerfe=None,blende=2.8): return dict(ort=Vector(ort),ziel=Vector(ziel),f=(l,r,u,o),ppt=ppt,s=schaerfe,bl=blende)
A=dict(
 start=blick((0,-3.40,1.70),(0,3,1.70),-1.02,.90,-.92,.60,1260,5.2,1.6),
 karte=blick((-.30,-1.95,2.00),(-.02,1.7,1.62),-1.02,.64,-.96,.46,1500,2.9,2.8),
 term_a=blick(welt("term",(0,-1.12,1.33)),welt("term",(0,0,1.262)),-.80,.80,-.74,.64,1300,1.1,5),
 term_b=blick(welt("term",(0,-1.22,1.50)),welt("term",(0,0,1.46)),-.80,.80,-.74,.64,1300,1.25,5),
 funk=blick(welt("funk",(0,-1.42,1.60)),welt("funk",(0,0,1.50)),-.80,.80,-.72,.66,1300,1.5,5),
 bank=blick(welt("bank",(-.02,-2.02,1.66)),welt("bank",(-.02,0,1.60)),-.86,.72,-.80,.50,1400,2.2,4),
 fenster=blick((0,3.10,2.15),(0,5.42,2.21),-1.40,1.40,-.78,.80,960,2.6,8),
 schott=blick(welt("schott",(.02,-2.02,1.62)),welt("schott",(.02,0,1.58)),-.84,.84,-.66,.64,1300,2.1,4),
)
def szene(b,h,proben):
    s=neu(b,h,proben,durchsichtig=True); random.seed(11); s.render.image_settings.file_format="OPEN_EXR"; s.render.image_settings.color_depth="16"; s.render.image_settings.color_mode="RGBA"; s.cycles.adaptive_threshold=.03; s.cycles.max_bounces=5; s.cycles.glossy_bounces=3; s.cycles.use_guiding=False; s.cycles.sample_clamp_indirect=4
    s.render.use_persistent_data=False; s.cycles.use_light_tree=False; s.world.node_tree.nodes["Background"].inputs[0].default_value=(.006,.008,.012,1); return s
ERG={}
def draussen():
    """Blick durchs Bullauge: Staubhimmel, Berge und eine Ruine im Dunst."""
    n=Netz("Draussen"); o=n.k("ShaderNodeSeparateXYZ"); n.l(n.ort("Object"),o.inputs[0]); x,z=o.outputs[0],o.outputs[1]
    def berg(sk,h,st,s): q=n.k("ShaderNodeTexNoise"); q.noise_dimensions="1D"; q.inputs["Scale"].default_value=sk; q.inputs["Detail"].default_value=5; n.l(n.rech("ADD",x,s),q.inputs["W"]); return n.rech("LESS_THAN",z,n.rech("ADD",n.rech("MULTIPLY",n.rech("SUBTRACT",q.outputs[0],.5),st),h))
    c=n.k("ShaderNodeValToRGB"); el=c.color_ramp.elements; el[0].position=.30; el[0].color=(1.,.52,.20,1); el[1].position=.85; el[1].color=(.42,.20,.10,1); n.l(n.rech("ADD",n.rech("MULTIPLY",z,3.),.5),c.inputs[0]); f=c.outputs[0]
    f=n.misch(berg(7,-.015,.16,3.1),f,(.55,.25,.10)); f=n.misch(berg(11,-.055,.12,8.3),f,(.25,.105,.045)); f=n.misch(berg(5,-.105,.05,1.7),f,(.075,.032,.016)); e=n.k("ShaderNodeEmission"); n.l(f,e.inputs[0]); e.inputs[1].default_value=1.05; n.l(e.outputs[0],n.raus.inputs[0]); return n.m
def bullauge():
    """Im Bullauge dieselbe Landschaft wie im Bugfenster."""
    n=Netz("Bullauge"); im=n.k("ShaderNodeTexImage"); im.image=bpy.data.images.load(RAUS+"land_bullauge.png",check_existing=True); im.image.colorspace_settings.name="Linear Rec.709"; im.extension="EXTEND"; sx=n.k("ShaderNodeSeparateXYZ"); n.l(n.ort("Object"),sx.inputs[0]); cb=n.k("ShaderNodeCombineXYZ"); n.l(n.rech("ADD",n.rech("DIVIDE",sx.outputs[0],.34),.5),cb.inputs[0]); n.l(n.rech("ADD",n.rech("DIVIDE",sx.outputs[1],.34),.5),cb.inputs[1]); n.l(cb.outputs[0],im.inputs[0]); e=n.k("ShaderNodeEmission"); n.l(im.outputs[0],e.inputs[0]); e.inputs[1].default_value=1.05; n.l(e.outputs[0],n.raus.inputs[0]); return n.m
def alles():
    stoffe(); M["himmel_innen"]=bullauge() if os.path.exists(RAUS+"land_bullauge.png") else draussen()
    huelle(); wandlampen(); ERG["name_b"]=name_im_raum(); kartentisch(); haengelampe()
    # Globus: wirft Schatten, ist aber fuer die Kamera nur ein Loch
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R,location=G,segments=192,ring_count=96); o=bpy.context.object; o.name="Globus"; [setattr(p,"use_smooth",True) for p in o.data.polygons]
    n=Netz("GlobusLoch"); lp=n.k("ShaderNodeLightPath"); ho=n.k("ShaderNodeHoldout"); d=n.k("ShaderNodeBsdfPrincipled"); q=n.rausch(3.2,8,.6); n.l(n.misch(n.rampe(q,(.48,0.),(.52,1.)),(.03,.07,.07),(.30,.17,.075)),d.inputs["Base Color"]); d.inputs["Roughness"].default_value=.35; mx=n.k("ShaderNodeMixShader"); n.l(lp.outputs["Is Camera Ray"],mx.inputs[0]); n.l(d.outputs[0],mx.inputs[1]); n.l(ho.outputs[0],mx.inputs[2]); n.l(mx.outputs[0],n.raus.inputs[0]); o.data.materials.append(n.m); ERG["globus"]=o
    # Himmel hinter den Fenstern: fuer die Kamera ein Loch, sonst Licht
    n=Netz("Fensterlicht"); lp=n.k("ShaderNodeLightPath"); ho=n.k("ShaderNodeHoldout"); e=n.k("ShaderNodeEmission"); sx=n.k("ShaderNodeSeparateXYZ"); n.l(n.ort("Object"),sx.inputs[0]); c=n.k("ShaderNodeValToRGB"); el=c.color_ramp.elements; el[0].position=.36; el[0].color=(.42,.17,.065,1); el[1].position=.62; el[1].color=(1.,.66,.36,1); n.l(n.rech("ADD",n.rech("MULTIPLY",sx.outputs[1],.22),.5),c.inputs[0]); n.l(c.outputs[0],e.inputs[0]); e.inputs[1].default_value=3.2; mx=n.k("ShaderNodeMixShader"); n.l(lp.outputs["Is Camera Ray"],mx.inputs[0]); n.l(e.outputs[0],mx.inputs[1]); n.l((e if WAS.startswith(("pano","probe")) else ho).outputs[0],mx.inputs[2]); n.l(mx.outputs[0],n.raus.inputs[0])
    o=flaeche(0,6.9,3.0,18,9,n.m); o.name="Himmel"; o.visible_shadow=False
    # Einrichtung
    lp=None
    if WAS!="term_b": ERG["term"]=gruppe(terminal_tisch,*PL["term"])
    else: ERG["term"]=gruppe(terminal_wand,*PL["term"])
    ERG["funk"]=gruppe(funk,*PL["funk"]); ERG["bank"]=gruppe(werkbank,*PL["bank"]); ERG["schott"]=gruppe(schott,*PL["schott"])
    fahne(-2.42,4.78,4.97,.62,1.04,.05); fahne(2.42,4.78,4.97,.62,1.04,-.05); kram()
    # Kisten und Kleinkram
    for x,y,z,b,t,h,w,m in ((-3.6,-2.6,.25,.8,.6,.5,.2,"holz"),(-3.55,-2.55,.68,.6,.45,.34,-.1,"gruen"),(3.7,-1.2,.3,.9,.6,.6,-.15,"gruen"),(3.75,-1.15,.78,.6,.5,.34,.3,"holz"),(3.6,-2.6,.45,.7,.7,.9,.1,"beige"),(1.05,4.65,.25,.7,.45,.5,.05,"gruen"),(-1.05,4.7,.2,.6,.4,.4,-.1,"holz")):
        kasten(x,y,z,b,t,h,M[m],.015,dreh=(0,0,w)); [kasten(x,y,z+q*h*.32,b+.012,t+.012,.03,M["eisen"],.004,dreh=(0,0,w)) for q in (-1,1)]
    # Licht
    for cx,cy,lb,le in ((-2.45,5.24,1.6,58),(0,5.50,2.5,64),(2.45,5.24,1.6,58)): licht("AREA",(cx,cy,2.55),(cx*.5,0,.2),le,(1.,.56,.27),lb,2.1)
    licht("SUN",(0,0,0),(.27,-1,-.34),11,(1.,.50,.20),.03)
    licht("SPOT",(G.x-.95,G.y-3.05,4.55),(G.x-.06,G.y-.25,G.z+.10),720,(1.,.80,.54),.26,winkel=46)
    licht("SPOT",(G.x-.15,G.y-.35,3.58),(G.x-.15,G.y-.35,0),150,(1.,.72,.42),.12,winkel=150)
    licht("AREA",(0,-.8,5.4),(0,.4,0),120,(.50,.66,.95),4.5,5.5); licht("AREA",(3.9,-3.4,3.2),(.5,1,1.2),44,(.42,.62,.95),1.6)
    licht("AREA",(G.x,G.y-1.9,.10),(G.x,G.y-.5,1.),7,(1.,.34,.09),2.4,.3)
    bpy.context.view_layer.update()
def exr(name):
    p=RAUS+name+("_v" if Q=="v" else "_f" if Q=="f" else "")+".exr"; t=time.time(); rendern(p); im=bpy.data.images.load(p); b,h=im.size; a=np.empty(b*h*4,np.float32); im.pixels.foreach_get(a); np.save(p[:-4]+".npy",a.reshape(h,b,4)[::-1].astype(np.float16)); os.remove(p); print(name,b,h,"fertig",round(time.time()-t),"s",flush=True)
_netz={}
def netz():
    """Ein einziger Suchbaum aus allem im Raum, ohne Globus: sonst dauert jeder Strahl tausendmal so lang."""
    if "t" in _netz: return _netz["t"]
    from mathutils.bvhtree import BVHTree
    dg=bpy.context.evaluated_depsgraph_get(); V_=[];T=[];n=0; himmel=[]
    for o in bpy.context.scene.objects:
        if o.type not in("MESH","CURVE","FONT") or o.name.startswith("Globus"): continue
        e=o.evaluated_get(dg); me=e.to_mesh()
        if me is None or not len(me.vertices): continue
        me.calc_loop_triangles(); c=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",c); w=np.array(o.matrix_world,np.float32); V_.append(c.reshape(-1,3)@w[:3,:3].T+w[:3,3]); t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get("vertices",t); T.append(t.reshape(-1,3)+n); n+=len(me.vertices)
        if o.name.startswith("Himmel"): himmel=(sum(len(x) for x in T[:-1]),sum(len(x) for x in T))
        e.to_mesh_clear()
    V_=np.concatenate(V_); T=np.concatenate(T); _netz["t"]=(BVHTree.FromPolygons(V_.tolist(),T.tolist(),all_triangles=True),himmel); print("netz",len(T),flush=True); return _netz["t"]
def tiefe(a,name):
    """Abstand entlang der Blickrichtung im Raster, dazu wo man durchs Fenster schaut."""
    s,hi=netz(); l,r,u,o=a["f"]; m=kam.matrix_world; B=int(round((r-l)*230)); H=int(round((o-u)*230)); D=np.zeros((H,B),np.float32); W=np.zeros((H,B),np.uint8); q=m.to_3x3(); p0=m.translation.copy()
    for j in range(H):
        for i in range(B):
            x=l+i/(B-1)*(r-l); y=o-j/(H-1)*(o-u); d=q@Vector((x,y,-1)); L=d.length; p,n,ix,di=s.ray_cast(p0,d/L); D[j,i]=di/L if p is not None else 30; W[j,i]=2 if p is None or hi[0]<=ix<hi[1] else 0
    np.savez(RAUS+"tiefe_"+name+".npz",D=D,W=W); print("tiefe",name,B,H,round(float(D.min()),2),round(float(D.max()),2),flush=True)
def ausschnitt(a=None,ort=None):
    """Nur die Fenster neu rechnen: Rahmen um alles, was vom Bugfenster zu sehen ist."""
    s=bpy.context.scene.render; X=[];Y=[]
    for (x0,y0),(x1,y1) in BUG:
        for x,y in((x0,y0),(x1,y1)):
            for z in(1.22,4.42):
                for dy in(-.25,.65):
                    p=Vector((x,y+dy,z))
                    if a: d=kam.matrix_world.inverted()@p; l,r,u,o=a["f"]; \
                        (X.append(((d.x/-d.z)-l)/(r-l)),Y.append(((d.y/-d.z)-u)/(o-u))) if d.z<-.15 else None
                    else: d=p-Vector(ort); X.append(math.atan2(d.x,d.y)/(2*PI)+.5); Y.append(math.asin(d.z/d.length)/PI+.5)
    b=[max(0,min(1,v)) for v in(min(X)-.004,max(X)+.004,min(Y)-.006,max(Y)+.006)]; s.use_border=True; s.use_crop_to_border=False; s.border_min_x,s.border_max_x,s.border_min_y,s.border_max_y=b; json.dump(b,open(RAUS+"rahmen_"+WAS+".json","w")); print("Ausschnitt",[round(v,3) for v in b],flush=True)
def kamera5(a):
    l,r,u,o=a["f"]; k=kamera(a["ort"],a["ziel"],36/(r-l),a["s"],a["bl"]); k.data.sensor_fit="HORIZONTAL"; k.data.sensor_width=36; k.data.shift_x=(l+r)/2/(r-l); k.data.shift_y=(u+o)/2/(r-l); k.data.clip_start=.02; bpy.context.view_layer.update(); return k
if WAS in A:
    a=A[WAS]; l,r,u,o=a["f"]; f={"v":.30,"m":.6}.get(Q,dict(start=1.,karte=1.,fenster=1.).get(WAS,.76)); b,h=int(round((r-l)*a["ppt"]*f)),int(round((o-u)*a["ppt"]*f))
    szene(b,h,{"v":14,"m":14}.get(Q,12)); t=time.time(); alles(); print("gebaut",len(bpy.data.objects),round(time.time()-t),"s",flush=True); kam=kamera5(a)
    if Q=="f": ausschnitt(a)
    if Q!="v" or "t" in sys.argv: tiefe(a,WAS)
    # Masse fuer den Browser
    q=kam.matrix_world.to_3x3(); e=dict(ort=list(kam.matrix_world.translation),q=[list(q.col[0]),list(q.col[1]),list(q.col[2])],f=[l,r,u,o])
    v=lambda p: [round(c,4) for c in p]
    if WAS.startswith("term"): t_=ERG["term"]; e["schirm"]=dict(t_,m=v(welt("term",(0,t_["y"],t_["z"]))),x=v(welt("term",(1,0,0))-welt("term",(0,0,0))),n=v(welt("term",(0,-1,0))-welt("term",(0,0,0))))
    if WAS=="funk": t_=ERG["funk"]; e["skala"]=[v(welt("funk",(sx*t_["b"]/2,t_["y"],t_["z"]+sz*t_["h"]/2))) for sx,sz in ((-1,1),(1,1),(1,-1),(-1,-1))]
    if WAS.startswith("bank"):
        for n_,t_ in zip(("tafel","fach"),ERG["bank"]): e[n_]=[v(welt("bank",(t_["x"]+sx*t_["b"]/2,t_["y"],t_["z"]+sz*t_["h"]/2))) for sx,sz in ((-1,1),(1,1),(1,-1),(-1,-1))]
        e["teller"]=v(welt("bank",ERG["bank"][1]["teller"]))
    if WAS=="schott": t_=ERG["schott"]; e["schild"]=[v(welt("schott",(t_["x"]+sx*t_["b"]/2,t_["y"],t_["z"]+sz*t_["h"]/2))) for sx,sz in ((-1,1),(1,1),(1,-1),(-1,-1))]
    json.dump(e,open(RAUS+"mass_"+WAS+".json","w")); exr(WAS)
elif WAS.startswith("maske_"):
    """Genaue Masken: Rot = steht vor dem Globus, Gruen = Himmel im Fenster, Blau = Fahnenstoff."""
    ziel=WAS[6:]; WAS=ziel; a=A[ziel]; l,r,u,o=a["f"]; s=szene(int(round((r-l)*a["ppt"])),int(round((o-u)*a["ppt"])),24); alles(); kam=kamera5(a); Q=="f" and ausschnitt(a); kam.data.dof.use_dof=False; s.cycles.use_denoising=False; s.cycles.use_adaptive_sampling=False; s.cycles.max_bounces=0; s.world.node_tree.nodes["Background"].inputs[1].default_value=0
    for q in list(bpy.data.objects):
        if q.type=="LIGHT": bpy.data.objects.remove(q)
    for m in bpy.data.materials:
        if not m.node_tree: continue
        n=m.node_tree; n.nodes.clear(); ra=n.nodes.new("ShaderNodeOutputMaterial"); e=n.nodes.new("ShaderNodeEmission"); n.links.new(e.outputs[0],ra.inputs[0]); e.inputs[1].default_value=1
        if m.name.startswith("Fensterlicht"): e.inputs[0].default_value=(0,1,0,1)
        elif m.name.startswith("GlobusLoch"): e.inputs[0].default_value=(0,0,0,1)
        elif m.name.startswith("Fahnenstoff"): e.inputs[0].default_value=(0,0,1,1)
        else:
            g=n.nodes.new("ShaderNodeNewGeometry"); x=n.nodes.new("ShaderNodeSeparateXYZ"); n.links.new(g.outputs["Position"],x.inputs[0]); k=n.nodes.new("ShaderNodeMath"); k.operation="LESS_THAN"; n.links.new(x.outputs[1],k.inputs[0]); k.inputs[1].default_value=G.y; c=n.nodes.new("ShaderNodeCombineColor"); n.links.new(k.outputs[0],c.inputs[0]); n.links.new(c.outputs[0],e.inputs[0])
    exr("maske_"+ziel)
elif WAS=="pano" or WAS.startswith("probe"):
    ort,b,pr=dict(pano=((0,-3.40,1.70),3072,12),probe_globus=(tuple(G),1024,72),probe_bank=(tuple(welt("bank",(.5,-.25,1.55))),768,72),probe_vorn=((-.6,-2.4,1.7),768,72))[WAS]; f={"v":.35,"m":.6}.get(Q,.7 if WAS=="pano" else 1.0)
    s=szene(int(b*f),int(b*f/2),max(16,int(pr*(.4 if Q=="v" else 1)))); alles()
    ERG["globus"].visible_camera=False
    if WAS=="probe_globus": ERG["globus"].hide_render=True
    c=bpy.data.cameras.new("P"); c.type="PANO"; c.panorama_type="EQUIRECTANGULAR"; o=bpy.data.objects.new("P",c); bpy.context.collection.objects.link(o); o.location=ort; o.rotation_euler=(PI/2,0,0); s.camera=o; Q=="f" and ausschnitt(None,ort); exr(WAS)
    if WAS=="pano":
        s_,hi=netz(); B,H=512,256; D=np.zeros((H,B),np.float32)
        for j in range(H):
            for i in range(B):
                lo=(i/(B-1)-.5)*2*PI; la=(.5-j/(H-1))*PI; d=Vector((math.sin(lo)*math.cos(la),math.cos(lo)*math.cos(la),math.sin(la))); p,n,ix,di=s_.ray_cast(Vector(ort),d); D[j,i]=di if p is not None else 30
        np.savez(RAUS+"tiefe_pano.npz",D=D); json.dump(dict(ort=ort),open(RAUS+"mass_pano.json","w"))
elif WAS=="licht":
    # Licht auf dem Globus, je Richtung: Lampe einzeln, alles andere zusammen
    s=szene(64,64,160); alles(); s.render.film_transparent=False
    gl=ERG["globus"]; gl.data.materials.clear(); n=Netz("Weiss"); d=n.k("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value=(1,1,1,1); n.l(d.outputs[0],n.raus.inputs[0]); im=bpy.data.images.new("B",256,128,float_buffer=True); t=n.k("ShaderNodeTexImage"); t.image=im; n.t.nodes.active=t; gl.data.materials.append(n.m)
    # UV genau laengs/breiten: Laenge 0 = +Y (nach vorn), nach rechts positiv
    uv=gl.data.uv_layers.active or gl.data.uv_layers.new()
    for p in gl.data.polygons:
        us=[]
        for li in p.loop_indices: v=gl.data.vertices[gl.data.loops[li].vertex_index].co/R; us.append([math.atan2(v.x,v.y)/(2*PI)+.5,math.asin(max(-1,min(1,v.z)))/PI+.5,abs(v.z)>.9999])
        mx=max(u[0] for u in us if not u[2]); 
        for u in us:
            if not u[2] and mx-u[0]>.5: u[0]+=1
        mi=sum(u[0] for u in us if not u[2])/max(1,sum(1 for u in us if not u[2]))
        for li,u in zip(p.loop_indices,us): uv.data[li].uv=(mi if u[2] else u[0],u[1])
    bpy.ops.object.select_all(action="DESELECT"); gl.select_set(True); bpy.context.view_layer.objects.active=gl; s.cycles.use_denoising=False; s.cycles.diffuse_bounces=2; s.render.bake.margin=4
    spot=[o for o in bpy.data.objects if o.type=="LIGHT" and o.data.type=="SPOT" and o.data.energy>600]
    andere=[o for o in bpy.data.objects if o.type=="LIGHT" and o not in spot]; leucht_=[m for m in bpy.data.materials if m.node_tree and any(x.type=="EMISSION" for x in m.node_tree.nodes)]
    def backen(name,filter_):
        bpy.ops.object.bake(type="DIFFUSE",pass_filter=filter_); a=np.empty(256*128*4,np.float32); im.pixels.foreach_get(a); np.save(RAUS+name+".npy",a.reshape(128,256,4)[::-1,:,:3]); print(name,a.mean(),a.max(),flush=True)
    for o in spot: o.hide_render=True
    s.cycles.samples=512; backen("licht_rest",{"DIRECT","INDIRECT"})
    for o in spot: o.hide_render=False
    for o in andere: o.hide_render=True
    for m in leucht_:
        for x in m.node_tree.nodes:
            if x.type=="EMISSION": x.inputs[1].default_value=0
    s.world.node_tree.nodes["Background"].inputs[1].default_value=0; backen("licht_lampe",{"DIRECT"}); backen("licht_lampe_ind",{"INDIRECT"})
