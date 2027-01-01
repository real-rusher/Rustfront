"""Dieselbe Filmkurve wie im Browser (AgX), damit Hintergrund und Kugel zusammenpassen."""
import numpy as np
A=np.array([[.6274,.3293,.0433],[.0691,.9195,.0113],[.0164,.0880,.8956]],np.float32)
Z=np.array([[1.6605,-.5876,-.0728],[-.1246,1.1329,-.0083],[-.0182,-.1006,1.1187]],np.float32)
I=np.array([[.856627153,.0951212405,.0482516061],[.137318973,.761241991,.101439036],[.111898213,.0767994186,.811302368]],np.float32)
O=np.array([[1.12710058,-.110606643,-.0164939387],[-.141329763,1.15782370,-.0164939387],[-.141329763,-.110606643,1.25193641]],np.float32)
def agx(c,bel=1.0,kraft=1.18,satt=1.08):
    c=np.maximum(c[...,:3].astype(np.float32),0)*bel; c=c@A.T; c=c@I.T; c=np.log2(np.maximum(c,1e-10)); c=np.clip((c+12.47393)/16.5,0,1)
    x2=c*c; x4=x2*x2; c=15.5*x4*x2-40.14*x4*c+31.96*x4-6.868*x2*c+.4298*x2+.1191*c-.00232
    c=np.maximum(c,0)**kraft; l=(c@np.array([.2126,.7152,.0722],np.float32))[...,None]; c=l+(c-l)*satt
    c=c@O.T; c=np.maximum(c,0)**2.2; c=c@Z.T; c=np.clip(c,0,1); return np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055)
