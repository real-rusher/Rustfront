import sys,numpy as np; sys.path.insert(0,"/home/claude/konzept"); from agx import agx; from PIL import Image
raus=[]
for n in sys.argv[1:]:
    a=np.load(f"/home/claude/konzept/l5/roh/{n}.npy").astype(np.float32); al=a[...,3:4]; c=agx(a[...,:3],1.25); c=c*1+(1-al)*np.array([.75,.45,.25])*0.35; Image.fromarray((np.clip(c,0,1)*255).astype(np.uint8)).save(f"/home/claude/konzept/l5/roh/{n}.png")
