"""Wo an jedem Gestell was sitzt. Dieselben Zahlen liest spaeter der Browser."""
def g(n,kopf,arm,ruecken,schulter,hoch,beine,**k): return dict(n=n,kopf=kopf,arm=arm,ruecken=ruecken,schulter=schulter,hoch=hoch,beine=beine,**k)
B=lambda x,y,z,l1,l2,fh,fz,knie,schritt,hub,phase,w=0,teile=(): dict(x=x,y=y,z=z,l1=l1,l2=l2,fh=fh,fz=fz,knie=knie,schritt=schritt,hub=hub,phase=phase,w=w,teile=list(teile))
import math
r=math.radians
GESTELL=[
 g("c0",(.100,0,.812,1.05),(0,.236,.742,1.0),(-.118,0,.836,1.0),(0,.246,.762,1.0),1.0,[B(-.008,.114,.415,.185,.190,.055,.010,1,.135,.055,0,0,("k_schenkel","k_wade","k_fuss"))],tief=.045,schwank=.030),
 g("c1",(.200,0,.622,.95),(.055,.130,.668,.80),(-.105,0,.760,.72),(.055,.152,.712,.74),1.0,[B(-.020,.150,.560,.30,.30,.040,.020,-1,.170,.075,0,0,("l_schenkel","l_wade","l_fuss"))],tief=.030,schwank=.022),
 g("c2",(.285,0,.318,.95),(.150,.222,.340,.72),(-.030,0,.412,.95),(.150,.238,.386,.68),.62,[B(.205*1.08*math.cos(r(a)),.205*math.sin(r(a)),.300,.22,.40,.0,f,1,.085,.060,p,r(a),("s_schenkel","s_wade")) for a,f,p in ((38,.300,0),(90,.285,.5),(142,.300,0))],tief=.012,schwank=.010,quer=1),
 g("c3",(.338,0,.512,1.42),(.120,.222,.604,.85),(-.090,0,.722,1.0),(.120,.232,.634,.92),.80,[B(.200,.152,.388,.185,.180,.050,.0,-1,.095,.045,0,0,("b_schenkel","b_wade","b_fuss")),B(-.220,.152,.388,.185,.180,.050,-.010,1,.095,.045,.5,0,("b_schenkel","b_wade","b_fuss"))],tief=.014,schwank=.012),
 g("c4",(.118,0,.600,1.0),(0,.156,.590,.85),(-.110,0,.672,.90),(0,.180,.652,.80),.80,[],tief=0,schwank=.006,ketten="c4_ketten"),
]
