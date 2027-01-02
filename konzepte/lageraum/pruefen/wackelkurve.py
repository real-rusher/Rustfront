"""Misst, wie weit sich ein fester Punkt des Raums und der Horizont im Fenster beim Gehen auf dem Schirm bewegen. wackelkurve.py <gestell>"""
import sys,json; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; import numpy as np
g=int(sys.argv[1]) if len(sys.argv)>1 else 0; dienst("/home/claude/konzept/l5/web",8933)
with sync_playwright() as p:
    br,s=seite(p,1600,900,1); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8933/index.html#start/start"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000)
    r=s.evaluate("""(g)=>{const o=[];WU.staub=[];const A=GANGART[g];let gang=0,tempo=0;for(let i=0;i<60*14;i++){const dt=1/60,t=i*dt;const lauf=t>1&&t<11;tempo+=((lauf?1:0)-tempo)*Math.min(1,dt*(lauf?1.3:1.9));if(lauf||tempo>.02)gang+=dt*6.28318/A.takt*(.25+.75*tempo);WU.schritt(dt,gang,tempo,g,1);o.push([t,...WU.kamera,WU.welt.x,WU.welt.z,WU.welt.roll,WU.welt.nick,WU.welt.gier,WU.klirr,...WU.arm('start'),WU.pendel[0].x,WU.pendel[4].x,WU.staub.length,tempo])}return o}""",g); print(s.evaluate("window.__fehler")); br.close()
a=np.array(r); px=1100
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
f,ax=plt.subplots(4,1,figsize=(15,11),sharex=True); t=a[:,0]; ax[0].plot(t,a[:,1]*px/3.5,label="Kamera quer, Punkte"); ax[0].plot(t,a[:,2]*px/3.5,label="Kamera hoch"); ax[0].plot(t,a[:,3]*px,label="nicken"); ax[0].plot(t,a[:,4]*600,label="rollen am Rand"); ax[0].legend(); ax[0].grid()
ax[1].plot(t,np.degrees(a[:,8]),label="Horizont kippt (Grad)"); ax[1].plot(t,np.degrees(a[:,9]),label="Horizont hoch (Grad)"); ax[1].plot(t,np.degrees(a[:,10]),label="gieren"); ax[1].legend(); ax[1].grid()
ax[2].plot(t,a[:,12],label="Geraet quer px"); ax[2].plot(t,a[:,13],label="hoch px"); ax[2].plot(t,np.degrees(a[:,14])*10,label="Drehung x10 Grad"); ax[2].legend(); ax[2].grid()
ax[3].plot(t,a[:,15]*195,label="Kette cm"); ax[3].plot(t,a[:,16]*150,label="Lampe cm"); ax[3].plot(t,a[:,17]/20,label="Staub/20"); ax[3].plot(t,a[:,18]*4,label="tempo x4"); ax[3].legend(); ax[3].grid(); plt.tight_layout(); plt.savefig("/home/claude/konzept/l5/roh/x1.png",dpi=70)
i=(t>3)&(t<10.5); print("groesster Ausschlag im Raum px:",round(float(np.max(np.abs(a[i,2]*px/3.5)+np.abs(a[i,3]*px))),1),"Horizont Grad:",round(float(np.degrees(np.max(np.abs(a[i,8])))),2))
