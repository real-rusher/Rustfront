import numpy as np, json, cv2, sys; sys.path.insert(0,"/home/claude/konzept"); from agx import agx
R="/home/claude/konzept/l5/roh/"; f32=np.float32
def lage(k,B,H):
    """Genau die Punkte, die Blender aus dem Rahmen macht (es schneidet in float32 ab)"""
    x0,x1=int(f32(k[0]/B)*f32(B)),int(f32(k[1]/B)*f32(B)); u0,u1=int(f32(1-k[3]/H)*f32(H)),int(f32(1-k[2]/H)*f32(H)); return x0,x1,H-u1,H-u0
ORD=["fahne_l","fahne_r","kette_r","kabel1","kabel5","kabel8","kabel2","kabel4","kabel7","kette_l","kabel3","kabel6","kabel9","lampe"]
def teile(ans):
    q=json.load(open(R+f"haenge_{ans}.json")); return q,[n for n in ORD if n in q["rahmen"]]
if __name__=="__main__":
    ans=sys.argv[1]; q,N=teile(ans); B,H=q["b"],q["h"]; k=json.load(open(R+f"grund_{ans}.json")); g=np.load(R+f"grund_{ans}.npy").astype(np.float32); i0,i1,j0,j1=lage(k,B,H); print(k,(i0,i1,j0,j1),g.shape); alt=np.load(R+ans+".npy",mmap_mode="r")[j0:j1,i0:i1].astype(np.float32); C=g.copy()
    for n in N:
        d=np.load(R+f"ding_{ans}_{n}.npy").astype(np.float32); x0,x1,y0,y1=lage(q["rahmen"][n]["k"],B,H); assert d.shape[:2]==(y1-y0,x1-x0),(n,d.shape,(x0,x1,y0,y1)); a=d[...,3:]; y=slice(y0-j0,y1-j0); x=slice(x0-i0,x1-i0); C[y,x,:3]=d[...,:3]+C[y,x,:3]*(1-a); C[y,x,3:]=a+C[y,x,3:]*(1-a)
    f=lambda a:(np.clip(agx(a[...,:3],1.25),0,1)*255).astype(np.uint8); A_,G_,Z=f(alt),f(g),f(C); D=np.clip(np.abs(A_.astype(int)-Z)*4,0,255).astype(np.uint8); cv2.imwrite(R+"x1.png",np.vstack([G_,Z,D])[...,::-1]); print("mittlere Abweichung",np.abs(A_.astype(int)-Z).mean())
