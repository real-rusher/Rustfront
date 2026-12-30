// DUSTFRONT - Der Vermittler bei Cloudflare (seit 0.34.261)
// =========================================================
//
// Laeuft im kostenlosen Cloudflare-Konto des Projekts unter einer festen
// Adresse (K.ONLINE["feste"]). Eingerichtet wird er mit werkzeug_vermittler.py;
// was er loest und warum, steht in docs/LOBBY_BEITRITT.md.
//
//   Gast  --WebSocket-->  Vermittler  --fester Tunnel-->  cloudflared beim Gastgeber
//
// Er verleiht jeder Lobby einen von mehreren festen Tunneln und fuehrt, wer ihren
// Code nennt, dort hinein. Die Spieldaten laufen an diesem Programm vorbei: die
// Antwort des Tunnels wird unveraendert weitergegeben (kein accept(), kein Lesen).
// GRUND: nur so zaehlt ein Beitritt als EINE Anfrage, egal, wie lange man spielt.

import { DurableObject } from "cloudflare:workers";

const GILT = 150;        // Sekunden, die eine Leihe ohne Erneuerung gilt (das Spiel meldet sich alle 60)
const JE_IP = 40;        // so viele Lobbys hinter einem Anschluss (ein Klassenraum hat nur einen)
const JE_MINUTE = 90;    // so viele neue Leihen je Anschluss und Minute
const CODE = /^[a-z]{2,12}(-[a-z]{2,12}){3}$/;

const antwort = (status, daten) => new Response(JSON.stringify(daten), {
  status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

export default {
  async fetch(req, env) {
    const teile = new URL(req.url).pathname.split("/").filter(Boolean);
    const vergabe = env.VERGABE.get(env.VERGABE.idFromName("eine"), { locationHint: "weur" });
    if (teile[0] === "api") return vergabe.fetch(req);
    const probe = teile[0] === "da", code = teile[probe ? 1 : 0] || "";
    if (!CODE.test(code)) return antwort(404, { fehler: "kein Code" });
    if (!probe && (req.headers.get("Upgrade") || "").toLowerCase() !== "websocket")
      return antwort(426, { fehler: "nur fuer das Spiel" });
    const leihe = await vergabe.finden(code);
    if (!leihe) return antwort(404, { fehler: "keine Lobby" });
    const tunnel = env["T" + leihe.nr];
    if (!tunnel) return antwort(502, { fehler: "Tunnel fehlt" });
    try {
      // 127.0.0.1 ist hier der Rechner des Gastgebers: cloudflared waehlt die Adresse dort.
      return await tunnel.fetch(new Request("http://127.0.0.1:" + leihe.port + (probe ? "/da/" : "/") + code, req));
    } catch (e) {
      return antwort(502, { fehler: "Gastgeber antwortet nicht" });
    }
  }
};

export class Vergabe extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.neue = new Map();          // Anschluss -> Zeiten der letzten Leihen (nur im Speicher)
    this.sql.exec("CREATE TABLE IF NOT EXISTS tunnel (nr INTEGER PRIMARY KEY, marke TEXT NOT NULL, zuletzt INTEGER NOT NULL DEFAULT 0)");
    this.sql.exec("CREATE TABLE IF NOT EXISTS leihe (nr INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, port INTEGER NOT NULL, "
      + "schluessel TEXT NOT NULL, bis INTEGER NOT NULL, anschluss TEXT NOT NULL)");
  }

  jetzt() { return Math.floor(Date.now() / 1000); }

  finden(code) {
    const z = this.sql.exec("SELECT nr, port FROM leihe WHERE code = ? AND bis > ?", code, this.jetzt()).toArray();
    return z.length ? { nr: z[0].nr, port: z[0].port } : null;
  }

  async fetch(req) {
    const was = new URL(req.url).pathname.split("/").filter(Boolean)[1];
    if (req.method === "GET" && was === "stand") {
      return antwort(200, { tunnel: this.sql.exec("SELECT COUNT(*) AS n FROM tunnel").one().n,
        belegt: this.sql.exec("SELECT COUNT(*) AS n FROM leihe WHERE bis > ?", this.jetzt()).one().n });
    }
    if (req.method !== "POST") return antwort(405, { fehler: "nur POST" });
    let d;
    try { d = JSON.parse((await req.text()).slice(0, 65536)); } catch { return antwort(400, { fehler: "kein JSON" }); }
    if (!d || typeof d !== "object") return antwort(400, { fehler: "kein JSON" });
    if (was === "oeffnen") return this.oeffnen(d, req.headers.get("CF-Connecting-IP") || "?");
    if (was === "halten") return this.halten(d);
    if (was === "schliessen") return this.schliessen(d);
    if (was === "einrichten") return this.einrichten(d, req.headers.get("Authorization") || "");
    return antwort(404, { fehler: "unbekannt" });
  }

  oeffnen(d, anschluss) {
    const t = this.jetzt(), port = Number(d.port);
    if (typeof d.code !== "string" || !CODE.test(d.code) || !Number.isInteger(port) || port < 1024 || port > 65535)
      return antwort(400, { fehler: "Angaben falsch" });
    const juengst = (this.neue.get(anschluss) || []).filter(z => z > t - 60);
    if (juengst.length >= JE_MINUTE) return antwort(429, { fehler: "zu viele neue Lobbys" });
    this.sql.exec("DELETE FROM leihe WHERE bis <= ?", t);
    if (this.sql.exec("SELECT COUNT(*) AS n FROM leihe WHERE anschluss = ?", anschluss).one().n >= JE_IP)
      return antwort(429, { fehler: "zu viele Lobbys an diesem Anschluss" });
    if (this.sql.exec("SELECT 1 FROM leihe WHERE code = ?", d.code).toArray().length)
      return antwort(409, { fehler: "Code vergeben" });
    // Der am laengsten unbenutzte zuerst: beim letzten Besitzer kann cloudflared
    // nach einem Absturz noch einen Augenblick am Tunnel haengen.
    const frei = this.sql.exec("SELECT nr, marke FROM tunnel WHERE nr NOT IN (SELECT nr FROM leihe) ORDER BY zuletzt, nr LIMIT 1").toArray();
    if (!frei.length) return antwort(503, { fehler: "kein Tunnel frei" });
    const { nr, marke } = frei[0], schluessel = crypto.randomUUID();
    this.sql.exec("INSERT INTO leihe (nr, code, port, schluessel, bis, anschluss) VALUES (?, ?, ?, ?, ?, ?)",
      nr, d.code, port, schluessel, t + GILT, anschluss);
    this.sql.exec("UPDATE tunnel SET zuletzt = ? WHERE nr = ?", t, nr);
    juengst.push(t);
    this.neue.set(anschluss, juengst);
    return antwort(200, { nr, marke, schluessel, gilt: GILT });
  }

  halten(d) {
    const t = this.jetzt();
    const n = this.sql.exec("UPDATE leihe SET bis = ? WHERE nr = ? AND schluessel = ? AND bis > ? RETURNING nr",
      t + GILT, Number(d.nr), String(d.schluessel), t).toArray().length;
    return n ? antwort(200, { gilt: GILT }) : antwort(410, { fehler: "Leihe abgelaufen" });
  }

  schliessen(d) {
    const n = this.sql.exec("DELETE FROM leihe WHERE nr = ? AND schluessel = ? RETURNING nr", Number(d.nr), String(d.schluessel)).toArray().length;
    if (n) this.sql.exec("UPDATE tunnel SET zuletzt = ? WHERE nr = ?", this.jetzt(), Number(d.nr));
    return antwort(200, {});
  }

  // Nur werkzeug_vermittler.py: die Schluessel der Tunnel ablegen. Der Nachweis ist
  // ein Geheimnis, das nur dieses Programm und der laufende Einrichter kennen.
  einrichten(d, nachweis) {
    if (!this.env.NACHWEIS || nachweis !== "Bearer " + this.env.NACHWEIS) return antwort(403, { fehler: "nein" });
    if (!Array.isArray(d.tunnel)) return antwort(400, { fehler: "Angaben falsch" });
    this.sql.exec("DELETE FROM tunnel");
    this.sql.exec("DELETE FROM leihe");
    for (const t of d.tunnel) this.sql.exec("INSERT INTO tunnel (nr, marke) VALUES (?, ?)", Number(t.nr), String(t.marke));
    return antwort(200, { tunnel: d.tunnel.length });
  }
}
