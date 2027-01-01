/* Der Krieg um den Planeten: Orte, Seiten, Verbaende und der Mech, der ueber die Karte laeuft. Alles Beispielwerte fuer den Entwurf. */
"use strict";
const RF = (() => {
  /* ── Die Welt ─────────────────────────────────────────────────── */
  const NAMEN = {1:"Trichterfeld",2:"Ockerküste",3:"Aschewald",4:"Staubtal",5:"Salzkessel",6:"Rote Tafel",7:"Brandmauer",8:"Westhafen",9:"Kap Brand",10:"Werftbucht",11:"Glutpass",12:"Schrottmark",13:"Südriegel",14:"Dünenmeer",15:"Ostpforte",16:"Grauwacht",17:"Schneefeld",18:"Eisrand",19:"Firnpass",20:"Weißes Tor",21:"Polstation",22:"Nebelfjord",23:"Kaltwerk",24:"Flusstal",25:"Moorland",26:"Heerstraße",27:"Schilfmeer",28:"Deichland",29:"Stellung",30:"Nordforst",31:"Hochofen",32:"Kanalstadt",33:"Rauchküste",34:"Walzwerk",35:"Chorwerk",36:"Antennenwald",37:"Sinterhafen",38:"Sendemast Nord",39:"Kraterküste",40:"Schlackensee",41:"Eisenfriedhof",42:"Nordhalde",43:"Trichterkranz",44:"Kesselgrund",45:"Wrackfeld",63:"Arena"};
  const SEITE = { W: ["Freie Werften", [236, 172, 66]], K: ["Die Kolonne", [226, 74, 40]], C: ["Der Chor", [56, 206, 188]], N: ["Niemand", [176, 164, 142]], U: ["Unbekannt", [92, 88, 82]] };
  const NACHBAR = {18:[21,19,17,30],21:[18,20,19,23],20:[21,16,23,22],19:[21,18,23,17],16:[20,22],23:[20,21,19,22],17:[18,19],30:[18,25,26],22:[16,20,23,31],25:[30,26,24],31:[22,38,35],26:[30,25,24,15,27],24:[25,26,27,28],38:[31,35,33],15:[26,14,27,4,6],9:[14,2,11,3],14:[9,15,11,4],2:[9,10,3],27:[26,24,28,15,29],35:[31,38,33,32,36],28:[24,27,29],33:[38,35,32,34],10:[2,3,8,12],11:[9,14,3,4,7],3:[2,9,11,10,12,7],32:[33,35,36,34,37],29:[27,28],36:[35,32,37,8],4:[14,11,15,6,7,1],34:[33,32,37],8:[10,36,12,37,5],6:[4,15,1],7:[11,3,4,12,1,13],12:[10,3,7,8,5,13],37:[32,34,36,8],1:[7,4,6,13,42],5:[8,12,13],13:[12,7,1,5],42:[1,43,39],43:[42,45,39],45:[43,40,39,41,44],39:[42,43,45,44],40:[45,41],41:[45,40,44],44:[39,45,41],63:[]};
  const BES = {}, gib = (f, l) => l.forEach(i => BES[i] = f); gib("W", [2,3,5,8,10,12,13,22,28,29,63]); gib("K", [1,4,6,14,15,39,40,41,42,43,44,45,9,11,7,26]); gib("C", [31,32,33,34,35,36,37,38,23]); gib("N", [16,17,18,19,20,21,24,25,27,30]);
  const EINSATZ = { 3:["Staubtal","Evakuierung","staubtal"],7:["Staubtal","Hügel","staubtal"],11:["Staubtal offen","Konvoi","staubtal_offen"],9:["Staubtal","Sturmlandung","staubtal"],4:["Staubtal","Schlacht","staubtal_offen"],1:["Staubtal","Sturmlandung","staubtal"],14:["Staubtal offen","Schlacht","staubtal_offen"],17:["Schneefeld","Versus","schneefeld"],24:["Flusstal","Schlacht","flusstal"],26:["Heerstraße","Überfall","heerstrasse"],29:["Stellung","Stellung","stellung"],32:["Kanalstadt","Schlacht","kanalstadt"],39:["Staubtal","Mechkönig","staubtal"],45:["Staubtal","Beutezug","staubtal"],63:["Arena","Autoball","arena"] };
  const ART = ["Schlacht","Hügel","Konvoi","Evakuierung","Beutezug","Sturmlandung"], JE = [[["Staubtal","staubtal"],["Staubtal offen","staubtal_offen"]],[["Schneefeld","schneefeld"]],[["Flusstal","flusstal"],["Heerstraße","heerstrasse"],["Stellung","stellung"]],[["Kanalstadt","kanalstadt"]],[["Staubtal","staubtal"],["Staubtal offen","staubtal_offen"]]];
  const OPER = [[26,"Überfall","Den Tross auf der Heerstraße stoppen.","Staubsturm, Sicht halbiert"],[24,"Schlacht","Über den Fluss, bevor Verstärkung kommt.","Nacht, nur Scheinwerfer"],[28,"Evakuierung","Alle zur Rampe, dann abheben.","Kein Funk, keine Kapseln"]];
  const WEGE = [["W",8,12],["W",10,3],["W",2,9],["W",3,11],["W",12,7],["W",13,7],["W",5,13],["W",13,29],["K",14,9],["K",4,11],["K",6,7],["K",1,7],["K",15,26],["K",42,1],["C",36,8],["C",38,22]];
  /* Verbaende: stand 0 gesichert, 1 nur vermutet, 2 angeschlagen; st = Staerke 1 bis 4 */
  const TYP = { panzer: "Panzer", jagd: "Jagdpanzer", wagen: "Panzerwagen", tross: "Tross", werfer: "Raketenwerfer", mech: "Mech", spule: "Spulenwagen" };
  const START = () => [
    ["w1","panzer","W",3,0,4,"1. Werftpanzer","Bereit zum Angriff."],["w2","wagen","W",12,0,3,"Späher Ost","Hält Ausschau nach Osten."],["w3","tross","W",10,0,2,"Tross Werftbucht","Bringt Munition an die Front."],["w4","panzer","W",13,0,3,"2. Werftpanzer","Deckt den Süden."],
    ["k1","panzer","K",7,0,3,"3. Panzerkolonne","Hat sich an der Brandmauer eingegraben."],["k2","jagd","K",11,0,4,"Jagdpanzer Glut","Sperrt den Glutpass."],["k3","mech","K",9,1,0,"Schwere Schritte","Spuren im Sand, etwas Großes. Niemand hat es gesehen."],["k4","werfer","K",4,0,3,"Werferzug Rot","Schießt aus dem Staubtal bis zur Front."],["k5","tross","K",6,1,0,"Lichter bei Nacht","Vermutlich ein Nachschubzug. Der Funk schweigt."],["k6","jagd","K",1,2,1,"Reste der 5. Kolonne","Ausgebrannt und zurückgezogen."],
    ["c1","spule","C",36,0,3,"Spule Vier","Lädt sich an den Antennen auf."],["c2","mech","C",32,1,0,"Störsignal","Etwas sendet aus der Kanalstadt."]].map(([id, typ, f, sek, stand, st, name, text]) => ({ id, typ, f, sek, stand, st, name, text }));
  const PLATZ = [[0.8, -7.5, 0], [8.4, -5.8, 20], [-7.4, -6.2, -18]];
  const W = {
    NAMEN, SEITE, NACHBAR, EINSATZ, OPER, TYP, SEK: {}, art: "solo", wahl: 7, OP: 0, hoer: [],
    FZ: { tag: 1, bes: { ...BES }, kampf: {}, frist: {}, feind: {}, von: {}, wort: "Nimm einen Sektor an der Front." }, BES, KAMPF: { 7: 54, 11: 38, 9: 21, 29: 72, 26: 45, 32: 12 }, dank: "", EINH: START(),
    bes(i) { return (W.art === "solo" ? W.FZ.bes : BES)[i] || "U"; }, kampf(i) { return (W.art === "solo" ? W.FZ.kampf : W.KAMPF)[i]; },
    einsatz(i) { if (EINSATZ[i]) return EINSATZ[i]; const l = JE[W.SEK[i] && W.SEK[i].k]; if (!l || !NAMEN[i]) return null; const c = l[i % l.length]; return [c[0], ART[(i * 5 + 2) % 6], c[1]]; },
    angreifbar(i) { return W.art === "koop" ? OPER.some(o => o[0] === i) : W.art !== "solo" ? !!W.einsatz(i) && W.bes(i) !== "U" : W.bes(i) === "W" ? !!W.FZ.kampf[i] : W.bes(i) !== "U" && (NACHBAR[i] || []).some(n => W.FZ.bes[n] === "W"); },
    zaehlen() { const z = { W: 0, K: 0, C: 0, N: 0 }; Object.values(W.art === "solo" ? W.FZ.bes : BES).forEach(f => z[f]++); return z; },
    wege() { if (W.art === "koop") return OPER.slice(1).map((o, k) => ["W", OPER[k][0], o[0]]); if (W.art === "welt") return WEGE; const l = Object.keys(W.FZ.frist).map(m => [W.FZ.bes[W.FZ.von[m]] === "W" ? "K" : W.FZ.bes[W.FZ.von[m]], W.FZ.von[m], +m]); if (W.bes(W.wahl) !== "W") (NACHBAR[W.wahl] || []).filter(q => W.FZ.bes[q] === "W").forEach(q => l.push(["W", q, W.wahl])); return l; },
    marken() { if (W.art === "koop") return OPER.map(o => o[0]); if (W.art === "welt") return [...new Set([...Object.keys(EINSATZ).map(Number), W.wahl])]; return [...new Set([...Object.keys(W.FZ.bes).map(Number).filter(W.angreifbar), W.wahl])]; },
    knopf(i) { const f = W.bes(i), k = W.kampf(i); if (W.art === "koop") return W.OP >= 3 ? "Operation neu beginnen" : "Landen"; if (W.art === "welt") return "Landen"; return f === "W" ? (k ? "Verteidigen" : "Hier ist es ruhig") : W.angreifbar(i) ? "Angreifen" : f === "U" ? "Unerforscht" : "Zu weit weg"; },
    waehle(i) { if (!i || !W.SEK[i] || i > 45 && i !== 63) return; W.wahl = i; W.melde("wahl"); },
    /* Neue Art waehlen: der Blick bleibt, ausgesucht wird, was gerade am naechsten vor einem liegt */
    setzeArt(a, mitte) { W.art = a; const l = a === "koop" ? [OPER[Math.min(W.OP, 2)][0]] : W.marken().filter(W.angreifbar); if (!l.includes(W.wahl) || a !== "koop") { const q = mitte ? l.map(i => [i, W.fern(i, mitte)]).sort((x, y) => x[1] - y[1])[0] : null; W.wahl = q ? q[0] : l[0] || 7; } W.melde("lage"); },
    fern(i, m) { const s = W.SEK[i], r = Math.PI / 180, a = Math.sin(s.lat * r) * Math.sin(m[1] * r) + Math.cos(s.lat * r) * Math.cos(m[1] * r) * Math.cos((s.lon - m[0]) * r); return Math.acos(Math.max(-1, Math.min(1, a))); },
    platz(e) { const g = W.EINH.filter(x => x.sek === e.sek), n = Math.max(0, g.indexOf(e)) % 3, s = W.SEK[e.sek], q = PLATZ[n]; let dr = q[2]; const z = (NACHBAR[e.sek] || []).find(m => W.FZ.bes[m] && (W.FZ.bes[m] === "W") !== (e.f === "W")); if (z) { const t = W.SEK[z]; dr += Math.atan2(t.lat - s.lat, t.lon - s.lon) * 57.3; } else dr += e.f === "W" ? 0 : 180; return { lon: s.lon + q[0] / Math.max(.5, Math.cos(s.lat / 57.3)), lat: s.lat + q[1], dreh: dr }; },
    melde(w) { W.hoer.forEach(f => f(w)); },
    spaehen(id) { const e = W.EINH.find(x => x.id === id); if (!e || e.stand !== 1) return; e.stand = 0; e.st = 2 + (e.id.charCodeAt(1) % 3); e.name = e.typ === "mech" ? (e.f === "C" ? "Chor-Läufer" : "Schwerer Mech") : e.typ === "tross" ? "Nachschubzug" : TYP[e.typ]; e.text = "Die Späher haben Sichtkontakt. Jetzt ist es sicher."; W.melde("lage"); },
    ergebnis(sieg, i) {
      const n = NAMEN[i], F = W.FZ;
      if (W.art === "welt") { W.KAMPF[i] = Math.min(100, (W.KAMPF[i] ?? 0) + 2); W.dank = `Deine Runde hat ${n} um 2 Punkte verschoben.`; if (W.KAMPF[i] >= 100) { delete W.KAMPF[i]; BES[i] = "W"; } }
      if (W.art === "koop") { W.OP++; if (W.OP >= 3) { OPER.forEach(o => BES[o[0]] = "W"); delete W.KAMPF[26]; } else W.wahl = OPER[W.OP][0]; }
      if (W.art === "solo") {
        const vor = F.bes[i], da = W.EINH.filter(e => e.sek === i && e.f !== "W"); F.tag++; let w;
        if (sieg) { F.bes[i] = "W"; delete F.kampf[i]; delete F.frist[i]; w = vor === "W" ? `${n} ist gehalten.` : `${n} gehört jetzt den Werften.`;
          for (const e of da) { const z = (NACHBAR[i] || []).filter(q => F.bes[q] === e.f); e.st = Math.max(0, (e.st || 2) - 2); if (!z.length || e.st < 1) W.EINH = W.EINH.filter(x => x !== e); else { e.sek = z[0]; e.stand = 2; e.text = `In ${n} geschlagen und nach ${NAMEN[z[0]]} geflohen.`; } }
          if (vor !== "W") { const m = W.EINH.filter(e => e.f === "W" && e.typ !== "tross").sort((a, b) => W.fern(i, [W.SEK[a.sek].lon, W.SEK[a.sek].lat]) - W.fern(i, [W.SEK[b.sek].lon, W.SEK[b.sek].lat]))[0]; if (m) { m.sek = i; m.text = `Hat ${n} genommen.`; } } }
        else { if (vor === "W") { F.bes[i] = F.feind[i] || "K"; delete F.kampf[i]; delete F.frist[i]; w = `${n} ist verloren.`; } else w = `Der Angriff auf ${n} ist gescheitert.`; const m = W.EINH.find(e => e.f === "W" && (e.sek === i || (NACHBAR[i] || []).includes(e.sek))); if (m) { m.stand = 2; m.st = Math.max(1, m.st - 1); m.text = `Vor ${n} schwer getroffen.`; if (m.sek === i && vor === "W") m.sek = (NACHBAR[i] || []).find(q => F.bes[q] === "W") || m.sek; } }
        for (const q in F.frist) if (--F.frist[q] <= 0) { F.bes[q] = F.feind[q]; delete F.kampf[q]; delete F.frist[q]; w += ` ${NAMEN[q]} ist gefallen, niemand kam.`; }
        const an = []; for (const q in F.bes) if (/[KC]/.test(F.bes[q])) for (const m of NACHBAR[q] || []) if (F.bes[m] === "W" && !F.kampf[m] && m !== i) an.push([+q, m]);
        if (F.tag % 2 === 0 && an.length && Object.keys(F.kampf).length < 2) { const [q, m] = an[Math.random() * an.length | 0]; F.kampf[m] = 60; F.frist[m] = 2; F.feind[m] = F.bes[q]; F.von[m] = q; w += ` ${SEITE[F.bes[q]][0]} greift ${NAMEN[m]} an.`; const e = W.EINH.filter(x => x.f === F.bes[q] && x.stand !== 2).sort((a, b) => W.fern(q, [W.SEK[a.sek].lon, W.SEK[a.sek].lat]) - W.fern(q, [W.SEK[b.sek].lon, W.SEK[b.sek].lat]))[0]; if (e) { e.sek = q; e.text = `Auf dem Weg nach ${NAMEN[m]}.`; } }
        F.wort = w; const l = Object.keys(F.bes).map(Number).filter(W.angreifbar); W.wahl = l.find(q => F.kampf[q]) || l.sort((a, b) => W.fern(a, [W.SEK[i].lon, W.SEK[i].lat]) - W.fern(b, [W.SEK[i].lon, W.SEK[i].lat]))[0] || W.wahl;
      }
      W.melde("ergebnis");
    },
  };
  /* ── Der Mech auf der Karte ─────────────────────────────────────
     Er steht in einem Sektor oder ist unterwegs. Ein Schritt von Sektor zu Sektor dauert im Entwurf wenige Sekunden. */
  W.FARBEN = [["Werftgelb", [190, 122, 38]], ["Rost", [140, 62, 32]], ["Kolonnenrot", [158, 34, 22]], ["Chorgruen", [32, 118, 108]], ["Oliv", [92, 96, 58]], ["Sand", [178, 150, 104]], ["Kreide", [196, 188, 170]], ["Schiefer", [70, 82, 92]], ["Nachtblau", [34, 52, 88]], ["Pflaume", [96, 44, 84]], ["Russ", [38, 36, 35]], ["Eisblau", [120, 160, 176]]].map(([t, f]) => ({ t: t.replace("gruen", "grün").replace("Russ", "Ruß"), f }));
  W.FRAKTION = [
    { t: "Freie Werften", k: "W", ff: [236, 172, 66], fm: 1, tuch: [.60, .34, .09], f: [0, 10], x: "Schrottler und Schweißer. Alles, was fährt, gehört wieder flott gemacht." },
    { t: "Die Kolonne", k: "K", ff: [200, 44, 28], fm: 2, tuch: [.42, .045, .025], f: [2, 10], x: "Marschieren, bis nichts mehr steht. Die meisten Panzer, das wenigste Brot." },
    { t: "Der Chor", k: "C", ff: [46, 176, 160], fm: 3, tuch: [.04, .30, .27], f: [3, 6], x: "Wer die Sendung hört, gehört dazu. Beste Technik, seltsamste Nächte." },
    { t: "Keine, nur wir", k: "F", ff: [206, 198, 180], fm: 0, tuch: [.42, .39, .33], f: [7, 5], x: "Kein Befehl, kein Sold, keine Fahne außer der eigenen." }];
  W.TEILE = {
    beine: { t: "Beine", o: [["Zwei Beine", "Läuft über jeden Graben."], ["Vier Beine", "Steht ruhig, auch wenn die Geschütze feuern."], ["Ketten", "Langsam, aber nichts bringt sie zum Stolpern."]] },
    auf: { t: "Aufbau", o: [["Werft", "Kran und Schornsteine. Hier wird repariert."], ["Turm", "Weite Sicht, der Funk reicht einen Sektor weiter."], ["Festung", "Zwei lange Rohre, die euch von oben decken."]] },
    seite: { t: "Seiten", o: [["Drehkanonen", "Halten den Landeplatz frei."], ["Greifer", "Heben schwere Beute an Bord."], ["Schilde", "Der Mech stellt sich vor euch."], ["Kapselrohre", "Schießen euch als Kapsel bis zu zwei Sektoren weit."]] },
    bug: { t: "Bug", o: [["Kartenhaus", "Die drei Fenster, durch die du gerade schaust."], ["Ramme", "Für Wände, die im Weg stehen."], ["Scheinwerfer", "Machen die Nacht unten zum Tag."]] } };
  W.MUSTER = ["Ohne", "Streifen", "Bauchbinde", "Warnstreifen", "Flecken"];
  const M = W.MECH = { name: "Grete", beine: 0, auf: 0, seite: 3, bug: 0, i1: 0, i2: 10, muster: 0, frak: 0, stuetze: true, sek: 10, ziel: 0, weg: [], bei: 0, je: 9, ankunft: 0 };
  W.mechBild = () => { const f = W.FRAKTION[M.frak]; return { beine: M.beine, auf: M.auf, seite: M.seite, bug: M.bug, f1: W.FARBEN[M.i1].f, f2: W.FARBEN[M.i2].f, muster: M.muster, ff: f.ff, fm: f.fm }; };
  /* Kuerzester Weg ueber Nachbarsektoren. Fremdes Gebiet kostet mehr, darum laeuft er lieber hinter der eigenen Front. */
  W.wegNach = z => { const D = { [M.sek]: 0 }, V_ = {}, offen = new Set([M.sek]); while (offen.size) { let a = null; for (const q of offen) if (a === null || D[q] < D[a]) a = q; offen.delete(a); if (a === z) break; for (const n of NACHBAR[a] || []) { const k = D[a] + 1 + (W.bes(n) === "W" || n === z ? 0 : 2.5); if (!(n in D) || k < D[n]) { D[n] = k; V_[n] = a; offen.add(n); } } } if (!(z in D)) return null; const w = [z]; while (w[0] !== M.sek) w.unshift(V_[w[0]]); return w; };
  W.schritte = z => { const w = W.wegNach(z); return w ? w.length - 1 : 99; };
  W.dauer = z => { const n = W.schritte(z); return n > 90 ? 0 : Math.max(0, n - (W.bes(z) === "W" ? 0 : .35)) * M.je; };
  /* Wie komme ich hin? jetzt: Mech steht da oder direkt an der Grenze; kapsel: Rohre reichen; marsch: erst laufen */
  W.reich = z => M.ziel ? (M.seite === 3 && W.schritteVon(M.sek, z) <= 2 ? "kapsel" : "laeuft") : M.sek === z || M.vor === z ? "jetzt" : M.seite === 3 && W.schritteVon(M.sek, z) <= 2 ? "kapsel" : "marsch";
  W.schritteVon = (a, z) => { let l = [a], n = 0; const da = new Set(l); while (l.length && n < 9) { if (l.includes(z)) return n; l = l.flatMap(q => NACHBAR[q] || []).filter(q => !da.has(q) && da.add(q)); n++; } return 9; };
  W.marsch = z => { const w = W.wegNach(z); if (!w || w.length < 2) return false; M.ziel = z; M.weg = w; M.bei = 0; M.vor = 0; W.melde("marsch"); return true; };
  W.halt = () => { if (!M.ziel) return; const i = Math.min(M.weg.length - 1, Math.round(M.bei)); M.sek = M.weg[i]; M.ziel = 0; M.weg = []; M.bei = 0; W.melde("halt"); };
  W.mechSchritt = dt => { if (!M.ziel) return; const n = M.weg.length - 1, fremd = W.bes(M.ziel) !== "W", ende = fremd ? n - .35 : n; M.bei = Math.min(ende, M.bei + dt / M.je); if (M.bei >= ende) { const z = M.ziel; if (fremd) { M.sek = M.weg[n - 1]; M.vor = z; } else M.sek = z; M.ziel = 0; M.letzter = M.weg; M.weg = []; M.bei = 0; W.melde("da"); } };
  W.rest = () => M.ziel ? Math.max(0, (M.weg.length - 1 - (W.bes(M.ziel) !== "W" ? .35 : 0) - M.bei) * M.je) : 0;
  W.start = START;
  return W;
})();
