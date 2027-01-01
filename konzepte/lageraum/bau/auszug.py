import os,sys,tempfile,json
w=tempfile.mkdtemp(); os.environ.update(APPDATA=w,XDG_CONFIG_HOME=w,HOME=w,SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",DUSTFRONT_OHNE_LADEN="1"); sys.path.insert(0,"/home/claude/rustfront"); os.chdir("/home/claude/rustfront")
import pygame
from dustfront import config as K, einstellungen as E, menues as M, ui
from dustfront.core import App
from dustfront.play import Spiel
app=App("test",None,headless=True); sp=Spiel(app,seed=5); app.schieben(sp)
def el(e):
    d=dict(a=type(e).__name__,n=getattr(e,"name",""),t=getattr(e,"text","") or getattr(e,"titel",""))
    for k in ("optionen","werte","liste","anzeige","beschriftung","namen","index","wert","an","von","bis","schritt","laenge","verdeckt"):
        if hasattr(e,k):
            v=getattr(e,k)
            if callable(v): continue
            try: json.dumps(v); d[k]=v
            except Exception: d[k]=str(v)[:200]
    return d
R={}
def nimm(n,f):
    try: s=f(); R[n]=[el(e) for e in s.elemente]; return s
    except Exception as ex: print("FEHLT",n,type(ex).__name__,ex); return None
for i,(t,k) in enumerate(M.SEITEN):
    if i!=M.SEITE_STEUERUNG: nimm("einst_"+k,lambda:M.Einstellungen(app,i))
nimm("steuerung",lambda:M.Steuerung(app)); nimm("anmeldung",lambda:M.Anmeldung(app)); nimm("ausruestung",lambda:M.Ausruestung(app)); nimm("pause",lambda:M.Pause(app,sp))
from dustfront import ladenseite,freundeseite,sitzung,schnellspiel,kinoseite,kosmetik_bearbeiten,musikstudio,lobby
nimm("shop",lambda:ladenseite.Shop(app)); nimm("freunde",lambda:freundeseite.Freunde(app)); nimm("beitreten",lambda:sitzung.LobbySuche(app)); nimm("schnell",lambda:schnellspiel.SchnellesSpiel(app)); nimm("kino",lambda:kinoseite.KinoSeite(app)); nimm("kosmetik",lambda:kosmetik_bearbeiten.KosmetikBearbeiten(app)); nimm("musik",lambda:musikstudio.MusikStudio(app))
json.dump(R,open("/home/claude/konzept/l5/auszug.json","w"),ensure_ascii=False,indent=0)
for k,v in R.items():
    print("==",k,len(v)); 
    for d in v[:60]: print("  ",json.dumps({a:b for a,b in d.items() if b not in ("",None)},ensure_ascii=False)[:230])
# ── zweiter Teil: die Daten hinter den Menues ──
from dustfront import regeln as RG, klassen as KL, laden, sequenz, art_figuren as AF
S={}
S["einst"]=[]
for i,(t,k) in enumerate(M.SEITEN):
    z=[]
    if i!=M.SEITE_STEUERUNG:
        for d in R["einst_"+k]:
            if d["a"] in("Reiter",) or d["n"] in("reset","zurueck"): continue
            q=dict(n=d["n"],t=d["t"].strip(),ein=d["t"].startswith("  "),h=" ".join(M.HILFE.get(d["n"],[])))
            if d["a"]=="Wahl": q.update(a="w",o=[str((d["anzeige"] or {}).get(o,(d["anzeige"] or {}).get(str(o),o))) for o in d["optionen"]],i=d["index"])
            elif d["a"]=="Schalter": q.update(a="s",i=int(bool(d["an"])))
            elif d["a"]=="Regler": q.update(a="r",i=d["wert"])
            else: q.update(a="k")
            z.append(q)
    else:
        for d in R["steuerung"]:
            if d["a"]=="Zeile": z.append(dict(n=d["n"],t=d["t"],a="t",i=E.belegung_text(app.opt.tasten.get(d["n"],[]))))
    S["einst"].append(dict(t=t,k=k,h=" ".join(M.HILFE.get("reiter_"+k,[])),z=z))
umf=None
S["modi"]=[]
karten=set()
from dustfront.regeln import vorgabe
modf=RG.NACH_NAME["modus"]; d0=vorgabe()
for m in modf.werte(d0,umf):
    d=vorgabe(modus=m)
    try: RG.modus_folgen(d,umf)
    except Exception as ex: print("folge",m,ex)
    e=set(f.schluessel for f in RG.sichtbar(d,False)); fl=[]
    for f in RG.sichtbar(d,True):
        q=dict(n=f.schluessel,t=f.name(d),ein=int(bool(f.einzug(d))),x=int(f.schluessel not in e),g=getattr(f,"gruppe",""))
        if f.schalter: q.update(a="s",i=int(bool(d[f.schluessel])))
        else:
            w=list(f.werte(d,umf)); j=d[f.schluessel]
            if j not in w: w=[j]+w
            q.update(a="w",o=[f.text(v,d,umf) for v in w],i=w.index(j))
        fl.append(q)
    S["modi"].append(dict(k=str(m),t=modf.text(m,d,umf),f=fl,kurz=RG.kurz(d,umf)))
S["klassen"]=[]
for k in [""]+list(K.KLASSEN):
    d=KL.daten(k); S["klassen"].append(dict(k=k,t=KL.name(k),x=d["text"],v=KL.vorteile(k),f=[[KL.FAEHIGKEIT_NAMEN.get(a,a.upper()),p,KL.FAEHIGKEIT_NUR.get(a,""),a] for a,p in (d.get("faehigkeit") or [])],p=[[K.PLATZ_NAMEN[p],list(KL.waffen_von(k,p))] for p in KL.plaetze_von(k)],w=list(KL.wuerfe_von(k))))
S["nahkampf"]=list(K.NAHKAMPF["waehlbar"])
S["waffen"]={}
for k,w in K.WAFFEN.items():
    x=[]
    if w.get("schaden"):
        n=int(w.get("geschosse",1) or 1); x.append(["Schaden","%d%s"%(round(w["schaden"])," x %d"%n if n>1 else "")])
    if w.get("radius") and w.get("art")=="wurf": x.append(["Radius",str(round(w["radius"]))])
    if w.get("takt"): x.append(["Schuss je Sekunde",("%.1f"%(1/max(.01,w["takt"]))).replace(".",",")])
    if w.get("magazin"): x.append(["Magazin",str(w["magazin"])])
    if w.get("nachladen"): x.append(["Nachladen",("%.1f s"%w["nachladen"]).replace(".",",")])
    if w.get("reichweite") and w.get("art")!="wurf": x.append(["Reichweite",str(round(w["reichweite"]))])
    S["waffen"][k]=dict(t=w["name"],x=x,b=int(os.path.exists("assets/menue/%s.jpg"%k)))
S["aussehen"]=[[k,AF.name_zeigen(k)] for k in [""]+AF.waehlbar()]
from dustfront import ladenseite as LS
S["shop"]=dict(reiter=[list(r) for r in LS.REITER],erkl=LS.ERKLAERUNG,angebote=["p_orbit","aschekoenig","discofieber","regenbogen","huehnerparade"],waren={},stufen=laden.L.get("stufen",{}))
for art in ("figur","spur","kapsel","auftritt","titel","paket"):
    for w in laden.waren_der_art(art):
        q=laden.ware(w); S["shop"]["waren"][w]={a:b for a,b in q.items() if isinstance(b,(str,int,float,list,tuple,dict))}|dict(art=art,preis_text=laden.coins(laden.preis(app.opt,w)))
S["shop"]["coins"]={k:v for k,v in laden.L.items() if k not in("waren","pakete","stufen") and isinstance(v,(str,int,float,list,tuple,dict))}
sequenz.laden(); S["kino"]=[dict(k=k,t=t,x=kinoseite.GRUPPE_TEXT.get(k,""),s=[]) for k,t in list(sequenz.GRUPPEN)+[("funk","FUNKBILDER")]]
for g in S["kino"]:
    try: g["s"]=[[getattr(sequenz.SZENEN[z] if isinstance(z,str) else z,"name",str(z)),getattr(sequenz.SZENEN[z] if isinstance(z,str) else z,"text","")] for z in sequenz.der_gruppe(g["k"])]
    except Exception as ex: print("kino",g["k"],ex)
sys.path.insert(0,"."); import rustfront_menu as RM
S["steuerung"]=RM.steuerung_zeilen(); S["schritte"]=RM.ERSTE_SCHRITTE; S["version"]=K.VERSION
S["info"]={}
for P in (RM.MainPage,RM.MultiplayerPage,RM.ExtrasPage):
    try:
        p=P(None); 
        for it in p.items:
            if getattr(it,"label",""): S["info"].setdefault(P.key,[]).append([it.label," ".join(getattr(it,"info",()) or ())])
    except Exception as ex: print("info",P,ex)
S["elemente"]=R
json.dump(S,open("/home/claude/konzept/l5/spiel_roh.json","w"),ensure_ascii=False,indent=0)
print("MODI",[ (m["k"],m["t"],len(m["f"])) for m in S["modi"]]); print("KARTEN",[f["o"] for f in S["modi"][0]["f"] if f["n"]=="karte"])
print("KL",[ (k["t"],[f[0] for f in k["f"]]) for k in S["klassen"]]); print("SHOP",{a:[(k,w.get("name"),w["preis_text"]) for k,w in S["shop"]["waren"].items() if w["art"]==a] for a in ("figur","spur","kapsel","auftritt","titel","paket")})
print("COINS",str(S["shop"]["coins"])[:900]); print("KINO",[(g["t"],len(g["s"]),g["s"][:3]) for g in S["kino"]]); print(S["info"]); print([ (f["t"],f["x"],f["g"]) for f in S["modi"][0]["f"]])
