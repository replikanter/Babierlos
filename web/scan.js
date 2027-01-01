/* Babierlos – Scannen (seit 0.10.0, Oberfläche zum optionalen Scan-Modul).
   Wird nur geladen, wenn der Scanner eingeschaltet ist oder eingerichtet wird (siehe scanLaden in app.js).
   Benutzt die Bausteine aus app.js: h, icon, openDialog, confirmBox, api, post, toast, fail, S, refreshState, renderTools, openJobs. */
'use strict';
(() => {
const { h, icon, openDialog, confirmBox, api, post, toast, fail, S, refreshState, renderTools, openJobs, tx, txn, loc } = window.BB;   // Bausteine aus app.js

const SCAN_QUELLEN = [['einzug', tx('sc.01')], ['flachbett', tx('sc.02')]];
const SCAN_FARBEN = { farbe: tx('sc.03'), grau: tx('sc.04'), sw: tx('sc.05') };
const SCAN_FORMATE = [['a4', 'A4'], ['a5', 'A5'], ['a6', 'A6'], ['auto', tx('sc.06')]];
const SCAN_ZWECKE = { dokument: tx('sc.07'), text_bild: tx('sc.08'), foto: tx('sc.09') };
const SCAN_BILDWERTE = [['helligkeit', tx('sc.10')], ['kontrast', tx('sc.11')], ['gamma', tx('sc.12')]];

/* Auswahlfeld aus Paaren [Wert, Anzeige] */
function scanSel(paare, aktuell, extra = {}) {
  return h('select', { class: 'input', ...extra }, paare.map(([v, l]) => h('option', { value: v, selected: String(v) === String(aktuell) }, l)));
}

/* Regler -100..+100 (0 = nichts senden) */
function scanRegler(name, wert) {
  const zahl = h('span', { class: 'scan-wert' }, scanProzent(wert));
  const r = h('input', { type: 'range', min: -100, max: 100, step: 5, value: wert, 'aria-label': name,
    oninput: () => { zahl.textContent = scanProzent(r.value); } });
  const null_ = h('button', { class: 'btn small', type: 'button', title: tx('sc.13'), onclick: () => { r.value = 0; zahl.textContent = scanProzent(0); } }, '0');
  return { r, el: h('div', { class: 'scan-regler' }, r, zahl, null_) };
}
const scanProzent = v => (Number(v) > 0 ? '+' : '') + Number(v) + ' %';

/* Eingaben für einen Scan (Einrichtung und Scan-Fenster teilen sich das). caps = Antwort von /api/scan/optionen oder /pruefen */
function scanFelder(e, caps) {
  const opt = caps.optionen || {};
  const f = {};
  f.quelle = scanSel(SCAN_QUELLEN.filter(([k]) => k === 'einzug' ? (opt.einzug || opt.einzug_duplex) : opt.flachbett), e.scan_quelle);
  f.duplex = h('input', { type: 'checkbox', checked: !!e.scan_duplex });
  f.farbe = h('select', { class: 'input' });
  f.dpi = h('select', { class: 'input' });
  f.format = scanSel(SCAN_FORMATE, e.scan_format);
  f.zweck = null;
  const duplexZeile = h('label', {}, f.duplex, tx('sc.14'));
  const schluessel = () => (f.quelle.value === 'einzug' ? (f.duplex.checked ? 'einzug_duplex' : 'einzug') : 'flachbett');
  const neuZeichnen = () => {
    const hatDuplex = !!opt.einzug_duplex && f.quelle.value === 'einzug';
    duplexZeile.hidden = !hatDuplex;
    if (!hatDuplex) f.duplex.checked = false;
    const o = opt[schluessel()] || { farben: [], dpi: [] };
    const farbeAlt = f.farbe.value || e.scan_farbe, dpiAlt = f.dpi.value || String(e.scan_dpi);
    f.farbe.replaceChildren(...o.farben.map(k => h('option', { value: k, selected: k === farbeAlt }, SCAN_FARBEN[k] || k)));
    f.dpi.replaceChildren(...o.dpi.map(d => h('option', { value: d, selected: String(d) === dpiAlt }, d + ' dpi')));
    if (o.dpi.length && !o.dpi.map(String).includes(f.dpi.value)) {
      // Wunsch-Auflösung gibt es hier nicht: nächstgelegene nehmen
      const wunsch = Number(dpiAlt);
      f.dpi.value = String(o.dpi.reduce((a, b) => (Math.abs(b - wunsch) < Math.abs(a - wunsch) ? b : a)));
    }
    if (f.zweck) {
      const z = (o.intents || []);
      f.zweckZeile.hidden = !z.length;
      const alt = f.zweck.value || e.scan_zweck;
      f.zweck.replaceChildren(h('option', { value: '' }, tx('sc.16')), ...z.map(k => h('option', { value: k, selected: k === alt }, SCAN_ZWECKE[k])));
    }
  };
  f.zweck = h('select', { class: 'input' });
  f.zweckZeile = h('div', { class: 'field' }, h('label', {}, tx('sc.17')), f.zweck);
  f.quelle.addEventListener('change', neuZeichnen);
  f.duplex.addEventListener('change', neuZeichnen);
  neuZeichnen();
  f.basis = h('div', { class: 'form' },
    h('div', { class: 'field' }, h('label', {}, tx('sc.18')), f.quelle),
    h('div', { class: 'field checks' }, h('label', {}, ' '), duplexZeile),
    h('div', { class: 'field' }, h('label', {}, tx('sc.19')), f.farbe),
    h('div', { class: 'field' }, h('label', {}, tx('sc.20')), f.dpi));
  f.mehr = h('details', { class: 'scan-mehr' }, h('summary', {}, tx('sc.21')),
    h('div', { class: 'form' },
      h('div', { class: 'field' }, h('label', {}, tx('sc.22')), f.format),
      f.zweckZeile),
    h('div', { class: 'hint' }, tx('sc.23'),
      tx('sc.24')));
  /* Werte als Einstellungen bzw. Scan-Auftrag */
  f.werte = () => {
    const w = { scan_quelle: f.quelle.value, scan_duplex: f.duplex.checked, scan_farbe: f.farbe.value, scan_dpi: Number(f.dpi.value),
      scan_format: f.format.value, scan_zweck: f.zweck.value || '' };
    return w;
  };
  return f;
}

/* ── Einrichten ─────────────────────────────────────────────────────────── */
const AUS_HINWEIS = tx('sc.25');
const AUS_WARNUNG = tx('sc.26') + AUS_HINWEIS;
async function openScanSetup() {
  const e = S.info.einstellungen;
  const aktiv = h('input', { type: 'checkbox', checked: !!e.scan_aktiv });
  const adr = h('input', { class: 'input', value: e.scan_adresse || '', placeholder: tx('sc.27'), autocomplete: 'off', spellcheck: 'false' });
  const port = h('input', { class: 'input', type: 'number', min: 1, max: 65535, value: e.scan_port || 443, style: 'max-width:120px' });
  const https = h('input', { type: 'checkbox', checked: e.scan_https !== false });
  let erweitert = false;
  for (const x of [port, https]) x.addEventListener('change', () => { erweitert = true; });
  const status = h('div', { class: 'scan-status' });
  const optBox = h('div', {});
  const rueck = h('input', { type: 'checkbox', checked: e.scan_rueckseiten_drehen !== false });
  const leer = h('input', { type: 'checkbox', checked: e.scan_leerseiten !== false });
  const vorsch = h('input', { type: 'checkbox', checked: e.scan_vorschau !== false });
  const schwelle = h('input', { type: 'number', min: '0', max: '5', step: '0.005', style: 'width:6rem',
    value: String(e.scan_leer_schwelle ?? 0.085) });
  let caps = null, felder = null, verbindung = null;     // verbindung = {port, https} der geprüften Verbindung
  const speichern = h('button', { class: 'btn primary', disabled: true }, icon('check', 'sm'), tx('sc.28'));
  const zeigeOptionen = () => {
    felder = scanFelder(S.info.einstellungen, caps);
    optBox.replaceChildren(
      h('div', { class: 'sect' }, h('h3', {}, icon('gear', 'c-slate'), tx('sc.29')), felder.basis, felder.mehr),
      h('div', { class: 'sect' }, h('h3', {}, icon('pages', 'c-blue'), tx('sc.30')),
        h('div', { class: 'checks' },
          h('label', {}, vorsch, tx('sc.31')),
          h('label', {}, leer, tx('sc.32')),
          h('label', {}, rueck, tx('sc.33'))),
        h('div', { class: 'field' }, h('label', {}, tx('sc.34')), schwelle),
        h('div', { class: 'hint' }, tx('sc.35')),
        h('div', { class: 'hint' }, tx('sc.36'))));
    speichern.disabled = false;
  };
  const meldung = (art, ...kids) => status.replaceChildren(h('div', { class: 'note ' + art }, ...kids));

  const pruefen = async () => {
    const a = adr.value.trim();
    if (!a) { meldung('err', tx('sc.37')); return; }
    prfBtn.disabled = true;
    meldung('', tx('sc.38'));
    try {
      const body = { adresse: a };
      if (erweitert) { body.port = Number(port.value); body.https = https.checked; }
      const r = await post('/api/scan/pruefen', body);
      if (r.ok) {
        caps = r; verbindung = { port: r.port, https: r.https };
        meldung('ok', tx('sc2.verbunden', { m: r.modell || tx('sc2.scanner'), v: r.https ? tx('sc2.verschluesselt') : tx('sc2.unverschluesselt'), p: r.port }));
        aktiv.checked = true;                       // Verbindung steht: einschalten ist der erwartete nächste Schritt
        zeigeOptionen();
      } else if (r.zertifikat) {
        meldung('', tx('sc.40'));
        const ja = await scanZertifikatFragen(r.zertifikat, a, body.port || 443);
        if (ja) { prfBtn.disabled = false; return pruefen(); }
        meldung('err', tx('sc.41'));
      }
    } catch (er) { meldung('err', er.message); }
    prfBtn.disabled = false;
  };
  const prfBtn = h('button', { class: 'btn', onclick: pruefen }, icon('refresh', 'sm c-teal'), tx('sc.42'));
  const trefferBox = h('div', {});
  const suchBtn = h('button', { class: 'btn', title: tx('sc.43'), onclick: async () => {
    suchBtn.disabled = true;
    trefferBox.replaceChildren(h('div', { class: 'note' }, tx('sc.44')));
    try {
      const r = await post('/api/scan/suchen', {});
      if (!r.geraete.length) {
        trefferBox.replaceChildren(h('div', { class: 'note err' }, tx('sc.45')));
      } else {
        trefferBox.replaceChildren(h('div', { class: 'hint' }, tx('sc.46')),
          ...r.geraete.map(g => h('button', { class: 'btn small', style: 'margin:2px 6px 2px 0', onclick: () => {
            adr.value = g.adresse;
            const v = g.vorschlag;
            if (v.port && v.port !== 443 && v.port !== 80) { port.value = v.port; https.checked = !!v.https; erweitert = true; }
            else erweitert = false;
            trefferBox.replaceChildren(h('div', { class: 'note ok' }, tx('sc2.uebernommen', { m: g.modell || g.name, a: g.adresse })));
          } }, tx('sc2.treffer', { m: g.modell || g.name, a: g.adresse }))));
      }
    } catch (er) { trefferBox.replaceChildren(h('div', { class: 'note err' }, er.message)); }
    suchBtn.disabled = false;
  } }, icon('search', 'sm c-teal'), tx('sc.49'));
  const vergessen = h('button', { class: 'btn small', onclick: async () => {
    if (!(await confirmBox({ title: tx('sc.50'), text: tx('sc.51'), ok: tx('sc.52') }))) return;
    try { await post('/api/scan/zertifikat-vergessen'); await refreshState(); toast(tx('sc.53'), 'ok'); dlg.close(); } catch (er) { fail(er); }
  } }, tx('sc.54'));
  const loeschen = h('button', { class: 'btn small', title: tx('sc.55'), onclick: async () => {
    if (!(await confirmBox({ title: tx('sc.56'), text: tx('sc.57'), ok: tx('sc.58') }))) return;
    try {
      await post('/api/settings', { scan_aktiv: false, scan_adresse: '', scan_port: 443, scan_https: true, scan_zertifikat: '', scan_zertifikat_fp: '' });
      await refreshState(); renderTools(); dlg.close(); toast(tx('sc.59'), 'ok');
    } catch (er) { fail(er); }
  } }, tx('sc.60'));
  speichern.addEventListener('click', async () => {
    if (!caps) return;
    if (e.scan_aktiv && !aktiv.checked && !(await confirmBox({ title: tx('sc.61'), text: AUS_WARNUNG, ok: tx('sc.62') }))) return;
    try {
      await post('/api/settings', { scan_aktiv: aktiv.checked, scan_adresse: adr.value.trim(), scan_port: verbindung.port, scan_https: verbindung.https,
        ...(verbindung.https ? {} : { scan_zertifikat: '', scan_zertifikat_fp: '' }),   // 1.4.0: ohne https gehört kein festgehaltenes Zertifikat zum Eintrag
        ...felder.werte(), scan_vorschau: vorsch.checked, scan_leerseiten: leer.checked, scan_leer_schwelle: Number(String(schwelle.value).replace(',', '.')), scan_rueckseiten_drehen: rueck.checked });
      await refreshState(); renderTools(); dlg.close();
      toast(aktiv.checked ? tx('sc.63') : tx('sc.64'), 'ok');
    } catch (er) { fail(er); }
  });
  const aus = h('button', { class: 'btn', title: AUS_WARNUNG, onclick: async () => {
    if (!(await confirmBox({ title: tx('sc.65'), text: AUS_WARNUNG, ok: tx('sc.66') }))) return;
    try { await post('/api/settings', { scan_aktiv: false }); await refreshState(); renderTools(); dlg.close(); toast(tx('sc.67'), 'ok'); } catch (er) { fail(er); }
  } }, tx('sc.68'));
  const body = h('div', {},
    h('div', { class: 'hint', style: 'margin:0 0 10px' }, tx('sc.69')),
    h('div', { class: 'sect' }, h('h3', {}, icon('inbox', 'c-green'), tx('sc.70')),
      h('div', { class: 'checks' }, h('label', { title: tx('sc2.aus_titel') + AUS_HINWEIS }, aktiv, tx('sc.72'))),
      h('div', { class: 'field' }, h('label', {}, tx('sc.73')), adr, h('div', { class: 'hint' }, tx('sc.74'))),
      h('details', { class: 'scan-mehr' }, h('summary', {}, tx('sc.75')),
        h('div', { class: 'form' }, h('div', { class: 'field' }, h('label', {}, tx('sc.76')), port),
          h('div', { class: 'field checks' }, h('label', {}, ' '), h('label', {}, https, tx('sc.77')))),
        h('div', { class: 'hint' }, tx('sc.78'))),
      h('div', { style: 'display:flex;gap:8px;margin-top:8px;flex-wrap:wrap' }, suchBtn, prfBtn, e.scan_zertifikat_fp ? vergessen : null, (e.scan_adresse || e.scan_zertifikat_fp) ? loeschen : null),
      trefferBox,
      e.scan_zertifikat_fp ? h('div', { class: 'hint' }, tx('sc2.zert_fest'), h('code', {}, scanFpLesbar(e.scan_zertifikat_fp))) : null,
      status),
    optBox);
  const dlg = openDialog({ title: tx('sc.80'), icon: 'inbox', color: 'green', cls: 'wide', body,
    footer: [e.scan_aktiv ? aus : null, h('button', { class: 'btn', onclick: () => dlg.close() }, tx('sc.81')), speichern] });
  // schon eingerichtet: Fähigkeiten still laden, damit die Voreinstellungen sichtbar sind
  if (e.scan_aktiv && e.scan_adresse) {
    meldung('', tx('sc.82'));
    try { caps = await api('/api/scan/optionen'); verbindung = { port: e.scan_port, https: e.scan_https }; meldung('ok', tx('sc2.eingerichtet', { m: caps.modell || tx('sc2.scanner') })); zeigeOptionen(); }
    catch (er) { meldung('err', tx('sc2.antwortet_nicht', { f: er.message })); }
  }
}
const scanFpLesbar = fp => String(fp).toUpperCase().match(/.{1,2}/g).join(':');

/* Zertifikat bestätigen (Vertrauen beim ersten Mal, Fingerabdruck wird festgehalten) */
function scanZertifikatFragen(z, adresse, port) {
  return new Promise(res => {
    let fertig = false;
    const fin = v => { if (!fertig) { fertig = true; res(v); } };
    const zeile = (k, v) => h('tr', {}, h('th', { style: 'text-align:left;padding:2px 12px 2px 0;vertical-align:top' }, k), h('td', {}, v));
    const d = openDialog({ title: tx('sc.86'), icon: 'warn', color: 'gold', cls: 'narrow', onclose: () => fin(false),
      body: h('div', {},
        h('p', {}, tx('sc2.zert_text1') + tx('sc2.zert_text2')),
        h('table', { class: 'scan-tab' },
          zeile(tx('sc.89'), z.name || '–'), zeile(tx('sc.90'), tx('sc2.gueltig', { v: z.von || '?', b: z.bis || '?' }) + (z.abgelaufen ? tx('sc2.abgelaufen') : '')),
          zeile(tx('sc.93'), h('code', { style: 'word-break:break-all' }, z.fingerprint_lesbar || scanFpLesbar(z.fingerprint)))),
        z.abgelaufen ? h('div', { class: 'note err' }, tx('sc.94')) : null,
        h('div', { class: 'hint' }, tx('sc.95'))),
      footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('sc.96')),
        h('button', { class: 'btn primary', onclick: async () => {
          try { await post('/api/scan/vertrauen', { adresse, port, fingerprint: z.fingerprint }); fin(true); d.close(); } catch (er) { fail(er); }
        } }, tx('sc.97'))] });
  });
}

/* ── Scannen ────────────────────────────────────────────────────────────── */
async function openScan() {
  const e = S.info.einstellungen;
  if (!e.scan_aktiv) { toast(tx('sc.98'), 'err'); return; }
  const inhalt = h('div', {}, h('div', { class: 'hint' }, tx('sc.99')));
  let sid = null, timer = null, abgebrochen = false, erledigt = true;
  const stopTimer = () => { if (timer) { clearInterval(timer); timer = null; } };
  /* 0.14.8 (Windows-Fund 17.11.2026): Bis 0.14.7 schloss ein Klick neben das Fenster es während des Scans; der Scan lief zu Ende,
     kam aber nie an. Jetzt: während des Scans kein Schließen per Klick daneben; ausdrückliches Schließen = weiter im Hintergrund,
     danach öffnet die Oberfläche Vorschau bzw. Übernahme von selbst (hintergrundPruefen, über /api/state „scans“). */
  const dlg = openDialog({ title: tx('sc.100'), icon: 'pages', color: 'blue', cls: 'narrow', body: inhalt, onclose: () => {
    stopTimer();
    if (fensterSid === sid) fensterSid = null;
    if (sid && !erledigt) {
      erledigt = true;
      post('/api/scan/hintergrund', { id: sid }).then(() => toast(tx('sc.101'), 'ok', null, 10000))
        .catch(fail);
    }
  } });
  let caps;
  try { caps = await api('/api/scan/optionen'); } catch (er) { inhalt.replaceChildren(h('div', { class: 'note err' }, er.message)); return; }
  const felder = scanFelder(e, caps);
  const fehlerBox = h('div', {});
  const start = h('button', { class: 'btn primary' }, icon('pages', 'sm'), tx('sc.102'));
  const zeigeFormular = (fehler) => {
    stopTimer(); dlg.klickDaneben = true; dlg.el.querySelector('.dfoot') && dlg.el.querySelector('.dfoot').remove();
    fehlerBox.replaceChildren(fehler ? h('div', { class: 'note err' }, fehler) : '');
    inhalt.replaceChildren(h('div', { class: 'hint', style: 'margin:0 0 8px' }, caps.modell || tx('sc.103')), fehlerBox, felder.basis, felder.mehr,
      h('div', { style: 'display:flex;justify-content:flex-end;gap:8px;margin-top:12px' }, h('button', { class: 'btn', onclick: () => dlg.close() }, tx('sc.104')), start));
  };
  start.addEventListener('click', async () => {
    const w = felder.werte();
    const auftrag = { quelle: w.scan_quelle, duplex: w.scan_duplex, farbe: w.scan_farbe, dpi: w.scan_dpi, format: w.scan_format, zweck: w.scan_zweck,
      helligkeit: w.scan_helligkeit, kontrast: w.scan_kontrast, gamma: w.scan_gamma };
    try {
      const r = await post('/api/scan/start', auftrag);
      sid = r.id; abgebrochen = false; erledigt = false; fensterSid = sid;
      resteMelden(r.aufbewahrt);
      post('/api/settings', w).then(refreshState).catch(() => { /* Merken ist nur eine Bequemlichkeit */ });
      laeuft();
    } catch (er) { zeigeFormular(er.message); }
  });
  const laeuft = () => {
    const text = h('div', { class: 'scan-fortschritt' }, tx('sc.105'));
    const abbr = h('button', { class: 'btn danger', onclick: async () => {
      abbr.disabled = true; abgebrochen = true;
      text.textContent = tx('sc.106');
      try { await post('/api/scan/abbrechen', { id: sid }); } catch (er) { fail(er); }
    } }, tx('sc.107'));
    dlg.klickDaneben = false;
    const weiter = h('button', { class: 'btn', title: tx('sc.108'), onclick: () => dlg.close() }, tx('sc.109'));
    inhalt.replaceChildren(h('div', { class: 'hint', style: 'margin:0 0 8px' }, tx('sc.110')),
      text, h('div', { class: 'bar' }, h('i', { class: 'scan-balken' })),
      h('div', { class: 'hint', style: 'margin-top:8px' }, tx('sc.111')),
      h('div', { style: 'display:flex;justify-content:flex-end;gap:8px;margin-top:12px' }, weiter, abbr));
    const abfragen = async () => {
      let st;
      try { st = await api('/api/scan/status?id=' + encodeURIComponent(sid)); } catch (er) { stopTimer(); zeigeFormular(er.message); return; }
      if (st.status === 'laeuft') { text.textContent = st.anzahl ? tx('sc2.gescannt', { n: st.anzahl }) : (abgebrochen ? tx('sc.113') : tx('sc.114')); return; }
      stopTimer();
      erledigt = true;
      if (st.status === 'fehler' || st.status === 'leer') { zeigeFormular(st.meldung || tx('sc.115')); return; }
      inArbeit.add(sid);
      dlg.close();
      scanFertig(sid, st);
    };
    stopTimer(); timer = setInterval(abfragen, 800); abfragen();
  };
  zeigeFormular('');
}

/* 0.14.8: Seiten früherer, gescheiterter Scans wurden aufbewahrt (nie gelöscht) – einmal mit Ordner melden */
function resteMelden(liste) {
  (liste || []).forEach(r => toast(tx('sc2.frueher', { n: r.seiten, p: r.pfad }), '',
    { label: tx('sc.117'), fn: () => post('/api/open-folder', { was: 'scans' }).catch(fail) }, 15000));
}

/* 0.14.8: Scans, deren Fenster während des Scans geschlossen wurde, und fertige Scans ohne Vorschau-Fenster (z. B. nach dem
   Neuladen der Seite). liste = /api/state „scans“. Jede Sitzung wird in diesem
   Fenster nur einmal behandelt (inArbeit); nach dem Neuladen der Seite öffnet sich eine noch offene Vorschau erneut. */
const inArbeit = new Set();
let fensterSid = null;              // Sitzung, deren Scan-Fenster gerade offen ist (behandelt ihr Ende selbst)
async function hintergrundPruefen(liste) {
  for (const s of liste || []) {
    if (s.status === 'laeuft' || inArbeit.has(s.id) || s.id === fensterSid) continue;
    inArbeit.add(s.id);
    let st;
    try { st = await api('/api/scan/status?id=' + encodeURIComponent(s.id)); } catch (er) { inArbeit.delete(s.id); continue; }
    if (st.status === 'fertig') { toast(tx('sc2.bg_fertig', { n: st.seiten.length }), 'ok'); scanFertig(s.id, st); continue; }
    try {
      const r = await post('/api/scan/erledigt', { id: s.id });
      toast(tx('sc2.bg_prefix') + (st.meldung || tx('sc.120')) + (r.aufbewahrt ? tx('sc2.aufbewahrt', { n: r.seiten, p: r.aufbewahrt }) : ''), 'err',
        r.aufbewahrt ? { label: tx('sc.122'), fn: () => post('/api/open-folder', { was: 'scans' }).catch(fail) } : null, 20000);
    } catch (er) { fail(er); }
  }
}

/* Nach dem Scan: Vorschau oder direkt übernehmen */
async function scanFertig(sid, st) {
  if (st.vorschau) return scanVorschau(sid, st);
  const nrs = st.seiten.filter(p => !(st.leer_entfernen && p.leer)).map(p => p.nr);
  if (!nrs.length) { await post('/api/scan/verwerfen', { id: sid }).catch(() => {}); toast(tx('sc.123'), 'err'); return; }
  try {
    const r = await post('/api/scan/uebernehmen', { id: sid, auswahl: nrs.map(nr => ({ nr, drehung: 0 })) });
    toast(tx('sc2.import_gestartet', { n: r.anzahl }) + (st.seiten.length > nrs.length ? tx('sc2.leer_weg', { n: st.seiten.length - nrs.length }) : ''), 'ok');
    (st.warnungen || []).forEach(w => toast(w));
    openJobs();
  } catch (er) { fail(er); }
}

/* ── Vorschau: drehen, entfernen, übernehmen ─────────────────────────────── */
function scanVorschau(sid, st) {
  const seiten = st.seiten.map(p => ({ ...p, rot: 0, weg: !!(st.leer_entfernen && p.leer), anp: { helligkeit: 0, kontrast: 0, gamma: 0 } }));
  const sw = !!st.schwarzweiss;
  const anpQuery = s => `&h=${s.anp.helligkeit}&k=${s.anp.kontrast}&g=${s.anp.gamma}`;
  const angepasst = s => Object.values(s.anp).some(v => v !== 0);
  const reglerListe = sw ? [['helligkeit', tx('sc.127')]] : SCAN_BILDWERTE.map(([k, n]) => [k, n]);
  /* Regler für eine Auswahl von Seiten; ziel() liefert deren Werte-Objekte, danach() wird nach kurzer Pause gerufen */
  const reglerFuer = (ziel, start, danach) => {
    let zeit = null;
    const spaeter = () => { clearTimeout(zeit); zeit = setTimeout(danach, 250); };
    return reglerListe.map(([k, name]) => {
      const r = scanRegler(name, start[k] || 0);
      const setze = v => { ziel().forEach(a => { a[k] = v; }); spaeter(); };
      r.r.addEventListener('input', () => setze(Number(r.r.value)));
      r.el.querySelector('button').addEventListener('click', () => setze(0));
      return h('div', { class: 'field' }, h('label', {}, name), r.el);
    });
  };
  const raster = h('div', { class: 'pgrid scan-raster' });
  const zaehler = h('span', { class: 'hint' });
  const ok = h('button', { class: 'btn primary' });
  const rot = s => { s.rot = (s.rot + 90) % 360; zeichnen(); };
  const gross = s => {
    const bild = h('img', { src: `/api/scan/seite?id=${sid}&nr=${s.nr}${anpQuery(s)}`, alt: tx('sc2.seite', { nr: s.nr }), style: `transform:rotate(${s.rot}deg)` });
    const regler = reglerFuer(() => [s.anp], s.anp, () => { bild.src = `/api/scan/seite?id=${sid}&nr=${s.nr}${anpQuery(s)}`; });
    const d = openDialog({ title: tx('sc2.seite', { nr: s.nr }), icon: 'eye', color: 'blue', cls: 'wide',
      body: h('div', {}, h('div', { class: 'form' }, regler), h('div', { class: 'hint', style: 'margin:0 0 6px' }, tx('sc2.nur_seite', { nr: s.nr })),
        h('div', { class: 'scan-gross' }, bild)),
      footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('sc.134'))],
      onclose: zeichnen });
  };
  function zeichnen() {
    const n = seiten.filter(s => !s.weg).length;
    zaehler.textContent = tx('sc2.uebernommen_n', { n, t: seiten.length });
    ok.replaceChildren(icon('check', 'sm'), tx('sc2.importieren_n', { n }));
    ok.disabled = n === 0;
    raster.replaceChildren(...seiten.map(s => {
      const quer = s.rot % 180 !== 0;
      const verhaeltnis = s.breite && s.hoehe ? Math.min(s.breite / s.hoehe, s.hoehe / s.breite) : 0.707;
      const img = h('img', { src: `/api/scan/seite?id=${sid}&nr=${s.nr}&w=320${anpQuery(s)}`, alt: tx('sc2.seite', { nr: s.nr }), loading: 'lazy',
        style: `transform:rotate(${s.rot}deg)` + (quer ? ` scale(${verhaeltnis.toFixed(3)})` : '') });
      const drehen = h('button', { class: 'btn small', title: tx('sc.141'), 'aria-label': tx('sc2.drehen', { nr: s.nr }), onclick: () => rot(s) }, '↻');
      const weg = h('button', { class: 'btn small' + (s.weg ? ' danger' : ''), title: s.weg ? tx('sc.144') : tx('sc.145'),
        'aria-label': s.weg ? tx('sc2.behalten', { nr: s.nr }) : tx('sc2.entfernen', { nr: s.nr }), onclick: () => { s.weg = !s.weg; zeichnen(); } }, s.weg ? '↺' : '✕');
      const lupe = h('button', { class: 'btn small', title: tx('sc.148'), 'aria-label': tx('sc2.gross', { nr: s.nr }), onclick: () => gross(s) }, icon('eye', 'sm'));
      const tinte = st.leer_entfernen && typeof s.tinte === 'number' && s.tinte >= 0
        ? tx('sc2.tinte', { w: s.tinte.toLocaleString(loc(), { minimumFractionDigits: s.tinte < 1 ? 3 : 2, maximumFractionDigits: s.tinte < 1 ? 3 : 2 }) }) : null;
      const marken = [s.leer ? tx('sc.151') : null, s.rueckseite ? tx('sc.152') : null, tinte, angepasst(s) ? 'angepasst' : null].filter(Boolean).join(' · ');
      return h('div', { class: 'pcard' + (s.weg ? ' weg' : '') , tabindex: 0,
        onkeydown: ev => { if (ev.key === 'r' || ev.key === 'R') { rot(s); } else if (ev.key === 'Delete') { s.weg = !s.weg; zeichnen(); } } },
      h('div', { class: 'pimg' }, img, s.weg ? h('div', { class: 'pweg' }, tx('sc.154')) : null),
      h('div', { class: 'pbar' }, h('span', { class: 'pnum' }, tx('sc2.seite', { nr: s.nr })), h('span', {}, drehen, ' ', lupe, ' ', weg)),
      marken ? h('div', { class: 'hint scan-marke' }, marken) : null);
    }));
  }
  const alleDrehen = h('button', { class: 'btn', title: tx('sc.156'), onclick: () => { seiten.forEach(s => { s.rot = (s.rot + 90) % 360; }); zeichnen(); } }, tx('sc.157'));
  const behalten = h('button', { class: 'btn', onclick: () => { seiten.forEach(s => { s.weg = false; }); zeichnen(); } }, tx('sc.158'));
  const verwerfen = h('button', { class: 'btn danger', onclick: async () => {
    if (!(await confirmBox({ title: tx('sc.159'), text: tx('sc2.verwerfen_text', { n: seiten.length }), ok: tx('sc.161'), danger: true }))) return;
    try { await post('/api/scan/verwerfen', { id: sid }); dlg.close(); toast(tx('sc.162'), 'ok'); } catch (er) { fail(er); }
  } }, tx('sc.163'));
  ok.addEventListener('click', async () => {
    ok.disabled = true;
    try {
      const r = await post('/api/scan/uebernehmen', { id: sid, auswahl: seiten.filter(s => !s.weg).map(s => ({ nr: s.nr, drehung: s.rot, anpassung: { ...s.anp } })) });
      dlg.close(); toast(tx('sc2.import_gestartet', { n: r.anzahl }), 'ok'); openJobs();
    } catch (er) { fail(er); ok.disabled = false; }
  });
  /* Bild anpassen: wirkt auf alle Seiten; Vorschaubilder werden nach kurzer Pause neu geladen */
  const regler = reglerFuer(() => seiten.map(s => s.anp), {}, zeichnen);
  const anpassBox = h('details', { class: 'scan-mehr', open: true, style: 'margin:0 0 8px' }, h('summary', {}, tx('sc.165')),
    h('div', { class: 'form' }, regler),
    h('div', { class: 'hint' }, sw ? tx('sc.166')
      : tx('sc.167')));
  const body = h('div', {},
    (st.warnungen || []).length ? h('div', { class: 'note' }, st.warnungen.join(' ')) : null,
    st.leer_entfernen ? h('div', { class: 'hint', style: 'margin:0 0 6px' },
      (seiten.some(s => s.leer) ? tx('sc2.leer_markiert') : '')
      + tx('sc2.tinte_erkl', { w: Number(st.leer_schwelle).toLocaleString(loc()) })) : null,
    h('div', { style: 'display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap' }, alleDrehen, behalten, zaehler), anpassBox, raster);
  const dlg = openDialog({ title: tx('sc.170'), icon: 'pages', color: 'blue', cls: 'wide', closable: false, body, footer: [verwerfen, ok] });
  zeichnen();
}

window.BBScan = { openScan, openScanSetup, hintergrundPruefen };
})();
