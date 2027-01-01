"""Ganzen Mech in Blender zusammenstecken und ansehen: schau6.py ziel.png "gestell,kopf,armL,armR,ruecken,schulter,gang[,drehung[,hoehe]]" ..."""
import sys,math; sys.path.insert(0,"/home/claude/konzept/l5"); import mw6; from mw6 import *; import mech6a as A, mech6b as Bb; from gestell6 import GESTELL
T_=Matrix.Translation; R_=lambda w,a: Matrix.Rotation(w,4,a)
def farben(f1,f2,en=(.10,.85,.75)):
    def m(n,c,me=0,ra=.5,e=0):
        x=S[n]; x.use_nodes=True; t=x.node_tree; t.nodes.clear(); o=t.nodes.new("ShaderNodeOutputMaterial"); p=t.nodes.new("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value=(*c,1); p.inputs["Metallic"].default_value=me; p.inputs["Roughness"].default_value=ra
        if e: p.inputs["Emission Color"].default_value=(*c,1); p.inputs["Emission Strength"].default_value=e
        elif n in("lack","zweit","warn"):
            bv=t.nodes.new("ShaderNodeBevel"); bv.samples=4; bv.inputs[0].default_value=.004; g=t.nodes.new("ShaderNodeNewGeometry"); d=t.nodes.new("ShaderNodeVectorMath"); d.operation="DOT_PRODUCT"; t.links.new(bv.outputs[0],d.inputs[0]); t.links.new(g.outputs["Normal"],d.inputs[1]); r=t.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position=.90; r.color_ramp.elements[1].position=.985; t.links.new(d.outputs["Value"],r.inputs[0]); mx=t.nodes.new("ShaderNodeMix"); mx.data_type="RGBA"; t.links.new(r.outputs[0],mx.inputs[0]); mx.inputs[6].default_value=(.52,.48,.42,1); mx.inputs[7].default_value=(*c,1); t.links.new(mx.outputs[2],p.inputs["Base Color"])
        t.links.new(p.outputs[0],o.inputs[0])
    m("lack",f1,.1,.48); m("zweit",f2,.1,.5); m("metall",(.20,.19,.18),.9,.42); m("blank",(.55,.53,.50),1,.25); m("dunkel",(.030,.028,.027),.4,.55); m("gummi",(.02,.02,.02),0,.8); m("messing",(.50,.30,.10),1,.32); m("holz",(.22,.12,.05),0,.7); m("glas",(.02,.04,.05),0,.08); m("licht",(1,.55,.18),e=5); m("glut",(1,.20,.03),e=6); m("energie",en,e=7); m("warn",(.55,.33,.03),0,.5); m("stoffbahn",(.5,.3,.1)); m("haut",(.4,.2,.1))
def bein(b,s,gang,tempo,wieg):
    ph=(gang+b["phase"]*2*PI+(PI if s else 0))%(2*PI)/(2*PI); st=1-ph/.6*2 if ph<.6 else -1+(ph-.6)/.4*2; he=0 if ph<.6 else math.sin((ph-.6)/.4*PI); hz=b["z"]+wieg
    vx=st*b["schritt"]*tempo; w=b["w"]
    if w: zx=b["fz"]+vx*math.cos(w); sy=-vx*math.sin(w)
    else: zx=b["fz"]+vx; sy=0
    zy=b["fh"]+he*b["hub"]*tempo; l1,l2=b["l1"],b["l2"]; dz=hz-zy; D=min(l1+l2-.002,math.hypot(zx,dz)); g=math.atan2(zx,dz); c=max(-1,min(1,(l1*l1+D*D-l2*l2)/(2*l1*D))); a1=g+b["knie"]*math.acos(c); kx,kz=math.sin(a1)*l1,-math.cos(a1)*l1; a2=math.atan2(zx-kx,dz+kz)
    q=math.atan2(sy,b["fz"]) if w else 0; M=(SPIEGEL if s else Matrix.Identity(4)); B_=M@T_((b["x"],b["y"],hz))@R_(w+q,"Z"); F_=M@T_((b["x"],b["y"],0))@R_(w+q,"Z")@T_((zx,0,zy)); return B_@R_(-a1,"Y"),B_@T_((kx,0,kz))@R_(-a2,"Y"),F_
def setz(name,T):
    f=getattr(Bb,name,None) if name[0] in "harp" and name!="ring" else None; f=f or getattr(A,name); unter(f,T)
def mech(c,k,al,ar,ru,sch,gang=None):
    G=GESTELL[c]; tempo=0 if gang is None else 1; gg=gang or 0; wieg=-G["tief"]*tempo+math.sin(gg*2)*.010*tempo; K_=T_((0,0,wieg))@R_(math.sin(gg)*G["schwank"]*tempo,"X"); setz(G["n"],K_); so=lambda q,s=1:T_((q[0],q[1],q[2]))@Matrix.Scale(q[3],4)
    setz("h%d"%k,K_@so(G["kopf"])); setz("r%d"%ru,K_@so(G["ruecken"])); setz("a%d"%al,K_@so(G["arm"])); setz("a%d"%ar,K_@SPIEGEL@so(G["arm"]))
    if sch<3: setz("p%d"%sch,K_@so(G["schulter"])); setz("p%d"%sch,K_@SPIEGEL@so(G["schulter"]))
    for b in G["beine"]:
        for s in(0,1): M=bein(b,s,gg,tempo,wieg); [setz(n,m) for n,m in zip(b["teile"],M)]
    if G.get("ketten"): setz(G["ketten"],Matrix.Identity(4))
FP=[((.48,.23,.045),(.045,.043,.042)),((.34,.045,.022),(.05,.048,.046)),((.055,.20,.18),(.30,.27,.21)),((.13,.145,.062),(.42,.22,.05)),((.10,.13,.17),(.45,.10,.04)),((.42,.38,.31),(.20,.055,.030))]
if __name__=="__main__":
    ziel=sys.argv[1]; import numpy as np; from PIL import Image; bilder=[]
    for nr,w in enumerate(sys.argv[2:]):
        v=w.split(","); q=[int(x) for x in v[:6]]; gang=None if len(v)<7 or v[6]=="-" else float(v[6]); dr=float(v[7]) if len(v)>7 else -38; ho=float(v[8]) if len(v)>8 else .22
        mw6.anfang(); farben(*FP[nr%len(FP)]); s=bpy.context.scene; s.render.resolution_x,s.render.resolution_y=640,640; s.cycles.samples=14; s.cycles.max_bounces=3; s.cycles.use_denoising=True; s.cycles.adaptive_threshold=.06; random.seed(4); mech(*q,gang)
        bpy.ops.mesh.primitive_plane_add(size=30); o=bpy.context.object; mt=bpy.data.materials.new("B"); mt.use_nodes=True; mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.14,.085,.045,1); mt.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.9; o.data.materials.append(mt)
        s.world.use_nodes=True; s.world.node_tree.nodes["Background"].inputs[0].default_value=(.10,.075,.055,1) if "Background" in s.world.node_tree.nodes else None; s.world.node_tree.nodes["Background"].inputs[1].default_value=1
        licht("AREA",(1.8,-1.6,2.4),(0,0,.5),75,(1,.80,.58),.9); licht("AREA",(-1.6,1.7,1.5),(0,0,.6),60,(.45,.75,1.0),.8); licht("AREA",(-1.4,-1.8,.7),(0,0,.4),14,(1,.5,.22),1.2)
        a=math.radians(dr); mz=.47 if q[0] not in(2,) else .32; d=2.75; kamera((math.cos(a)*d,math.sin(a)*d,mz+d*ho),(0.02,0,mz+.06),72 if q[0]!=2 else 76); p="/home/claude/konzept/l5/roh/q_%d.png"%nr; rendern(p); bilder.append(Image.open(p).convert("RGB"))
    n=len(bilder); sp=min(n,3); z=(n+sp-1)//sp; C=Image.new("RGB",(640*sp,640*z)); [C.paste(b,(640*(i%sp),640*(i//sp))) for i,b in enumerate(bilder)]; C.save(ziel)
