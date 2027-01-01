'use strict';
/* Babierlos – Bedienlogik der Browser-Oberfläche.
   Alle Texte kommen über textContent/DOM-Knoten (nie innerHTML) – erkannter Text aus Dokumenten
   kann dadurch keinen Code einschleusen.
   Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic) – Nutzung auf eigene Gefahr. */
(() => {
const NS = 'http://www.w3.org/2000/svg';
const $ = (s, r = document) => r.querySelector(s);
const OFFICE = ['doc', 'docx', 'odt', 'rtf', 'xls', 'xlsx', 'ods', 'ppt', 'pptx', 'odp'];
const SUPPORTED = ['pdf', 'jpg', 'jpeg', 'png', 'tif', 'tiff', 'bmp', 'webp', 'gif', 'heic', 'heif', 'eml', 'msg', 'xml', 'csv', 'tsv', ...OFFICE];   // xml: reine E-Rechnung (0.13.0); csv/tsv: Tabellen (0.14.0, vorher abgelehnt)
const ZUSAMMENFASSBAR = ['pdf', 'jpg', 'jpeg', 'png', 'tif', 'tiff', 'bmp', 'webp', 'gif', 'heic', 'heif'];   // 0.14.1: wie SUPPORTED_IMAGE_EXT + .pdf im Programm (csv/tsv/Office zählten bis 0.14.0 als „Bilder/PDF“)
const PAGE = 100;

/* ── Bausteine ─────────────────────────────────────────────────────────── */
/* 0.3.0: Versionsangabe mit Bezeichnung, z. B. „0.3.0 „stabil““ */
function verText(i) { return i.version + (i.version_label ? ` „${i.version_label}“` : ''); }
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (['value', 'checked', 'disabled', 'selected', 'indeterminate'].includes(k)) el[k] = v;
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
function icon(name, cls = '') {
  const s = document.createElementNS(NS, 'svg');
  s.setAttribute('class', ('ic ' + cls).trim());
  s.setAttribute('aria-hidden', 'true');
  const u = document.createElementNS(NS, 'use');
  u.setAttribute('href', '#i-' + name);
  s.append(u);
  return s;
}
const clean = kids => kids.flat(Infinity).filter(k => k !== null && k !== undefined && k !== false);
const fill = (el, ...kids) => el.replaceChildren(...clean(kids));
const put = (el, ...kids) => el.append(...clean(kids));
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
/* Datums- und Zahlenformate (Entwurf 1.4.0, Teil B): nur Anzeige, folgt der Oberflächensprache (S.sprache). Deutsch bleibt wie
   bisher (15.10.2026, 1.234,56 €); Englisch: 15 Oct 2026 (nie 03/04/2026 – das lesen Briten und Amerikaner verschieden), 1,234.56.
   Gespeichert wird nie in diesen Formen. Eingaben in englischer Oberfläche geben wir dem Programm als „1234,56“ (siehe zahlFuerServer). */
const enUI = () => S.sprache === 'en';
/* 1.6.0: Das Format (de | en-GB | en-US) kommt vom Server (S.info.format, Einstellungen → Darstellung; „wie die Oberfläche“ ist dort
   schon aufgelöst), die Standardwährung als ISO-Code (S.info.waehrung). Vor dem ersten Laden folgt beides der Oberfläche.
   Anzeige: de 15.10.2026 · en-GB 15 Oct 2026 · en-US Oct 15, 2026 (nie 03/04/2026). Eingabefelder für Datum sind numerisch
   (de 15.10.2026, en-GB 15/10/2026, en-US 10/15/2026), siehe datumFeld. */
const fmtCode = () => (S.info && S.info.format) || (enUI() ? 'en-GB' : 'de');
const loc = () => ({ de: 'de-DE', 'en-GB': 'en-GB', 'en-US': 'en-US' })[fmtCode()];
const MONATE_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const WAEHR_SYM = { EUR: '€', USD: '$', GBP: '£', CHF: 'CHF', CAD: 'C$', AUD: 'A$', SEK: 'kr', NOK: 'kr', DKK: 'kr', PLN: 'zł', CZK: 'Kč' };
const waehrCode = () => (S.info && S.info.waehrung) || 'EUR';
const waehrSym = () => WAEHR_SYM[waehrCode()] || waehrCode();
const fmtDate = iso => {
  if (!iso) return '–';
  if (fmtCode() === 'de') return iso.split('-').reverse().join('.');
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m || +m[2] < 1 || +m[2] > 12) return iso;
  return fmtCode() === 'en-US' ? `${MONATE_EN[+m[2] - 1]} ${+m[3]}, ${m[1]}` : `${m[3]} ${MONATE_EN[+m[2] - 1]} ${m[1]}`;
};
const fmtDT = iso => {
  try {
    const d = new Date(iso);
    if (fmtCode() === 'de') return d.toLocaleString(loc());
    if (isNaN(d)) return iso || '–';
    const p = n => String(n).padStart(2, '0');
    return `${fmtDate(`${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`)} ${p(d.getHours())}:${p(d.getMinutes())}`;
  } catch (e) { return iso || '–'; }
};
/* Datumseingabe nach Format: Text → ISO (JJJJ-MM-TT) oder '' (unlesbar). Schrägstrich/Bindestrich je nach Format, Punkt immer
   Tag.Monat.Jahr; eine Zahl über 12 entscheidet selbst (wie parse_datum im Programm). */
function datumEingabeParse(t) {
  t = String(t || '').trim();
  let y, mo, d, m;
  if ((m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t))) { y = +m[1]; mo = +m[2]; d = +m[3]; }
  else if ((m = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(t))) { d = +m[1]; mo = +m[2]; y = +m[3]; }
  else if ((m = /^(\d{1,2})([\/-])(\d{1,2})\2(\d{4})$/.exec(t))) {
    const a = +m[1], b = +m[3]; y = +m[4];
    if (fmtCode() === 'en-US') { mo = a; d = b; if (mo > 12 && d <= 12) [mo, d] = [d, mo]; }
    else { d = a; mo = b; if (mo > 12 && d <= 12) [d, mo] = [mo, d]; }
  } else return '';
  const dt = new Date(Date.UTC(y, mo - 1, d));
  if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return '';
  return `${String(y).padStart(4, '0')}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
}
const datumEingabeAnzeige = iso => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || '');
  if (!m) return iso || '';
  return fmtCode() === 'en-US' ? `${m[2]}/${m[3]}/${m[1]}` : fmtCode() === 'en-GB' ? `${m[3]}/${m[2]}/${m[1]}` : `${m[3]}.${m[2]}.${m[1]}`;
};
const fmtBytes = n => (n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(0) + ' KB' : (n / 1048576).toLocaleString(loc(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' MB');
const gbText = gb => Number(gb).toLocaleString(loc(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' GB';
const nfmt = n => Number(n || 0).toLocaleString(loc());
const randHex = n => Array.from(crypto.getRandomValues(new Uint8Array(n)), b => b.toString(16).padStart(2, '0')).join('').slice(0, n);
const extOf = name => (name.split('.').pop() || '').toLowerCase();

async function api(path, opts) {
  const r = await fetch(path, opts);
  let data = null;
  if ((r.headers.get('content-type') || '').includes('json')) data = await r.json().catch(() => null);
  if (!r.ok) {
    const fe = new Error((data && data.fehler) || tx('tq2.fehler', { s: r.status }));
    fe.daten = data;                         // 0.14.5: Zusatzangaben der Fehlermeldung (z. B. „aelter“ für die Rückfrage)
    throw fe;
  }
  return data;
}
const post = async (p, body) => {
  const r = await api(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
  if (!/^\/api\/(ping|bye)/.test(p)) refreshUndo();
  return r;
};

/* ── Fehler der Oberfläche ins Protokoll (0.9.5) ───────────────────────────
   Unbehandelte JavaScript-Fehler gehen an den Server (babierlos.log, Kennzeichnung „[Oberfläche]“). Pfade, Adressen und
   Schlüssel entfernt der Server; hier nur Begrenzung: dieselbe Meldung höchstens einmal je Minute, höchstens 20 je Seitenaufruf. */
const OF = { zeit: new Map(), n: 0 };
function oberflaecheFehlerMelden(art, meldung, stapel, quelle, zeile, spalte) {
  try {
    const m = String(meldung || '').slice(0, 300);
    if (!m || /^ResizeObserver loop/.test(m)) return;
    const jetzt = Date.now(), schl = art + '|' + m + '|' + quelle + '|' + zeile;
    if (OF.n >= 20 || (OF.zeit.has(schl) && jetzt - OF.zeit.get(schl) < 60000)) return;
    OF.zeit.set(schl, jetzt); OF.n++;
    fetch('/api/oberflaeche/fehler', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ art, meldung: m, stapel: String(stapel || '').slice(0, 600), quelle: String(quelle || '').slice(0, 200), zeile, spalte }) })
      .catch(() => {});
  } catch (e) { /* die Fehlererfassung darf nie selbst einen Fehler auslösen */ }
}
window.addEventListener('error', ev => oberflaecheFehlerMelden('error', ev.message || (ev.error && ev.error.message), ev.error && ev.error.stack, ev.filename, ev.lineno, ev.colno));
window.addEventListener('unhandledrejection', ev => { const r = ev.reason; oberflaecheFehlerMelden('unhandledrejection', r && r.message ? r.message : String(r), r && r.stack, '', 0, 0); });
/* ── Ende Fehler der Oberfläche ─────────────────────────────────────────── */

/* Welcher Browser zeigt dieses Fenster gerade? (aus dem Browser selbst ermittelt, nicht geraten) */
function detectBrowser() {
  try {
    const ua = navigator.userAgent || '';
    const uad = navigator.userAgentData;
    if (uad && uad.brands && uad.brands.length) {
      const names = uad.brands.map(b => b.brand);
      const ver = b => (uad.brands.find(x => x.brand === b) || {}).version || '';
      for (const [key, label] of [['Microsoft Edge', 'Microsoft Edge'], ['Opera', 'Opera'], ['Brave', 'Brave'], ['Google Chrome', 'Google Chrome']])
        if (names.includes(key)) return `${label} ${ver(key)}`.trim();
      if (names.includes('Chromium')) return `Chromium ${ver('Chromium')}`.trim();
    }
    let m;
    if ((m = ua.match(/Firefox\/(\d+)/))) return 'Firefox ' + m[1];
    if ((m = ua.match(/Edg\/(\d+)/))) return 'Microsoft Edge ' + m[1];
    if ((m = ua.match(/Chrome\/(\d+)/))) return 'Chromium/Chrome ' + m[1];
    return tx('bn.18');
  } catch (e) { return tx('bn.19'); }
}
const BROWSER_HIER = detectBrowser();

/* ── Zustand ───────────────────────────────────────────────────────────── */
/* Linux-Entwurf: Beispieltexte je Plattform (S.info.plattform kommt aus /api/state) */
/* Sprachdateien (Entwurf 1.4.0, Teil B): S.texte kommt von /api/sprache (aktive Sprache, Deutsch als Rückfall).
   Platzhalter {name}, Begriffsverweis {@begriff.x}, Mehrzahl über txn(). Fehlt ein Schlüssel, steht er sichtbar da. */
function _tEinsetzen(text, args, tiefe) {
  if (tiefe > 5) return text;
  text = text.replace(/\{@([a-z0-9_]+(?:\.[a-z0-9_]+)+)\}/g, (m, k) => (S.texte && typeof S.texte[k] === 'string') ? _tEinsetzen(S.texte[k], args, tiefe + 1) : m);
  return text.replace(/\{([a-z_][a-z0-9_]*)\}/g, (m, k) => (args && k in args) ? String(args[k]) : m);
}
function tx(key, args) { const v = S.texte && S.texte[key]; return typeof v === 'string' ? _tEinsetzen(v, args || {}, 0) : key; }
function txn(key, n, args) { return tx(key + (n === 1 ? '.eins' : '.viele'), Object.assign({ n }, args || {})); }
function bsp(win, lin) { return (S.info && S.info.plattform === 'linux') ? lin : win; }
const S = {
  info: null, q: '', bereich: 'alles', f: { korr: '', typ: '', tag: '', jahr: '', ordner: '', ocr: '', papierkorb: false, pruefen: false, faellig: false, neu: false },
  sort: 'datum', desc: true, sortUser: false, items: [], total: 0, facets: null, sel: new Set(),
  active: null, meta: null, dirty: false, reqId: 0, jobsSig: null, open: {}, expand: {}, lost: 0, ende: false, endePruefung: false,
  jobsModal: null, viewerKey: '', sortAlt: null, faellWeg: false,
  ff: [], summen: {}, ansichten: [], felderDef: [],
};

/* ── Toasts ────────────────────────────────────────────────────────────── */
function toast(msg, kind = '', action = null, ms = 5000) {
  const t = h('div', { class: 'toast ' + kind, role: 'status' },
    icon(kind === 'err' ? 'warn' : kind === 'ok' ? 'check' : 'info'), h('span', {}, msg),
    action ? h('button', { class: 'btn small', onclick: () => { t.remove(); action.fn(); } }, action.label) : null);
  $('#toasts').append(t);
  setTimeout(() => t.remove(), action ? ms + 4000 : ms);
}
/* Fehlermeldung; bei bekannten Archivschäden mit Knopf zur Abhilfe (0.2.42: „Metadaten-Datei fehlt“) */
const fail = e => {
  if (netzFehler(e)) { pruefeEnde(); return toast(tx('bn.20'), 'err', null, 4000); }
  const msg = e.message || String(e);
  if (/Metadaten-Datei des Dokuments fehlt/.test(msg)) return toast(msg, 'err', { label: tx('bn.21'), fn: () => openReparatur() }, 15000);
  return toast(msg, 'err', null, 8000);
};

/* ── 0.6.1: Programm beendet (z. B. über das Symbol im Infobereich) → Fenster schließt sich ──────── */
/* fetch meldet „Failed to fetch“ (TypeError), wenn das Programm nicht mehr läuft. Erst nach einer zweiten
   Rückfrage gilt es als beendet – so lösen kurze Störungen (z. B. Aufwachen aus dem Ruhezustand) nichts aus. */
const netzFehler = e => e instanceof TypeError;
async function programmErreichbar() {
  for (let i = 0; i < 2; i++) {
    try { await fetch('/api/ping', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); return true; }
    catch (e) { if (i === 0) await new Promise(r => setTimeout(r, 800)); }
  }
  return false;
}
async function pruefeEnde() {
  if (S.ende || S.endePruefung) return S.ende;
  S.endePruefung = true;
  try { if (!(await programmErreichbar())) zeigeBeendet(); } finally { S.endePruefung = false; }
  return S.ende;
}
function zeigeBeendet(wie) {
  if (S.ende) return;
  S.ende = true;
  const verloren = S.dirty;
  S.dirty = false;                          // Server ist weg: nichts mehr zu speichern, kein Nachfragen beim Schließen
  // Symbolvorrat (<svg> mit <symbol>) behalten – sonst blieben alle Symbole leer (so bis 0.6.0 bei „Beenden“)
  const symbole = [...document.body.children].filter(e => e.querySelector && e.querySelector('symbol'));
  document.body.replaceChildren(...symbole, h('div', { class: 'empty', id: 'beendet', style: 'padding-top:26vh' }, icon('power', 'big c-bordeaux'),
    h('h2', {}, tx('bn.23')),
    h('p', {}, wie || bsp(tx('bn.24'), tx('bn.24_lin'))),
    verloren ? h('div', { class: 'note err' }, tx('bn.25')) : null,
    h('p', {}, bsp(tx('bn.26'), tx('bn.26_lin'))),
    h('button', { class: 'btn primary', onclick: () => window.close() }, icon('x', 'sm'), tx('bn.27'))));
  document.title = tx('bn.28');
  // Programmfenster (Chromium/Edge/Chrome im eigenen Fenster) lassen sich so schließen; ein normaler Browser-Tab
  // verweigert das – dann bleibt diese Seite stehen. Mit verlorenen Änderungen bleibt sie bewusst sichtbar.
  if (!verloren) setTimeout(() => { try { window.close(); } catch (e) { /* nicht erlaubt */ } }, 1200);
}

/* ── Scannen (0.10.0) ──────────────────────────────────────────────────────
   Die Oberfläche zum Scan-Modul (scan.js) wird erst geladen, wenn sie gebraucht wird: Scanner eingeschaltet und „Scannen“ gedrückt,
   oder „Scanner einrichten“ in den Einstellungen. Ist das Modul aus, wird nichts geladen. */
let scanGeladen = null;
function scanLaden() {
  if (!scanGeladen) {
    scanGeladen = new Promise((ok, nein) => {
      const sk = document.createElement('script');
      sk.src = '/static/scan.js';
      sk.onload = () => ok();
      sk.onerror = () => { scanGeladen = null; nein(new Error(tx('bn.29'))); };
      document.head.append(sk);
    });
  }
  return scanGeladen;
}
const scanOeffnen = (fn, ...args) => {
  window.BB = { h, icon, openDialog, confirmBox, api, post, toast, fail, S, refreshState, renderTools, openJobs, tx, txn, loc };   // Bausteine für scan.js
  return scanLaden().then(() => window.BBScan[fn](...args)).catch(fail);
};

/* ── Handy-Übergabe (1.11.0) ───────────────────────────────────────────────
   Wie das Scannen: handy.js wird erst geladen, wenn „Vom Handy“ gedrückt wird. Bis dahin ist nichts davon im Speicher. */
let handyGeladen = null;
function handyLaden() {
  if (!handyGeladen) {
    handyGeladen = new Promise((ok, nein) => {
      const sk = document.createElement('script');
      sk.src = '/static/handy.js';
      sk.onload = () => ok();
      sk.onerror = () => { handyGeladen = null; nein(new Error(tx('handy.laedt_nicht'))); };
      document.head.append(sk);
    });
  }
  return handyGeladen;
}
const handyOeffnen = () => {
  window.BB = { h, icon, openDialog, confirmBox, api, post, toast, fail, S, refreshState, renderTools, openJobs, tx, txn, loc };   // Bausteine für handy.js
  return handyLaden().then(() => window.BBHandy.openHandy()).catch(fail);
};

/* ── Dialoge ───────────────────────────────────────────────────────────── */
const modalStack = [];
function openDialog(o) {
  // 0.14.8: klickDaneben = false → ein Klick auf den abgedunkelten Hintergrund schließt nicht (Scan-Fenster während des Scans)
  const handle = { closable: o.closable !== false, klickDaneben: o.klickDaneben !== false };
  const ov = h('div', { class: 'overlay', onmousedown: e => { if (e.target === ov && handle.closable && handle.klickDaneben) handle.close(); } });
  handle.el = ov;
  handle.close = () => {
    ov.remove();
    const i = modalStack.indexOf(handle);
    if (i >= 0) modalStack.splice(i, 1);
    if (o.onclose) o.onclose();
  };
  const dlg = h('div', { class: 'dialog ' + (o.cls || ''), role: 'dialog', 'aria-modal': 'true' },
    h('div', { class: 'dtitle' }, o.icon ? icon(o.icon, 'c-' + (o.color || 'blue')) : null, h('span', {}, o.title),
      handle.closable ? h('button', { class: 'x', title: tx('dlg.schliessen'), 'aria-label': tx('dlg.schliessen'), onclick: handle.close }, icon('x', 'sm')) : null),
    h('div', { class: 'dcontent' }, o.body),
    o.footer ? h('div', { class: 'dfoot' }, o.footer) : null);
  ov.append(dlg);
  $('#modals').append(ov);
  modalStack.push(handle);
  const first = dlg.querySelector('input:not([type=checkbox]):not([type=file]), textarea, select');
  if (first && o.focus !== false) setTimeout(() => first.focus(), 30);
  return handle;
}
function confirmBox({ title, text, ok = 'OK', cancel = tx('dlg.abbrechen'), danger = false, icon: ic = 'warn', color = 'gold' }) {
  return new Promise(res => {
    let done = false;
    const fin = v => { if (!done) { done = true; res(v); } };
    const d = openDialog({ title, icon: ic, color, cls: 'narrow', body: (typeof text === 'string' ? h('p', {}, text) : text), onclose: () => fin(false),
      footer: [h('button', { class: 'btn', onclick: () => d.close() }, cancel),
        h('button', { class: 'btn ' + (danger ? 'danger' : 'primary'), onclick: () => { fin(true); d.close(); } }, ok)] });
  });
}
function promptBox({ title, label, value = '', list = '', ok = 'OK', icon: ic = 'tag', color = 'orange', placeholder = '' }) {
  return new Promise(res => {
    let done = false;
    const fin = v => { if (!done) { done = true; res(v); } };
    const inp = h('input', { class: 'input', value, list: list || null, placeholder, autocomplete: 'off' });
    const go = () => { fin(inp.value.trim()); d.close(); };
    inp.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
    const d = openDialog({ title, icon: ic, color, cls: 'narrow', onclose: () => fin(null),
      body: h('div', { class: 'field' }, h('label', {}, label), inp),
      footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('dlg.abbrechen')),
        h('button', { class: 'btn primary', onclick: go }, ok)] });
  });
}

/* ── Theme ─────────────────────────────────────────────────────────────── */
function applyTheme(t) {
  document.documentElement.dataset.theme = t === 'dunkel' ? 'dark' : t === 'hell' ? 'light' : 'system';
}
async function themeSetzen(v) {
  try { await post('/api/settings', { theme: v }); S.info.einstellungen.theme = v; applyTheme(v); renderTools(); } catch (e) { fail(e); }
}
async function cycleTheme() {
  const order = ['system', 'hell', 'dunkel'];
  const cur = S.info.einstellungen.theme;
  const nxt = order[(order.indexOf(cur) + 1) % 3];
  try { await post('/api/settings', { theme: nxt }); S.info.einstellungen.theme = nxt; applyTheme(nxt); toast(tx('bn.32') + nxt); } catch (e) { fail(e); }
}

/* ── Zustand vom Programm holen ────────────────────────────────────────── */
/* Texte der festen Seite (index.html): deutscher Wortlaut steht dort als Vorgabe, hier kommt die gewählte Sprache darüber. */
function uebersetzeStatisch() {
  for (const el of document.querySelectorAll('[data-tx]')) el.textContent = tx(el.dataset.tx);
  for (const [attr, ds] of [['placeholder', 'txPh'], ['title', 'txTitle'], ['aria-label', 'txAria']])
    for (const el of document.querySelectorAll('[data-tx-' + ds.slice(2).toLowerCase() + ']')) el.setAttribute(attr, tx(el.dataset[ds]));
}
async function refreshState() {
  S.info = await api('/api/state');
  if (!S.texte) { const sp = await api('/api/sprache'); S.texte = sp.texte; S.sprache = sp.code; document.documentElement.lang = S.sprache === 'en' ? 'en' : 'de'; uebersetzeStatisch(); }   /* 1.7.1: Seitensprache = Oberflächensprache, damit Chromium keine Übersetzung anbietet */
  S.lost = 0;
  applyTheme(S.info.einstellungen.theme);
  $('#ver').textContent = tx('bn.33') + verText(S.info);
  renderStatus();
  updateBadge();
  sicherungWarnen(S.info);
  updateMelden(S.info);
  updateBanner();
  zusatzBanner();
  konfigBanner();
  scanResteBanner();
  beimStartMelden(S.info);
  if (S.info.beendet_sich) zeigeBeendet(tx('bn.34'));
}
/* 0.14.5 (Review C3, F2/F4): einmalige Hinweise – ältere Version gestartet; Programm aus einem vorübergehenden Ordner gestartet */
function beimStartMelden(i) {
  if (!i) return;
  const ag = i.aelter_gestartet;
  if (ag && S.aelterGemeldet !== ag.zeit) {
    S.aelterGemeldet = ag.zeit;
    toast(tx('bn2.aelter', { a: ag.version, n: i.version }), '', null, 15000);
  }
  // 0.15.0 (Windows-Fund 17.11.2026): Die Meldung über gerettete Scans (0.14.8: Hinweis unten rechts, nach 34 s weg) steht jetzt
  // dauerhaft als Balken oben (scanResteBanner) – solange in „Scans-nicht-importiert“ etwas liegt.
  if (i.autostart_vorlaeufig && !S.vorlaeufigGemeldet) {
    S.vorlaeufigGemeldet = true;
    toast(tx('bn.36'), 'err', null, 20000);
  }
}
/* 0.14.5 (Review C2, F2): Eine Konfigurationsdatei im Dokumentenordner ist unlesbar. Bis 0.14.4 wurde sie beim nächsten Speichern
   still überschrieben; jetzt sichert das Programm sie vorher (…json.unlesbar-<Zeit>) und meldet es hier. */
function konfigBanner() {
  const box = document.querySelector('#konfigbanner');
  if (!box) return;
  const liste = (S.info && S.info.konfig_meldungen) || [];
  if (!liste.length || S.konfigWeg === liste.map(m => m.datei + m.kopie).join('|')) { box.replaceChildren(); return; }
  box.replaceChildren(h('div', { class: 'banner err', role: 'alert' }, icon('warn', 'sm c-bordeaux'),
    h('span', {}, h('b', {}, tx('bn.37')), liste.map(m => 'konfig\\' + m.datei + (m.kopie ? tx('bn.39') + m.kopie + ')' : tx('bn.40'))).join('; '),
      tx('rest.konfig_schluss')),
    h('button', { class: 'btn small', title: tx('bn.41'), onclick: () => { S.konfigWeg = liste.map(m => m.datei + m.kopie).join('|'); konfigBanner(); } }, tx('bn.42'))));
}
/* 0.15.1 (Entscheidung Nutzer 17.11.2026 16:50): Knopf „Inhaltsverzeichnis öffnen“ – das Programm öffnet die Datei selbst (os.startfile),
   denn file://-Links aus der Oberfläche blockiert der Browser. Fehlt die Datei, schreibt das Programm sie erst. */
const INHALT_SATZ = () => tx('inhalt.00');   // Funktion: Texte stehen erst nach dem Laden der Sprachdatei bereit
function inhaltKnopf(id) {
  return h('button', { class: 'btn small', id, onclick: async () => { try { await post('/api/inhaltsverzeichnis/oeffnen', {}); } catch (e) { fail(e); } } },
    icon('book', 'sm c-blue'), tx('inhalt.01'));
}
/* 0.15.0 (Windows-Fund 17.11.2026: der Hinweis auf gerettete Scans verschwand nach 34 s): dauerhafter Balken, solange in
   „Scans-nicht-importiert“ etwas liegt. Das Programm sieht den Ordner bei jeder Abfrage neu an – gelöscht oder geleert, ist der
   Balken weg. „Ausblenden“ gilt nur für den jetzigen Inhalt; kommen neue Scans dazu, erscheint er wieder. */
function scanResteBanner() {
  const box = document.querySelector('#scanrestebanner');
  if (!box) return;
  const r = S.info && S.info.scan_reste_ordner;
  if (!r || !r.da || r.ausgeblendet || S.scanResteWeg === r.signatur) { box.replaceChildren(); return; }
  box.replaceChildren(h('div', { class: 'banner err updb', role: 'alert', id: 'scanreste' }, icon('warn', 'sm c-bordeaux'),
    h('span', {}, h('b', {}, tx('bn.43')), tx('bn2.scans', { kurz: r.kurz, verb: r.verb, rest: r.nicht_geloescht })),
    h('button', { class: 'btn small primary', onclick: () => post('/api/open-folder', { was: 'scans' }).catch(fail) }, icon('folder', 'sm'), tx('bn.45')),
    h('button', { class: 'btn small', title: tx('bn.46'), onclick: async () => {
      S.scanResteWeg = r.signatur; scanResteBanner();
      try { await post('/api/scan-reste/ausblenden', { signatur: r.signatur }); } catch (e) { fail(e); }
    } }, tx('bn.47'))));
}
/* 0.14.5 (Review C2, F3): Der Dokumentenordner wurde zuletzt mit einer neueren Version geöffnet → nur nach Rückfrage öffnen.
   Gibt true zurück, wenn der Nutzer bestätigt hat (dann schickt der Aufrufer die Anfrage mit der Bestätigung erneut). */
/* 1.9.1: Der eingetragene Dokumentenordner existiert nicht → nur nach Rückfrage neu und leer anlegen (schützt vor Tippfehlern). */
function neuAbgelehnt(er) { return !!(er && er.daten && er.daten.neu); }    // 1.9.1: die Antwort ist die Rückfrage „Ordner nicht vorhanden“, kein Fehler
async function neuBestaetigen(er) {
  if (!neuAbgelehnt(er)) return false;
  return confirmBox({ title: tx('ordner.neu_titel'), text: er.message, ok: tx('ordner.neu_ok'), icon: 'folder', color: 'orange' });
}
async function aelterBestaetigen(er) {
  const v = er && er.daten && er.daten.aelter;
  if (!v) return false;
  return confirmBox({ title: tx('bn.48'), text: er.message + tx('bn.49'), ok: tx('bn.50'), danger: true, icon: 'warn', color: 'gold' });
}
/* 0.2.28: Fehlgeschlagene Sicherung nicht nur leise in der Statusleiste, sondern als deutlicher Hinweis –
   einmal je Fehlversuch (auch nach dem Neustart, wenn die Sicherung beim Beenden gescheitert war). */
function sicherungWarnen(i) {
  if (!i || !i.konfiguriert || !i.sicherung || !i.sicherung.eingerichtet || i.sicherung.laeuft || siDlg) return;
  const l = i.sicherung.letzte || {}, oeffnen = { label: tx('bn.51'), fn: () => openSicherung() };
  if (l.zeit_ts && l.ok === false && l.erfolg_ts !== l.zeit_ts && l.fehler_art !== 'abbruch') {
    if (S.siGemeldet === l.zeit_ts) return;
    S.siGemeldet = l.zeit_ts;
    const wann = { manuell: '', start: tx('bn.52'), stuendlich: tx('bn.53'), immer: tx('bn.54'), ende: tx('bn.55') }[l.grund] || '';
    toast((l.fehler_art === 'teilweise' ? tx('bn.56') + wann + tx('bn.57') : tx('bn.58') + wann + tx('bn.59')) + (l.text || ''), 'err', oeffnen, 20000);
    return;
  }
  const alter = i.sicherung.erfolg_alter_s;
  if (!S.siAltGemeldet && alter !== null && alter !== undefined && alter > 3 * 86400) {
    S.siAltGemeldet = true;
    toast(tx('bn2.sicher_alt', { v: alter < 5400 ? tx('bn2.d_min', { n: Math.round(alter / 60) }) : alter < 172800 ? tx('bn2.d_std', { n: Math.round(alter / 3600) }) : tx('bn2.d_tage', { n: Math.round(alter / 86400) }) }), 'err', oeffnen, 15000);
  }
}
/* 0.9.17: Auswahlliste der Korrespondenten alphabetisch (deutsche Reihenfolge, Groß-/Kleinschreibung egal). Die Seitenleiste behält
   ihre Reihenfolge nach Häufigkeit; hier zählt das Wiederfinden eines Namens. */
function korrNamenAlphabetisch(liste) {
  return (liste || []).map(x => x.name).sort((a, b) => a.localeCompare(b, 'de', { sensitivity: 'base' }) || (a < b ? -1 : a > b ? 1 : 0));
}
async function refreshFacets() {
  if (!S.info.konfiguriert) return;
  S.facets = await api('/api/facets');
  $('#dl-korr').replaceChildren(...korrNamenAlphabetisch(S.facets.korrespondenten).map(v => h('option', { value: v })));
  $('#dl-typ').replaceChildren(...S.facets.typ_vorschlaege.map(x => h('option', { value: x })));
  $('#dl-tag').replaceChildren(...S.facets.tags.map(x => h('option', { value: x.name })));
  S.felderDef = S.facets.felder || [];
  S.ansichten = S.facets.ansichten || [];
  renderSide();
  updateFaellBanner();
}
/* Papierkorb mitsuchen (0.2.39): Einstellung „suche_papierkorb“; wirkt nur bei einem Suchbegriff und nicht in den Sonderansichten */
const suchePkAn = () => !!((S.info && S.info.einstellungen) || {}).suche_papierkorb;
const suchePkAktiv = () => suchePkAn() && S.q.trim() !== '' && !isSpecialView();
function docQuery(offset, limit = PAGE) {
  const p = new URLSearchParams({ q: S.q, sort: S.sort, richtung: S.desc ? 'ab' : 'auf', offset: String(offset), limit: String(limit) });
  for (const k of ['korr', 'typ', 'tag', 'jahr', 'ordner', 'ocr']) if (S.f[k]) p.set(k, S.f[k]);
  if (S.bereich && S.bereich !== 'alles' && S.q.trim()) p.set('bereich', S.bereich);   // 1.3.0: Suchbereich
  if (S.f.papierkorb) p.set('papierkorb', '1');
  if (suchePkAktiv()) p.set('mit_papierkorb', '1');       // 0.2.39: Papierkorb mitsuchen (nur mit Suchbegriff)
  if (S.f.pruefen) p.set('pruefen', '1');
  if (ohneFilter()) p.set('ohne_posteingang', '1');       // 1.13.1: mit Suchbegriff lässt das Programm die Angabe außer Acht
  if (S.f.neu) p.set('neu', '1');
  if (S.f.faellig) p.set('faellig', '1');
  if (S.ff.length) p.set('felder', JSON.stringify(S.ff));
  return p.toString();
}
async function loadDocs(reset = true) {
  if (!S.info || !S.info.konfiguriert) return;
  const my = ++S.reqId;
  if (reset) S.idxFertigGeladen = S.info ? S.info.index_fertig : null;      // 0.14.9: Stand der Index-Läufe beim Laden der Liste
  try {
    let r;
    if (reset) r = await api('/api/docs?' + docQuery(0));
    else {
      // 1.13.1: beim Nachladen die ganze Liste neu holen. Hat ein Dokument seit dem letzten Laden den Platz gewechselt (z. B. neues Datum),
      // passt der Versatz nicht mehr: Eine Zeile erschien doppelt, eine andere fehlte.
      const ziel = S.items.length + PAGE, je = new Map();
      for (let von = 0; von < ziel; von += 500) {
        r = await api('/api/docs?' + docQuery(von, Math.min(500, ziel - von)));
        if (my !== S.reqId) return;
        for (const i of r.items) je.set(i.id, i);
        if (von + r.items.length >= r.total) break;
      }
      r.items = [...je.values()];
    }
    if (my !== S.reqId) return;
    S.total = r.total;
    S.totalPk = r.papierkorb_treffer || 0;
    S.summen = r.summen || {};
    S.items = r.items;
    const ids = new Set(S.items.map(i => i.id));
    for (const id of [...S.sel]) if (!ids.has(id)) S.sel.delete(id);
    renderList();
    renderSide();
  } catch (e) { fail(e); }
}
const reloadAll = async () => { await refreshFacets(); await loadDocs(true); };

/* ── Rückgängig ────────────────────────────────────────────────────────── */
let undoTimer = null;
function refreshUndo() {
  clearTimeout(undoTimer);
  undoTimer = setTimeout(async () => {
    if (!S.info || !S.info.konfiguriert) return;
    try { S.undo = await api('/api/rueckgaengig'); } catch (e) { return; }
    updateUndoBtn();
  }, 120);
}
function updateUndoBtn() {
  const b = $('#undobtn');
  if (!b) return;
  const u = S.undo || { anzahl: 0, text: '' };
  b.disabled = !u.anzahl;
  b.title = u.anzahl ? tx('bn2.rueckgaengig', { t: u.text }) + (u.anzahl > 1 ? tx('bn2.weitere', { n: u.anzahl - 1 }) : '') : tx('bn.64');
}
let undoBusy = false;
async function doUndo() {
  if (undoBusy) return;
  if (S.dirty) {
    const ok = await confirmBox({ title: tx('bn.65'), text: tx('bn.66'), ok: tx('bn.67'), danger: true, icon: 'undo', color: 'teal' });
    if (!ok) return;
    S.dirty = false;
  }
  undoBusy = true;
  try {
    const r = await post('/api/rueckgaengig');
    toast(tx('bn.68') + r.text, 'ok');
    const id = S.active;
    S.active = null; S.meta = null;
    await reloadAll();
    if (id && S.items.some(x => x.id === id)) {
      try { S.meta = await api('/api/doc/' + id); S.active = id; } catch (e) { S.meta = null; S.active = null; }
      renderList();
    }
    renderDetail();
  } catch (e) { fail(e); } finally { undoBusy = false; refreshUndo(); }
}
const undoAction = { get label() { return tx('bn.69'); }, fn: () => doUndo() };

/* ── Kopfleiste ────────────────────────────────────────────────────────── */
function tbtn(ic, color, label, onclick, extra = {}) {
  return h('button', { class: 'tbtn ' + (extra.primary ? 'primary' : '') + (extra.cls ? ' ' + extra.cls : ''), title: extra.title || label, onclick, id: extra.id || null },
    icon(ic, extra.primary ? '' : 'c-' + color), h('span', { class: 'tl' }, label), extra.badge ? h('span', { class: 'badge', id: 'jobbadge', hidden: true }, '0') : null);
}
let menuEl = null;
document.addEventListener('click', () => { if (menuEl) menuEl.hidden = true; });
function renderTools() {
  const t = $('#tools');
  t.replaceChildren();
  const menu = h('div', { class: 'menu', hidden: true });
  const item = (ic, color, txt, fn) => h('button', { onclick: () => { menu.hidden = true; fn(); } }, icon(ic, 'c-' + color), txt);
  const un = updateNeu(S.info);
  put(menu,
    un ? item('download', 'green', tx('menue.neue_version', { version: un.version }), openUpdate) : null,
    un ? h('hr') : null,
    item('book', 'blue', tx('menue.handbuch'), () => window.open('/handbuch', '_blank')),
    item('gear', 'slate', tx('menue.systempruefung'), openSystemcheck),
    item('info', 'blue', tx('menue.info'), openInfo),
    h('hr'),
    item('power', 'bordeaux', tx('menue.beenden'), quitApp));
  // „Verwalten“ (0.2.27): Aktionen gehören nicht unter „Hilfe“
  const wmenu = h('div', { class: 'menu', hidden: true });
  const witem = (ic, color, txt, fn) => h('button', { onclick: () => { wmenu.hidden = true; fn(); } }, icon(ic, 'c-' + color), txt);
  wmenu.append(
    witem('book', 'blue', tx('menue.inhaltsverzeichnis'), async () => { try { await post('/api/inhaltsverzeichnis/oeffnen', {}); } catch (e) { fail(e); } }),
    witem('folder', 'teal', tx('menue.originale'), async () => { try { await post('/api/open-folder', { was: 'originale' }); } catch (e) { fail(e); } }),
    h('hr'),
    witem('funnel', 'violet', tx('menue.regeln'), openRules),
    witem('gear', 'slate', tx('menue.tags_verwalten'), () => openVerwaltung()),
    witem('person', 'violet', tx('menue.korr_erkennung'), () => openKorrErkennung()),
    witem('euro', 'green', tx('menue.felder'), () => openFelder()),
    witem('funnel', 'violet', tx('menue.ansichten'), () => openAnsichten()),
    h('hr'),
    witem('broom', 'orange', tx('menue.aufraeumen'), openAufraeumen),
    witem('folder', 'teal', tx('menue.geloeschte_originale'), openQuellabgleich),
    witem('ocr', 'blue', tx('menue.schlechte_ocr'), openTextqualitaet),
    witem('check', 'green', tx('menue.reparieren'), () => openReparatur()),
    witem('refresh', 'teal', tx('menue.index_neu'), () => indexNeu(true)));
  const ans = S.info && S.info.einstellungen ? S.info.einstellungen : {};
  const vmenu = h('div', { class: 'menu', hidden: true });
  const vitem = (on, txt, fn) => h('button', { role: 'menuitemradio', 'aria-checked': on ? 'true' : 'false', onclick: () => { vmenu.hidden = true; fn(); } },
    h('span', { class: 'vchk' }, on ? '✓' : ''), txt);
  const fokus = $('#main').classList.contains('fokus');
  vmenu.append(
    vitem(ans.ansicht !== 'vier', tx('ansicht.standard'), () => setAnsicht({ ansicht: 'standard' })),
    vitem(ans.ansicht === 'vier', tx('ansicht.vier'), () => setAnsicht({ ansicht: 'vier' })),
    h('hr'),
    vitem(ans.filter_sichtbar !== false, tx('ansicht.filterleiste'), () => setAnsicht({ filter_sichtbar: ans.filter_sichtbar === false })),
    vitem(fokus, tx('ansicht.liste_ausblenden'), toggleFokus),
    h('hr'),
    vitem(ans.dichte !== 'kompakt', tx('ansicht.liste_normal'), () => setAnsicht({ dichte: 'normal' })),
    vitem(ans.dichte === 'kompakt', tx('ansicht.liste_kompakt'), () => setAnsicht({ dichte: 'kompakt' })),
    vitem(ans.liste_tags !== false, tx('ansicht.tags_liste'), () => setAnsicht({ liste_tags: ans.liste_tags === false })),
    vitem(ans.suche_papierkorb === true, tx('ansicht.papierkorb_suchen'), () => setAnsicht({ suche_papierkorb: ans.suche_papierkorb !== true })),
    h('hr'),
    h('div', { class: 'vkopf' }, tx('ansicht.erscheinungsbild')),
    ...[['hell', tx('ansicht.hell')], ['dunkel', tx('ansicht.dunkel')], ['system', tx('ansicht.system')]].map(([v, l]) => vitem((ans.theme || 'system') === v, l, () => themeSetzen(v))),
    h('hr'),
    vitem(ans.kopf_nur_symbole === true, tx('ansicht.kopf_symbole'), () => setAnsicht({ kopf_nur_symbole: ans.kopf_nur_symbole !== true })),
    h('hr'),
    ...[80, 90, 100, 110, 125].map(z => vitem((Number(ans.zoom) || 100) === z, (z === 100 ? tx('ansicht.groesse_standard', { z }) : tx('ansicht.groesse', { z })), () => setAnsicht({ zoom: z }))),
    h('hr'),
    h('button', { onclick: () => { vmenu.hidden = true; resetLayout(); } }, h('span', { class: 'vchk' }), tx('ansicht.fenster_zuruecksetzen')));
  const viewBtn = h('button', { class: 'tbtn', title: tx('tool.ansicht'), onclick: e => { e.stopPropagation(); if (menuEl && menuEl !== vmenu) menuEl.hidden = true; vmenu.hidden = !vmenu.hidden; menuEl = vmenu; } },
    icon('eye', 'c-teal'), h('span', { class: 'tl' }, tx('tool.ansicht')), icon('chev', 'sm'));
  const verwBtn = h('button', { class: 'tbtn', title: tx('tool.verwalten_titel'), onclick: e => { e.stopPropagation(); if (menuEl && menuEl !== wmenu) menuEl.hidden = true; wmenu.hidden = !wmenu.hidden; menuEl = wmenu; } },
    icon('folder', 'c-orange'), h('span', { class: 'tl' }, tx('tool.verwalten')), icon('chev', 'sm'));
  const helpBtn = h('button', { class: 'tbtn', title: tx('tool.hilfe'), onclick: e => { e.stopPropagation(); if (menuEl && menuEl !== menu) menuEl.hidden = true; menu.hidden = !menu.hidden; menuEl = menu; } },
    icon('book', 'c-blue'), h('span', { class: 'tl' }, tx('tool.hilfe')), icon('chev', 'sm'));
  const pill = S.info && S.info.eingang.aktiv ? h('span', { class: 'pill', title: tx('tool.eingang_ueberwacht', { pfad: S.info.eingang.pfad }) }, tx('tool.eingang_aktiv')) : null;
  const scanAn = ((S.info && S.info.einstellungen) || {}).scan_aktiv;
  $('#aktionen').replaceChildren();
  put($('#aktionen'), h('div', { class: 'aktgruppe' },
    tbtn('import', 'green', tx('tool.importieren'), () => openImport(), { title: tx('tool.importieren_titel') }),
    // 1.4.0: „Scannen“ steht immer da. Ohne eingerichteten Scanner ist der Knopf hervorgehoben und öffnet „Scanner einrichten“ (Handlungsbedarf).
    scanAn ? tbtn('pages', 'blue', tx('tool.scannen'), () => scanOeffnen('openScan'), { title: tx('tool.scannen_titel') })
      : tbtn('pages', 'blue', tx('tool.scannen'), () => scanOeffnen('openScanSetup'), { title: tx('tool.scannen_einrichten_titel'), cls: 'einrichten' }),
    tbtn('cloud', 'teal', tx('handy.knopf'), () => handyOeffnen(), { title: tx('handy.knopf_titel') })), pill);
  put(t,
    tbtn('jobs', 'teal', tx('tool.auftraege'), () => openJobs(), { badge: true, title: tx('tool.auftraege_titel') }),
    tbtn('undo', 'teal', tx('tool.rueckgaengig'), () => doUndo(), { id: 'undobtn', title: tx('tool.rueckgaengig_titel') }),
    tbtn('gear', 'slate', tx('tool.einstellungen'), openSettings),
    h('div', { class: 'menuwrap' }, verwBtn, wmenu),
    h('div', { class: 'menuwrap' }, viewBtn, vmenu),
    h('div', { class: 'menuwrap' }, helpBtn, menu));
  updateBadge();
  updateUndoBtn();
}
function updateBadge() {
  const b = $('#jobbadge');
  if (!b || !S.info) return;
  const n = S.info.jobs.filter(j => j.state === 'wartet' || j.state === 'laeuft').length;
  b.textContent = n;
  b.hidden = n === 0;
}

/* ── Index: Fortschritt, Hinweis bei langer Dauer, „Index neu anlegen“ (0.2.19) ─ */
function indexText(ix) {
  if (!ix || !ix.total) return tx('bn.70');
  return tx('bn2.index', { a: nfmt(ix.done), b: nfmt(ix.total) }) + (ix.dauer_s >= 5 ? tx('bn2.dauer', { s: Math.round(ix.dauer_s) }) : '');
}
async function indexNeu(ask = true) {
  if (ask) {
    const ok = await confirmBox({ title: tx('bn.73'), text: tx('bn.74'), ok: tx('bn.75'), icon: 'refresh', color: 'teal' });
    if (!ok) return;
  }
  try { await post('/api/index/neu'); toast(tx('bn.76'), 'ok', null, 2500); await refreshState(); updateIndexBanner(); renderStatus(); }
  catch (e) { fail(e); }
}
/* 0.14.9: Statt „Noch keine Dokumente“ ein Hinweis, solange der Suchindex für diesen Dokumentenordner aufgebaut wird */
function indexLeerHinweis() {
  const ix = S.info && S.info.index;
  return h('div', { class: 'empty', id: 'idxleer' }, icon('refresh', 'big c-blue spin'),
    h('div', {}, tx('bn.77')),
    h('p', {}, tx('bn.78'),
      h('b', {}, tx('bn.79')), tx('bn.80')),
    h('p', { class: 'hint', id: 'idxleer-fort' }, indexText(ix)));
}
function updateIndexBanner() {
  const box = document.querySelector('#idxbanner');
  if (!box || !S.info) return;
  const i = S.info, ix = i.index, kids = [];
  const fort = document.querySelector('#idxleer-fort');
  if (fort) fort.textContent = indexText(ix);
  if (i.indexiert_gerade && ix) {
    const pct = ix.total ? Math.round(100 * ix.done / ix.total) : 0;
    kids.push(h('div', { class: 'banner' + (ix.langsam ? ' warn' : '') },
      icon('refresh', 'sm c-blue spin'),
      h('span', {}, ix.voll ? tx('bn.82') : tx('bn.83'), h('b', {}, indexText(ix).replace(/^Index: /, '')),
        ix.total ? tx('bn2.pct', { p: pct }) : '', tx('bn.85')),
      ix.total ? h('progress', { max: ix.total, value: ix.done, class: 'idxprog' }) : null,
      ix.langsam ? h('button', { class: 'btn small', onclick: () => indexNeu(false), title: tx('bn.86') }, icon('refresh', 'c-teal'), tx('bn.87')) : null));
    if (ix.langsam) kids.push(h('div', { class: 'banner warn' }, icon('info', 'sm c-gold'),
      h('span', {}, tx('bn2.lang', { s: Math.round(ix.dauer_s) }) + (ix.stillstand_s >= 20 ? tx('bn2.stillstand', { s: Math.round(ix.stillstand_s) }) : '') +
        tx('bn.90'))));
  } else if (i.index_fehler) {
    kids.push(h('div', { class: 'banner err' }, icon('xcircle', 'sm c-bordeaux'), h('span', {}, i.index_fehler),
      h('button', { class: 'btn small', onclick: () => indexNeu(false) }, icon('refresh', 'c-teal'), tx('bn.91'))));
  }
  box.replaceChildren(...kids);
}

/* ── Statusleiste ──────────────────────────────────────────────────────── */
function sicherungStatus(i) {
  if (!i.konfiguriert || !i.sicherung) return null;
  const si = i.sicherung, open = () => openSicherung();
  const link = (txt, title, warn) => h('a', { onclick: open, tabindex: 0, title, style: warn ? 'color:#F5C15B' : '', onkeydown: e => { if (e.key === 'Enter') open(); } }, txt);
  if (!si.eingerichtet) return link(tx('stat.23'), tx('stat.24'), true);
  if (si.laeuft) return link(tx('stat.25'), tx('stat.26'));
  const l = si.letzte || {}, alter = si.erfolg_alter_s;
  if (l.zeit && l.ok === false && l.erfolg_ts !== l.zeit_ts) return link(tx('stat.27'), (l.text || '') + tx('stat.28'), true);
  if (alter === null || alter === undefined) return link(tx('stat.29'), tx('stat.30'), true);
  return link(tx('stat.31') + siVor(alter), tx('stat.32') + (l.erfolg_zeit ? fmtDT(l.erfolg_zeit) : '') + tx('stat.33'), alter > 3 * 86400);
}
function renderStatus() {
  const i = S.info, el = $('#status');
  if (!i) return;
  const running = i.jobs.some(j => j.state === 'wartet' || j.state === 'laeuft');
  const lost = S.lost >= 3;
  const dot = lost ? 'err' : (running || i.indexiert_gerade) ? 'warn' : '';
  const text = lost ? tx('stat.34')
    : i.indexiert_gerade ? indexText(i.index) : running ? tx('stat.35') : tx('stat.36');
  fill(el,
    h('span', {}, h('span', { class: 'dot ' + dot }), text),
    i.konfiguriert ? h('span', { title: i.archiv_pfad, class: 'arch' }, tx('stat.39') + i.archiv_pfad) : null,
    i.konfiguriert && i.stats ? h('span', {}, nfmt(i.stats.gesamt) + tx('stat.40')) : null,
    // 1.13.0: Tesseract nur noch als Warnung, wenn die Texterkennung fehlt; Fassung und Sprachen stehen in der Systemprüfung
    i.ocr.verfuegbar ? null : h('span', { id: 'stat-ocr', title: i.ocr.hinweis, style: 'color:#F5C15B' }, tx('stat.38')),
    sicherungStatus(i),
    updateStatus(i),
    h('span', { title: tx('stat.42') }, tx('stat.43') + BROWSER_HIER),
    h('a', { href: '/handbuch', target: '_blank', rel: 'noopener' }, tx('stat.44')),
    h('a', { onclick: openInfo, tabindex: 0, onkeydown: e => { if (e.key === 'Enter') openInfo(); } }, tx('stat.45')),
    h('span', { class: 'sp' }, tx('stat.copyright', { version: verText(i), autor: i.autor, jahr: i.copyright_jahr })));
}

/* ── Seitenleiste ──────────────────────────────────────────────────────── */
function isSpecialView() { return S.f.papierkorb || S.f.ocr === 'fehlt' || S.f.pruefen || S.f.faellig || S.f.neu; }
/* 1.13.1 (Nutzer, 30.12.2026): Ein Dokument ist nur an einer Stelle zu sehen: im Posteingang oder unter „Alle Dokumente“.
   Suche und Filter finden beide; Dokumente aus dem Posteingang tragen dort eine Marke. */
const ohneFilter = () => !S.f.korr && !S.f.typ && !S.f.tag && !S.f.jahr && !S.f.ordner && !isSpecialView() && !S.ff.length;
const alleAnsicht = () => ohneFilter() && !S.q.trim();
const imPosteingang = () => (S.facets && S.facets.pruefen) || 0;
function zeigePosteingang() { clearFilters(); S.f.pruefen = true; S.active = null; S.meta = null; renderDetail(); loadDocs(true); }
function postHinweis() {
  const el = $('#posthinweis'), n = imPosteingang();
  if (!el) return;
  if (alleAnsicht() && n) el.replaceChildren(h('div', { class: 'note ok trashnote' }, icon('inbox', 'sm c-green'), ' ', txn('liste.post', n, { zahl: nfmt(n) }), ' ', h('button', { class: 'btn small', onclick: zeigePosteingang }, tx('liste.post_zeigen'))));
  else el.replaceChildren();
}
function clearFilters() {
  if ((S.f.faellig || S.f.neu) && S.sortAlt) { S.sort = S.sortAlt.sort; S.desc = S.sortAlt.desc; S.sortUser = S.sortAlt.user; }   // „Fällig“ sortiert nach Fälligkeit – beim Verlassen zurück
  S.sortAlt = null;
  S.f = { korr: '', typ: '', tag: '', jahr: '', ordner: '', ocr: '', papierkorb: false, pruefen: false, faellig: false, neu: false }; S.ff = [];
}
function setFilter(k, v) {
  if (S.f.papierkorb || S.f.ocr || S.f.pruefen || S.f.faellig || S.f.neu) clearFilters();
  S.f[k] = S.f[k] === v ? '' : v;
  S.active = null; S.meta = null; renderDetail();
  loadDocs(true);
}
/* ── Fälligkeit / Erinnerungen (0.2.30) ────────────────────────────────── */
const faellInfo = () => (S.facets && S.facets.faellig && S.facets.faellig.feld) ? S.facets.faellig : null;
function faellStatusJS(iso, erledigt) {
  const fi = faellInfo();
  if (!fi || !/^\d{4}-\d{2}-\d{2}$/.test(iso || '')) return null;
  const tag = s => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10));
  const diff = Math.round((tag(iso) - tag(fi.heute)) / 86400000);
  return { status: erledigt ? 'erledigt' : diff < 0 ? 'ueberfaellig' : diff <= fi.tage ? 'bald' : 'spaeter', tage: diff };
}
function faellText(f) {
  if (!f) return '';
  if (f.status === 'erledigt') return tx('faell.erledigt');   // 1.4.2: war fest deutsch
  const n = Math.abs(f.tage);
  if (f.tage < 0) return txn('faell.seit', n);
  if (f.tage === 0) return tx('stat.48');
  if (f.tage === 1) return tx('stat.49');
  return tx('faell.in', { n });
}
const FAELL_CHIP = { ueberfaellig: ['red strong', 'warn'], bald: ['orange', 'bell'], erledigt: ['slate', 'check'], spaeter: ['gold', 'calendar'] };
function faelligPasst(m) {            // gehört das Dokument (nach dem Speichern) noch in die Ansicht „Fällig“?
  const fi = faellInfo();
  if (!fi) return true;
  const iso = (m.felder || {})[fi.feld];
  if (m.faellig_erledigt || !iso) return false;
  const st = faellStatusJS(iso, false);
  return !!st && st.status !== 'spaeter';
}
function faellNav(f) {
  const z = f.faellig;
  if (!z || !z.feld) return null;
  const n = z.ueberfaellig + z.bald;
  if (!n && !S.f.faellig) return null;
  const el = nav('bell', z.ueberfaellig ? 'bordeaux' : 'orange', tx('stat.51'), n, !!S.f.faellig, () => openFaellig());
  el.title = tx('faell.titel', { ue: z.ueberfaellig, bald: z.bald, wann: z.tage ? tx('faell.naechste', { n: z.tage }) : tx('faell.heute') });
  if (z.ueberfaellig) el.querySelector('.n').classList.add('rot');
  return el;
}
function neuNav(f) {
  const n = f.neu || 0;
  if (!n && !S.f.neu) return null;
  const el = nav('plus', 'gold', tx('stat.53'), n, !!S.f.neu, () => {
    const on = S.f.neu;
    clearFilters();
    if (!on) { S.f.neu = true; S.sortAlt = { sort: S.sort, desc: S.desc, user: S.sortUser }; S.sort = 'importiert'; S.desc = true; S.sortUser = true; }   // zuletzt importiert zuerst
    S.active = null; S.meta = null; renderDetail(); loadDocs(true);
  });
  el.title = tx('neu.titel', { n: f.neu_tage || 7 });
  return el;
}
function openFaellig() {
  const on = S.f.faellig, z = faellInfo();
  clearFilters();
  if (!on && z) {
    S.f.faellig = true;
    S.sortAlt = { sort: S.sort, desc: S.desc, user: S.sortUser };
    S.sort = 'feld:' + z.feld; S.desc = false; S.sortUser = true;
  }
  S.active = null; S.meta = null; renderDetail();
  loadDocs(true);
}
function updateFaellBanner() {
  const box = document.querySelector('#faellbanner');
  if (!box) return;
  const z = faellInfo(), an = !S.info || !S.info.einstellungen || S.info.einstellungen.erinnerung_start !== false;
  if (!z || !an || S.faellWeg || S.f.faellig || S.f.papierkorb || !(z.ueberfaellig + z.bald)) { box.replaceChildren(); return; }
  const teile = [];
  if (z.ueberfaellig) teile.push(h('b', {}, txn('faell.dok_ueber', z.ueberfaellig, { zahl: nfmt(z.ueberfaellig) })));
  if (z.bald) teile.push((z.ueberfaellig ? ', ' : '') + (z.tage ? tx('faell.bald_tage', { zahl: nfmt(z.bald), tage: z.tage }) : tx('faell.bald_heute', { zahl: nfmt(z.bald) })));
  box.replaceChildren(h('div', { class: 'banner faellb ' + (z.ueberfaellig ? 'err' : 'warn'), role: 'status' },
    icon('bell', 'sm ' + (z.ueberfaellig ? 'c-bordeaux' : 'c-orange')), h('span', {}, tx('stat.58'), ...teile),
    h('div', { class: 'knoepfe' },     // 1.12.0: beide Knöpfe rücken zusammen in die neue Zeile
      h('button', { class: 'btn small', onclick: openFaellig }, icon('bell', 'sm c-orange'), tx('stat.59')),
      h('button', { class: 'btn small', title: tx('stat.60'), onclick: () => { S.faellWeg = true; updateFaellBanner(); } }, tx('stat.61')))));
}
function nav(ic, color, label, n, active, onclick) {
  return h('button', { class: 'nav' + (active ? ' active' : ''), onclick, title: label },
    icon(ic, 'c-' + color), h('span', { class: 'lbl' }, label), n !== null ? h('span', { class: 'n' }, nfmt(n)) : null);
}
/* 0.9.20: Typen und Tags alphabetisch (deutsche Reihenfolge). Eingeklappt bleiben die 12 häufigsten sichtbar, aber alphabetisch angezeigt. */
function alphaSortiert(liste) {
  return liste.slice().sort((a, b) => a.name.localeCompare(b.name, 'de', { sensitivity: 'base' }) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
}
/* 0.13.2: zugeklappte Abschnitte je Rechner merken (Einstellung seite_zu). Browserspeicher ginge verloren, weil die lokale
   Adresse bei jedem Start wechselt – deshalb wie themen_offen über /api/settings. S.open gilt nur bis zur Antwort des Servers. */
const seiteZuListe = () => String(((S.info && S.info.einstellungen) || {}).seite_zu || '').split(',').filter(Boolean);
function gruppeZu(key) { return key in S.open ? S.open[key] === false : seiteZuListe().includes(key); }
async function gruppeUmschalten(key) {
  const zu = !gruppeZu(key);
  S.open[key] = !zu;
  const wert = seiteZuListe().filter(k => k !== key).concat(zu ? [key] : []).sort().join(',');
  if (S.info && S.info.einstellungen) S.info.einstellungen.seite_zu = wert;      // sofort gültig, Speichern danach
  renderSide();
  try { await post('/api/settings', { seite_zu: wert }); } catch (e) { /* nicht kritisch: gilt dann bis zum Neustart */ }
}
function group(key, title, ic, color, items, fkey, fmt) {
  const closed = gruppeZu(key);
  const alpha = key === 'typ' || key === 'tag';
  const list = alpha ? alphaSortiert(S.expand[key] ? items : items.slice(0, 12)) : (S.expand[key] ? items : items.slice(0, 12));
  const g = h('div', { class: 'grp' + (closed ? ' closed' : '') },
    h('div', { class: 'ghrow' },
      h('button', { class: 'gh', onclick: () => gruppeUmschalten(key) },
        icon(ic, 'c-' + color), h('span', {}, title), icon('chev', 'sm chev')),
      { korr: 'korrespondent', typ: 'typ', tag: 'tag' }[key] ? h('button', { class: 'gedit', title: tx('side.verwalten', { name: title }), 'aria-label': tx('side.verwalten_kurz', { name: title }), onclick: () => openVerwaltung({ korr: 'korrespondent', typ: 'typ', tag: 'tag' }[key]) }, '✎') : null),
    h('div', { class: 'items' },
      list.map(x => nav(ic, color, fmt ? fmt(x.name) : x.name, x.n, S.f[fkey] === x.name, () => setFilter(fkey, x.name))),
      items.length > 12 ? h('button', { class: 'more', onclick: () => { S.expand[key] = !S.expand[key]; renderSide(); } },
        S.expand[key] ? tx('stat.66') : tx('stat.alle_anz', { n: items.length })) : null,
      items.length === 0 ? h('div', { class: 'hint', style: 'padding:2px 12px' }, '–') : null));
  return g;
}
/* 1.13.0: „Importierte Ordner“ – die Liste aus Einstellungen → Import. Angezeigt wird der Ordnername; kommt er mehrfach vor,
   steht der übergeordnete Ordner davor. Der ganze Pfad steht im Hinweistext. Ein Klick filtert, gelesen wird im Ordner nichts. */
function ordnerName(pfad) {
  const teile = p => String(p).split(/[\\/]+/).filter(Boolean);
  const t = teile(pfad), name = t[t.length - 1] || pfad;
  const doppelt = ((S.facets && S.facets.ordner) || []).some(x => x.name !== pfad && (teile(x.name).pop() || '').toLowerCase() === name.toLowerCase());
  return doppelt && t.length > 1 ? `${t[t.length - 2]}/${name}` : name;
}
function ordnerGruppe(f) {
  if (!(f.ordner || []).length) return null;
  const g = group('ordner', tx('side.ordner'), 'folder', 'gold', f.ordner, 'ordner', ordnerName);
  g.id = 'grp-ordner';
  g.querySelectorAll('.nav').forEach((b, i) => { b.title = f.ordner[i].name; });
  return g;
}
function renderSide() {
  const f = S.facets, el = $('#side');
  if (!f) { el.replaceChildren(); return; }
  const none = ohneFilter();
  postHinweis();
  const jahre = f.jahre.slice();
  if (f.ohne_datum) jahre.push({ name: 'ohne', n: f.ohne_datum });
  fill(el,
    nav('inbox', 'green', tx('stat.68'), f.pruefen || 0, !!S.f.pruefen,
      () => { const on = S.f.pruefen; clearFilters(); if (!on) S.f.pruefen = true; S.active = null; S.meta = null; renderDetail(); loadDocs(true); }),
    faellNav(f),
    nav('doc', 'blue', tx('stat.69'), Math.max(0, f.gesamt - (f.pruefen || 0)), none, () => { clearFilters(); alleSucheLeeren(); S.active = null; S.meta = null; renderDetail(); loadDocs(true); }),
    f.ohne_text > 0 ? nav('warn', 'gold', tx('stat.70'), f.ohne_text, S.f.ocr === 'fehlt',
      () => { const on = S.f.ocr === 'fehlt'; clearFilters(); if (!on) S.f.ocr = 'fehlt'; loadDocs(true); }) : null,
    nav('trash', 'bordeaux', tx('side2.00'), f.papierkorb, S.f.papierkorb,
      () => { const on = S.f.papierkorb; clearFilters(); if (!on) S.f.papierkorb = true; S.active = null; S.meta = null; renderDetail(); loadDocs(true); }),
    ansichtenGruppe(),
    neuNav(f),
    group('jahre', tx('side2.01'), 'calendar', 'gold', jahre, 'jahr', n => (n === 'ohne' ? tx('side2.02') : n)),
    group('korr', tx('side2.03'), 'person', 'violet', f.korrespondenten, 'korr'),
    group('typ', tx('side2.04'), 'type', 'teal', f.typen, 'typ'),
    group('tag', tx('side2.05'), 'tag', 'orange', f.tags, 'tag'),
    ordnerGruppe(f));
}

/* ── Eigene Felder (Betrag, Fälligkeit …): Anzeige ─────────────────────── */
const FELD_UI = { betrag: ['euro', 'green'], zahl: ['type', 'teal'], datum: ['calendar', 'gold'], ja_nein: ['check', 'green'], text: ['info', 'slate'] };
const FELD_ARTEN_TXT = { get betrag() { return tx('feldart.betrag', { w: waehrSym() }); }, get zahl() { return tx('feldart.zahl'); }, get datum() { return tx('feldart.datum'); }, get ja_nein() { return tx('feldart.ja_nein'); }, get text() { return tx('feldart.text'); } };
const fmtBetrag = x => {
  const n = Number(x), z = { minimumFractionDigits: 2, maximumFractionDigits: 2 }, sym = waehrSym(), neg = n < 0 ? '-' : '';
  if (fmtCode() === 'de') return neg + Math.abs(n).toLocaleString('de-DE', z) + ' ' + sym;
  return neg + sym + (/^[€$£]$/.test(sym) ? '' : ' ') + Math.abs(n).toLocaleString('en-GB', z);
};
const bspBetrag = () => (1234.56).toLocaleString(loc(), { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const bspZahl = () => (12.5).toLocaleString(loc());
/* Format „en-GB“/„en-US“: „1,234.56“ -> „1234,56“ (ein Komma = Dezimalstelle, für das Programm eindeutig; „1.234“ hieße dort 1234).
   Währungszeichen und -kürzel werden entfernt. Format „de“ und alles Unlesbare gehen unverändert durch (das Programm meldet dann
   den Fehler). */
function zahlFuerServer(art, text) {
  if (fmtCode() === 'de' || (art !== 'betrag' && art !== 'zahl')) return text;
  let s = String(text).replace(/\s|['’]|[€$£]|EUR|USD|GBP|CHF|CAD|AUD|SEK|NOK|DKK|PLN|CZK|kr|zł|Kč/gi, '');
  if (/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(s)) s = s.replace(/,/g, '');
  if (!/^-?(\d+\.?\d*|\.\d+)$/.test(s)) return text;
  const r = String(Number(s));
  return r.includes('e') || r === 'NaN' ? text : r.replace('.', ',');
}
function fmtFeld(d, v) {
  if (v === null || v === undefined || v === '') return '';
  if (d.art === 'betrag') return fmtBetrag(v);
  if (d.art === 'zahl') return Number(v).toLocaleString(loc(), { maximumFractionDigits: 6 });
  if (d.art === 'datum') return fmtDate(v);
  if (d.art === 'ja_nein') return v ? tx('side2.13') : tx('side2.14');
  return String(v);
}
function feldEingabeWert(d, v) {
  if (v === null || v === undefined) return '';
  if (d.art === 'betrag') return Number(v).toLocaleString(loc(), { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false });
  if (d.art === 'zahl') return fmtCode() !== 'de' ? String(v) : String(v).replace('.', ',');
  if (d.art === 'ja_nein') return v ? 'ja' : 'nein';
  return String(v);
}
/* Datumsfeld (1.6.0): Textfeld im Format des Programms statt <input type="date"> (dessen Anzeige folgt der Sprache von Windows/
   Chromium und ist nicht steuerbar). `value` liefert ISO (JJJJ-MM-TT), solange der Text lesbar ist, sonst den Rohtext (das Programm
   meldet dann den Fehler); `value = 'JJJJ-MM-TT'` zeigt das Datum im Programmformat. Kalender: Klick auf das Symbol, Doppelklick
   oder Alt+Pfeil nach unten. */
const KALENDER_BREITE = 30;     // 1.12.0: rechter Rand des Datumsfelds mit dem Kalendersymbol (siehe app.css)
function datumFeld(attrs = {}) {
  const { value, ...rest } = attrs;
  const el = h('input', { class: 'input', type: 'text', autocomplete: 'off', inputmode: 'numeric', maxlength: 12,
    placeholder: fmtCode() === 'de' ? tx('fmt.datum_de') : fmtCode() === 'en-US' ? tx('fmt.datum_us') : tx('fmt.datum_gb'), title: tx('fmt.kalender_hinweis'), ...rest });
  const nat = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  /* iso/gezeigt: Das zuletzt verstandene Datum und der Text dazu. Solange der Text unverändert ist, zählt iso – auch wenn sich das
     Format inzwischen geändert hat (sonst würde „02/12/2026“ nach dem Wechsel von UK auf US als 12. Februar gelesen). */
  let iso = '', gezeigt = '';
  const platzhalter = () => (fmtCode() === 'de' ? tx('fmt.datum_de') : fmtCode() === 'en-US' ? tx('fmt.datum_us') : tx('fmt.datum_gb'));
  Object.defineProperty(el, 'value', {
    configurable: true,
    get() { const t = nat.get.call(el).trim(); return !t ? '' : (gezeigt !== null && nat.get.call(el) === gezeigt && iso) ? iso : (datumEingabeParse(t) || t); },
    set(v) { iso = /^\d{4}-\d{2}-\d{2}$/.test(v || '') ? v : ''; gezeigt = v ? datumEingabeAnzeige(v) : ''; nat.set.call(el, gezeigt); if (v && !iso) gezeigt = null; } });
  el.addEventListener('input', () => { const t = nat.get.call(el), q = datumEingabeParse(t); if (q) { iso = q; gezeigt = t; } else { gezeigt = null; } });
  el.dataset.datumfeld = '1';
  el._aktualisieren = () => {     // nach einem Wechsel des Formats: Text und Platzhalter neu schreiben
    el.placeholder = platzhalter();
    if (iso && gezeigt !== null && nat.get.call(el) === gezeigt) { gezeigt = datumEingabeAnzeige(iso); nat.set.call(el, gezeigt); }
  };
  el.value = value || '';
  let offen = null;              // höchstens ein Hilfsfeld; ohne Auswahl geschlossen meldet der Browser nichts, deshalb ersetzen statt sperren
  const amSymbol = e => e.offsetX >= el.clientWidth - KALENDER_BREITE;
  const kalender = () => {
    if (el.disabled) return;
    if (offen && offen.isConnected) offen.remove();
    const p = offen = h('input', { type: 'date', tabindex: '-1', 'aria-hidden': 'true', style: 'position:fixed;opacity:0;width:1px;height:1px;pointer-events:none' });
    const r = el.getBoundingClientRect();
    p.style.left = r.left + 'px'; p.style.top = r.bottom + 'px';
    document.body.append(p);
    p.value = /^\d{4}-\d{2}-\d{2}$/.test(el.value) ? el.value : '';
    p.addEventListener('change', () => { el.value = p.value; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); p.remove(); });
    p.addEventListener('blur', () => { if (p.isConnected) p.remove(); });
    try { p.showPicker(); } catch (e) { p.remove(); }
  };
  el.addEventListener('click', e => { if (amSymbol(e)) kalender(); });
  el.addEventListener('mousemove', e => { el.style.cursor = !el.disabled && amSymbol(e) ? 'pointer' : ''; });
  el.addEventListener('dblclick', e => { if (!amSymbol(e)) kalender(); });   // auf dem Symbol hat der Klick schon geöffnet
  el.addEventListener('keydown', e => { if (e.key === 'ArrowDown' && e.altKey) { e.preventDefault(); kalender(); } });
  return el;
}
function datumFelderAktualisieren() { document.querySelectorAll('input[data-datumfeld]').forEach(e => { if (e._aktualisieren) e._aktualisieren(); }); }
function feldChips(it) {
  const out = [];
  for (const d of S.felderDef) {
    const v = (it.felder || {})[d.id];
    if (v === undefined || v === null || v === '') continue;
    const fi = faellInfo();
    if (fi && d.id === fi.feld && it.faellig && it.faellig.status !== 'spaeter') {
      const f = it.faellig, [fc, fic] = FAELL_CHIP[f.status] || FAELL_CHIP.spaeter;
      out.push(h('span', { class: 'chip ' + fc, title: tx('ff2.titel_f', { n: d.name, w: fmtFeld(d, v), f: faellText(f) }) }, icon(fic), tx('ff2.chip_f', { n: d.name, w: fmtFeld(d, v), f: faellText(f) })));
      continue;
    }
    const [ic, col] = FELD_UI[d.art] || FELD_UI.text;
    out.push(h('span', { class: 'chip ' + col, title: d.name }, icon(ic), tx('ff2.name_wert', { n: d.name, w: fmtFeld(d, v) })));
  }
  return out;
}
function summenChips() {
  const out = [];
  for (const d of S.felderDef) {
    const x = S.summen[d.id];
    if (!x || !(d.art === 'betrag' || d.art === 'zahl')) continue;
    out.push(h('span', { class: 'chip green sum', title: tx('ff2.summe_titel', { n: d.name, a: nfmt(x.anzahl) }) },
      icon(FELD_UI[d.art][0]), tx('ff2.summe_chip', { n: d.name, s: fmtFeld(d, x.summe), a: nfmt(x.anzahl) })));
  }
  return out;
}
async function refreshSummen() {
  if (!S.info || !S.info.konfiguriert) return;
  try {
    const p = new URLSearchParams(docQuery(0));
    p.set('limit', '1');
    const r = await api('/api/docs?' + p.toString());
    S.summen = r.summen || {};
    renderList();
  } catch (e) { /* Summen sind nur Beiwerk */ }
}

/* ── Feldfilter ────────────────────────────────────────────────────────── */
const DATUM_PRESETS = [
  ['ueberfaellig', 'side2.21', '', 'heute-1'],                 // Beschriftung = Textschlüssel (tx erst bei der Anzeige)
  ['heute', 'dp.heute', 'heute', 'heute'],
  ['7', 'dp.7', 'heute', 'heute+7'],
  ['14', 'dp.14', 'heute', 'heute+14'],
  ['30', 'dp.30', 'heute', 'heute+30'],
  ['monat', 'dp.monat', 'monatsanfang', 'monatsende'],
];
/* 1.7.0: Das Dokumentdatum steht als erste Zeile unter „Eigene Felder“ im Filter-Fenster; technisch eine Bedingung mit der Kennung „_datum“
   (Server: Archive._datum_bedingung). Zeiträume schauen hier eher zurück (Dokumente liegen meist in der Vergangenheit). */
const DOKDATUM = '_datum';
const dokDatumDef = () => ({ id: DOKDATUM, name: tx('ff2.dokdatum'), art: 'datum' });
const DATUM_PRESETS_DOK = [
  ['heute', 'dp.heute', 'heute', 'heute'],
  ['gestern', 'dp.gestern', 'heute-1', 'heute-1'],
  ['l7', 'dp.l7', 'heute-6', 'heute'],
  ['l30', 'dp.l30', 'heute-29', 'heute'],
  ['monat', 'dp.monat', 'monatsanfang', 'monatsende'],
];
const presetsFuer = d => (d && d.id === DOKDATUM ? DATUM_PRESETS_DOK : DATUM_PRESETS);
const relTxt = v => {
  if (v === 'heute') return 'heute';
  if (v === 'monatsanfang') return tx('bo.13');
  if (v === 'monatsende') return tx('bo.14');
  const m = /^heute([+-])(\d+)$/.exec(v || '');
  if (m) return m[1] === '-' && m[2] === '1' ? tx('ff2.gestern') : tx('ff2.rel', { v: m[1] === '-' ? '−' : '+', n: m[2] });
  return /^\d{4}-\d{2}-\d{2}$/.test(v || '') ? fmtDate(v) : (fmtCode() !== 'de' && /^-?\d+,\d+$/.test(v || '') ? v.replace(',', '.') : v);
};
function ffText(c) {
  const d = c.feld === DOKDATUM ? dokDatumDef() : S.felderDef.find(x => x.id === c.feld);
  const n = d ? d.name : c.feld;
  if (c.modus === 'gesetzt') return tx('ff2.gesetzt', { n });
  if (c.modus === 'leer') return tx('ff2.leer', { n });
  if (c.modus === 'ja') return tx('ff2.ja', { n });
  if (c.modus === 'nein') return tx('ff2.nein', { n });
  if (c.modus === 'enthaelt') return tx('ff2.enthaelt', { n, v: c.von || '' });
  const pre = d && d.art === 'datum' ? presetsFuer(d).find(p => p[2] === (c.von || '') && p[3] === (c.bis || '')) : null;
  if (pre) return `${n}: ${tx(pre[1])}`;
  const f = x => (d && d.art === 'datum' ? relTxt(x) : x);
  if (c.von && c.bis) return tx('ff2.von_bis', { n, a: f(c.von), b: f(c.bis) });
  if (c.von) return tx('ff2.ab', { n, a: f(c.von) });
  return tx('ff2.bis', { n, b: f(c.bis) });
}
/* 0.13.2: Jahr, Korrespondent, Dokumenttyp und Tag auch im Filter-Dialog (Wunsch des Nutzers). Es sind dieselben Filter wie in
   der Seitenleiste (S.f, je Gruppe ein Wert, untereinander mit UND verknüpft) – nur ohne Suchen in langen, zugeklappten Listen. */
function stammFilterZeilen() {
  const f = S.facets || {};
  const jahre = (f.jahre || []).slice();
  if (f.ohne_datum) jahre.push({ name: 'ohne', n: f.ohne_datum });
  const def = [['jahr', tx('bo.25'), 'calendar', 'gold', jahre, n => (n === 'ohne' ? tx('bo.26') : n)],
    ['korr', tx('bo.27'), 'person', 'violet', alphaSortiert(f.korrespondenten || []), null],
    ['typ', tx('bo.28'), 'type', 'teal', alphaSortiert(f.typen || []), null],
    ['tag', tx('bo.29'), 'tag', 'orange', alphaSortiert(f.tags || []), null]];
  if ((f.ordner || []).length || S.f.ordner) def.push(['ordner', tx('liste.fl_ordner'), 'folder', 'gold', f.ordner || [], ordnerName]);      // 1.13.0
  return def.map(([k, name, ic, col, items, fmt]) => {
    const cur = S.f[k] || '';
    const liste = items.slice();
    if (cur && !liste.some(x => x.name === cur)) liste.unshift({ name: cur, n: 0 });      // gewählt, aber gerade ohne Treffer
    const sel = h('select', { class: 'input', 'aria-label': name },
      h('option', { value: '' }, tx('bo.30')),
      liste.map(x => h('option', { value: x.name, selected: x.name === cur }, `${fmt ? fmt(x.name) : x.name} (${nfmt(x.n)})`)));
    return { key: k, get: () => sel.value, el: h('div', { class: 'ffrow' }, h('label', {}, icon(ic, 'sm c-' + col), name), sel, h('div', { class: 'ffinputs' })) };
  });
}
function openFeldFilter() {
  const stamm = stammFilterZeilen();
  const zeile = d => {
    const cur = S.ff.find(c => c.feld === d.id);
    const num = d.art === 'betrag' || d.art === 'zahl';
    const modi = [['', tx('bo.32')], ['gesetzt', tx('bo.33')], ['leer', tx('bo.34')]];
    const presets = presetsFuer(d);
    if (d.art === 'datum') modi.push(...presets.map(p => ['p:' + p[0], tx(p[1])]), ['bereich', tx('bo.35')]);
    else if (num) modi.push(['bereich', tx('bo.36')]);
    else if (d.art === 'ja_nein') modi.push(['ja', tx('bo.37')], ['nein', tx('bo.38')]);
    else modi.push(['enthaelt', tx('bo.39')]);
    let start = '';
    if (cur) {
      if (cur.modus === 'bereich' && d.art === 'datum') {
        const pre = presets.find(p => p[2] === (cur.von || '') && p[3] === (cur.bis || ''));
        start = pre ? 'p:' + pre[0] : 'bereich';
      } else start = cur.modus;
    }
    const sel = h('select', { class: 'input' }, modi.map(([v, l]) => h('option', { value: v, selected: v === start }, l)));
    const istDatum = d.art === 'datum';
    const vonWert = cur && cur.modus !== 'enthaelt' ? (cur.von || '') : (cur && cur.von) || '';
    /* 1.7.0: Datumsgrenzen als Textfeld im Programmformat mit Kalender (Doppelklick), nicht das Datumsfeld des Browsers (folgt Windows) */
    const von = istDatum ? datumFeld({ value: vonWert, 'aria-label': d.name + tx('bo.42') })
      : h('input', { class: 'input', type: 'text', value: vonWert, placeholder: num ? tx('bo.40') : tx('bo.41'), 'aria-label': d.name + tx('bo.42') });
    const bis = istDatum ? datumFeld({ value: (cur && cur.bis) || '', 'aria-label': d.name + tx('bo.44') })
      : h('input', { class: 'input', type: 'text', value: (cur && cur.bis) || '', placeholder: tx('bo.43'), 'aria-label': d.name + tx('bo.44') });
    const mitBeschriftung = (el, txt) => (istDatum ? h('label', { class: 'ffvb' }, h('span', {}, txt.trim()), el) : el);
    const vonBox = mitBeschriftung(von, tx('bo.42')), bisBox = mitBeschriftung(bis, tx('bo.44'));
    const sync = () => {
      vonBox.hidden = !(sel.value === 'bereich' || sel.value === 'enthaelt');
      bisBox.hidden = sel.value !== 'bereich';
    };
    sel.addEventListener('change', sync);
    sync();
    const [ic, col] = FELD_UI[d.art] || FELD_UI.text;
    const get = () => {
      const v = sel.value;
      if (!v) return null;
      if (v.startsWith('p:')) { const p = presets.find(x => x[0] === v.slice(2)); const c = { feld: d.id, modus: 'bereich' }; if (p[2]) c.von = p[2]; if (p[3]) c.bis = p[3]; return c; }
      if (v === 'bereich') { if (!von.value && !bis.value) return null; const c = { feld: d.id, modus: 'bereich' }; if (von.value) c.von = zahlFuerServer(d.art, von.value); if (bis.value) c.bis = zahlFuerServer(d.art, bis.value); return c; }
      if (v === 'enthaelt') return von.value.trim() ? { feld: d.id, modus: 'enthaelt', von: von.value.trim() } : null;
      return { feld: d.id, modus: v };
    };
    return { get, el: h('div', { class: 'ffrow' }, h('label', {}, icon(ic, 'sm c-' + col), d.name), sel, h('div', { class: 'ffinputs' }, vonBox, bisBox)) };
  };
  const datumZeile = zeile(dokDatumDef());
  const zeilen = S.felderDef.map(zeile);
  const anwenden = (werte, conds) => {
    // wie ein Klick in der Seitenleiste: Sonderansichten (Posteingang, Fällig, Neu, Papierkorb, Ohne Text) verlassen
    if (Object.values(werte).some(Boolean) && (S.f.papierkorb || S.f.ocr || S.f.pruefen || S.f.faellig || S.f.neu)) clearFilters();
    Object.assign(S.f, werte);
    S.ff = conds; S.active = null; S.meta = null; renderDetail(); d.close(); loadDocs(true);
  };
  const werteAus = leer => Object.fromEntries(stamm.map(z => [z.key, leer ? '' : z.get()]));
  const d = openDialog({ title: tx('bo.45'), icon: 'funnel', color: 'violet', cls: 'wide', focus: false,
    body: h('div', {}, h('div', { class: 'hint', style: 'margin-bottom:8px' }, tx('bo.46')),
      stamm.map(z => z.el),
      datumZeile.el,
      zeilen.length ? h('div', { class: 'hint', style: 'margin:12px 0 4px' }, tx('bo.47')) : null,
      zeilen.length ? zeilen.map(z => z.el)
        : h('div', { class: 'hint', style: 'margin-top:12px' }, tx('bo.48'))),
    footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('bo.49')),
      h('button', { class: 'btn', onclick: () => anwenden(werteAus(true), []) }, tx('bo.50')),
      h('button', { class: 'btn primary', onclick: () => anwenden(werteAus(false), [datumZeile, ...zeilen].map(z => z.get()).filter(Boolean)) }, tx('bo.51'))] });
}
function feldSetzenDialog() {
  return new Promise(res => {
    let done = false;
    const fin = v => { if (!done) { done = true; res(v); } };
    const sel = h('select', { class: 'input' }, S.felderDef.map(x => h('option', { value: x.id }, tx('ff2.art', { n: x.name, a: FELD_ARTEN_TXT[x.art] }))));
    const wertBox = h('div');
    const zeichne = () => {
      const x = S.felderDef.find(y => y.id === sel.value);
      let el;
      if (x.art === 'datum') el = datumFeld();
      else if (x.art === 'ja_nein') el = h('select', { class: 'input' }, [['', tx('bo.53')], ['ja', tx('bo.54')], ['nein', tx('bo.55')]].map(([v, l]) => h('option', { value: v }, l)));
      else el = h('input', { class: 'input', autocomplete: 'off', placeholder: x.art === 'betrag' ? tx('fmt.bsp_betrag', { b: bspBetrag() }) : '' });
      el.id = 'fs-wert';
      wertBox.replaceChildren(h('div', { class: 'field' }, h('label', { for: 'fs-wert' }, tx('bo.56')), el));
    };
    sel.addEventListener('change', zeichne);
    zeichne();
    const go = () => { const fd = S.felderDef.find(y => y.id === sel.value); fin({ feld: sel.value, wert: zahlFuerServer(fd && fd.art, $('#fs-wert').value) }); dlg.close(); };
    const dlg = openDialog({ title: tx('bo.57'), icon: 'euro', color: 'green', cls: 'narrow', onclose: () => fin(null),
      body: h('div', {}, h('div', { class: 'field' }, h('label', {}, tx('bo.58')), sel), wertBox),
      footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('bo.59')), h('button', { class: 'btn primary', onclick: go }, tx('bo.60'))] });
  });
}

/* ── Eigene Felder verwalten ───────────────────────────────────────────── */
async function openFelder() {
  if (!S.info || !S.info.konfiguriert) return;
  const list = h('div', { class: 'vlist' });
  let felder = [];
  const nachAenderung = async () => {
    await refreshFacets();
    S.ff = S.ff.filter(c => c.feld === DOKDATUM || S.felderDef.some(x => x.id === c.feld));
    if (/^feld:/.test(S.sort) && !S.felderDef.some(x => S.sort === 'feld:' + x.id)) { S.sort = 'datum'; S.desc = true; }
    if (S.active && !S.dirty) { try { S.meta = await api('/api/doc/' + S.active); } catch (e) { S.meta = null; S.active = null; } }
    renderDetail();
    await loadDocs(true);
  };
  const senden = async (body, text) => {
    try {
      const r = await post('/api/felder', body);
      felder = r.felder;
      toast(text(r), 'ok', undoAction, 8000);
      await nachAenderung();
      draw();
    } catch (e) { fail(e); }
  };
  const neu = async () => {
    const name = h('input', { class: 'input', maxlength: 30, placeholder: tx('fd.00'), autocomplete: 'off' });
    const art = h('select', { class: 'input' }, Object.entries(FELD_ARTEN_TXT).map(([k, v]) => h('option', { value: k }, v)));
    const beschr = { betrag: tx('fd.01', { w: waehrCode() }), zahl: tx('fd.02'), datum: tx('fd.03'), ja_nein: tx('fd.04'), text: tx('fd.05') };
    const hint = h('div', { class: 'hint' }, beschr.betrag);
    art.addEventListener('change', () => { hint.textContent = beschr[art.value]; });
    const go = async () => { const v = name.value.trim(); if (!v) return; dlg.close(); await senden({ aktion: 'neu', name: v, art: art.value }, () => tx('fd2.angelegt', { v })); };
    name.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
    const dlg = openDialog({ title: tx('fd.07'), icon: 'plus', color: 'green', cls: 'narrow',
      body: h('div', {}, h('div', { class: 'field' }, h('label', {}, tx('fd.08')), name), h('div', { class: 'field' }, h('label', {}, tx('fd.09')), art, hint)),
      footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('fd.10')), h('button', { class: 'btn primary', onclick: go }, tx('fd.11'))] });
  };
  const umbenennen = async f => {
    const v = await promptBox({ title: tx('fd.12'), label: tx('fd2.neuer_name', { name: f.name }), value: f.name, ok: tx('fd.14'), icon: 'euro', color: 'green' });
    if (!v || v === f.name) return;
    await senden({ aktion: 'umbenennen', feld: f.id, name: v }, () => tx('fd2.umbenannt', { alt: f.name, neu: v }));
  };
  const loeschen = async f => {
    const n = f.n + f.papierkorb;
    const ok = await confirmBox({ title: tx('fd2.loeschen_titel', { name: f.name }), text: n ? tx('fd2.loeschen_text', { n }) : tx('fd.18'), ok: tx('fd.19'), danger: true, icon: 'trash', color: 'bordeaux' });
    if (ok) await senden({ aktion: 'loeschen', feld: f.id }, r => tx('fd2.geloescht', { name: f.name, n: r.dokumente }));
  };
  const schieben = async (i, dir) => {
    const ids = felder.map(x => x.id);
    [ids[i], ids[i + dir]] = [ids[i + dir], ids[i]];
    await senden({ aktion: 'reihenfolge', ids }, () => tx('fd.21'));
  };
  const draw = () => {
    list.replaceChildren(...(felder.length ? felder.map((f, i) => {
      const [ic, col] = FELD_UI[f.art] || FELD_UI.text;
      return h('div', { class: 'vrow' }, icon(ic, 'sm c-' + col), h('span', { class: 'vname', title: f.name }, f.name),
        h('span', { class: 'chip ' + col }, FELD_ARTEN_TXT[f.art]),
        h('span', { class: 'chip', title: tx('fd.22') }, String(f.n) + (f.papierkorb ? tx('vw.im_papierkorb', { n: f.papierkorb }) : '')),
        h('button', { class: 'btn small', disabled: i === 0, title: tx('fd.24'), 'aria-label': tx('fd.25'), onclick: () => schieben(i, -1) }, '▲'),
        h('button', { class: 'btn small', disabled: i === felder.length - 1, title: tx('fd.26'), 'aria-label': tx('fd.27'), onclick: () => schieben(i, 1) }, '▼'),
        h('button', { class: 'btn small', onclick: () => umbenennen(f) }, tx('fd.28')),
        h('button', { class: 'btn small danger', onclick: () => loeschen(f) }, icon('trash', 'sm'), tx('fd.29')));
    }) : [h('div', { class: 'hint', style: 'padding:10px' }, tx('fd.30'))]));
  };
  let dlg = null;
  dlg = openDialog({ title: tx('fd.31'), icon: 'euro', color: 'green', cls: 'wide', focus: false,
    body: h('div', {}, h('div', { class: 'hint', style: 'margin:0 0 8px' }, tx('fd.32')), list),
    footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('fd.33')), h('button', { class: 'btn primary', onclick: neu }, icon('plus', 'sm'), tx('fd.34'))] });
  try { felder = (await api('/api/felder')).felder; } catch (e) { fail(e); }
  draw();
}

/* ── Gespeicherte Ansichten ────────────────────────────────────────────── */
const normCond = c => { const o = { feld: c.feld, modus: c.modus }; if (c.von) o.von = c.von; if (c.bis) o.bis = c.bis; return o; };
function aktuelleAnsicht() {
  const f = {};
  for (const k of ['korr', 'typ', 'tag', 'jahr', 'ordner', 'ocr']) if (S.f[k]) f[k] = S.f[k];
  if (S.f.pruefen) f.pruefen = '1';
  if (S.f.faellig) f.faellig = '1';
  if (S.f.neu) f.neu = '1';
  const a = { q: S.q.trim(), f, felder: S.ff.map(normCond), sort: S.sort, desc: S.desc };
  if (S.q.trim() && S.bereich !== 'alles') a.b = S.bereich;                // 1.3.0: Suchbereich merken (Standard „alles“ nicht)
  return a;
}
/* 1.3.0: Suchbereich (Auswahl links im Suchfeld) – Namen für Chip und gespeicherte Ansichten */
const BEREICH_TXT = { get titel() { return tx('bereich.titel'); }, get korrespondent() { return tx('bereich.korrespondent'); }, get tags() { return tx('bereich.tags'); }, get notiz() { return tx('bereich.notiz'); } };
const ansichtSig = a => JSON.stringify([a.q || '', a.b || 'alles', Object.keys(a.f || {}).sort().map(k => [k, a.f[k]]), (a.felder || []).map(normCond), a.sort || 'datum', a.desc !== false]);
function ansichtText(a) {
  const t = [];
  if (a.q) t.push(a.b && BEREICH_TXT[a.b] ? tx('suche.in', { bereich: BEREICH_TXT[a.b], q: a.q }) : tx('suche.ohne', { q: a.q }));
  const fl = { korr: tx('liste.fl_korr'), typ: tx('liste.fl_typ'), tag: tx('liste.fl_tag'), jahr: tx('liste.fl_jahr'), ordner: tx('liste.fl_ordner') };
  for (const [k, v] of Object.entries(a.f || {})) t.push(k === 'ocr' ? tx('bo.61') : k === 'pruefen' ? tx('bo.62') : k === 'faellig' ? tx('bo.63') : k === 'neu' ? tx('stat.53') : `${fl[k]}: ${v === 'ohne' ? tx('liste.ohne_datum') : k === 'ordner' ? ordnerName(v) : v}`);
  for (const c of a.felder || []) t.push(ffText(c));
  const so = sortenListe().find(([v]) => v === `${a.sort}|${a.desc === false ? 'auf' : 'ab'}`);
  if (so) t.push(tx('bo.66') + so[1]);
  return t.join(' · ') || tx('bo.67');
}
function ansichtAnwenden(a) {
  S.q = a.q || '';
  S.bereich = BEREICH_TXT[a.b] ? a.b : 'alles';
  $('#q').value = S.q;
  sucheMarkieren();
  S.sortAlt = null;
  S.f = { korr: '', typ: '', tag: '', jahr: '', ordner: '', ocr: '', papierkorb: false, ...(a.f || {}), pruefen: !!(a.f && a.f.pruefen), faellig: !!(a.f && a.f.faellig), neu: !!(a.f && a.f.neu) };
  S.ff = (a.felder || []).map(c => ({ ...c }));
  S.sort = a.sort || 'datum'; S.desc = a.desc !== false; S.sortUser = true;
  S.active = null; S.meta = null; renderDetail();
  loadDocs(true);
}
function ansichtZuruecksetzen() {
  clearFilters(); S.q = ''; S.bereich = 'alles'; $('#q').value = ''; sucheMarkieren(); S.sort = 'datum'; S.desc = true; S.sortUser = false;
  S.active = null; S.meta = null; renderDetail();
  loadDocs(true);
}
async function ansichtenSenden(liste, text) {
  try {
    const r = await post('/api/ansichten', { ansichten: liste, text });
    S.ansichten = r.ansichten;
    toast(text, 'ok', undoAction, 6000);
    renderSide();
    return true;
  } catch (e) { fail(e); return false; }
}
async function ansichtSpeichern() {
  if (S.f.papierkorb) { toast(tx('bo.68'), 'err'); return; }
  const name = await promptBox({ title: tx('bo.69'), label: tx('bo.70'), ok: tx('bo.71'), icon: 'funnel', color: 'violet', placeholder: tx('bo.72') });
  if (!name) return;
  const neu = aktuelleAnsicht();
  const liste = S.ansichten.map(a => ({ ...a }));
  const i = liste.findIndex(a => a.name.toLowerCase() === name.toLowerCase());
  if (i >= 0) {
    if (!(await confirmBox({ title: tx('ansicht.00'), text: tx('ansicht.ersetzen_text', { name: liste[i].name }), ok: tx('ansicht.02'), icon: 'funnel', color: 'violet' }))) return;
    liste[i] = { ...liste[i], ...neu };
  } else liste.push({ name, ...neu });
  await ansichtenSenden(liste, tx('ansicht.gespeichert', { name }));
}
function ansichtenGruppe() {
  const closed = gruppeZu('ansichten');
  const sig = ansichtSig(aktuelleAnsicht());
  return h('div', { class: 'grp' + (closed ? ' closed' : '') },
    h('div', { class: 'ghrow' },
      h('button', { class: 'gh', onclick: () => gruppeUmschalten('ansichten') }, icon('funnel', 'c-violet'), h('span', {}, tx('ansicht.05')), icon('chev', 'sm chev')),
      h('button', { class: 'gedit', title: tx('ansicht.06'), 'aria-label': tx('ansicht.07'), onclick: ansichtSpeichern }, '＋'),
      h('button', { class: 'gedit', title: tx('ansicht.08'), 'aria-label': tx('ansicht.09'), onclick: openAnsichten }, '✎')),
    h('div', { class: 'items' },
      S.ansichten.map(a => {
        const aktiv = !S.f.papierkorb && ansichtSig(a) === sig;
        const b = nav('funnel', 'violet', a.name, null, aktiv, () => (aktiv ? ansichtZuruecksetzen() : ansichtAnwenden(a)));
        b.title = ansichtText(a);
        return b;
      }),
      S.ansichten.length === 0 ? h('div', { class: 'hint', style: 'padding:2px 12px' }, tx('ansicht.10')) : null));
}
function openAnsichten() {
  if (!S.info || !S.info.konfiguriert) return;
  const list = h('div', { class: 'vlist' });
  const send = async (liste, text) => { if (await ansichtenSenden(liste, text)) draw(); };
  const copy = () => S.ansichten.map(a => ({ ...a }));
  const draw = () => {
    list.replaceChildren(...(S.ansichten.length ? S.ansichten.map((a, i) => h('div', { class: 'vrow vrow2' },
      icon('funnel', 'sm c-violet'),
      h('div', { style: 'flex:1;min-width:0' }, h('b', {}, a.name), h('div', { class: 'hint' }, ansichtText(a))),
      h('button', { class: 'btn small primary', onclick: () => { dlg.close(); ansichtAnwenden(a); } }, tx('ansicht.11')),
      h('button', { class: 'btn small', disabled: i === 0, title: tx('ansicht.12'), 'aria-label': tx('ansicht.13'), onclick: () => { const l = copy(); [l[i - 1], l[i]] = [l[i], l[i - 1]]; send(l, tx('ansicht.14')); } }, '▲'),
      h('button', { class: 'btn small', disabled: i === S.ansichten.length - 1, title: tx('ansicht.15'), 'aria-label': tx('ansicht.16'), onclick: () => { const l = copy(); [l[i + 1], l[i]] = [l[i], l[i + 1]]; send(l, tx('ansicht.17')); } }, '▼'),
      h('button', { class: 'btn small', onclick: async () => {
        const v = await promptBox({ title: tx('ansicht.18'), label: tx('ansicht.neuer_name', { name: a.name }), value: a.name, ok: tx('ansicht.20'), icon: 'funnel', color: 'violet' });
        if (!v || v === a.name) return;
        const l = copy(); l[i].name = v; send(l, tx('ansicht.umbenannt', { alt: a.name, neu: v }));
      } }, tx('ansicht.22')),
      h('button', { class: 'btn small', title: tx('ansicht.23'), disabled: S.f.papierkorb, onclick: async () => {
        if (!(await confirmBox({ title: tx('ansicht.24'), text: tx('ansicht.ersetzt_text', { name: a.name, stand: ansichtText(aktuelleAnsicht()) }), ok: tx('ansicht.26'), icon: 'funnel', color: 'violet' }))) return;
        const l = copy(); l[i] = { ...l[i], ...aktuelleAnsicht() }; send(l, tx('ansicht.aktualisiert', { name: a.name }));
      } }, tx('ansicht.28')),
      h('button', { class: 'btn small danger', onclick: async () => {
        if (!(await confirmBox({ title: tx('ansicht.29'), text: tx('ansicht.loeschen_text', { name: a.name }), ok: tx('ansicht.31'), danger: true, icon: 'trash', color: 'bordeaux' }))) return;
        send(copy().filter((_, k) => k !== i), tx('ansicht.geloescht', { name: a.name }));
      } }, icon('trash', 'sm'), tx('ansicht.33')))) : [h('div', { class: 'hint', style: 'padding:10px' }, tx('ansicht.34'))]));
  };
  const dlg = openDialog({ title: tx('ansicht.35'), icon: 'funnel', color: 'violet', cls: 'wide', focus: false,
    body: h('div', {}, h('div', { class: 'hint', style: 'margin:0 0 8px' }, tx('ansicht.36')), list),
    footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('ansicht.37')),
      h('button', { class: 'btn primary', disabled: !!S.f.papierkorb, onclick: async () => { await ansichtSpeichern(); draw(); } }, icon('plus', 'sm'), tx('ansicht.38'))] });
  draw();
}

/* ── Liste ─────────────────────────────────────────────────────────────── */
function snipNodes(s) {
  s = (s || '').replace(/\s+/g, ' ');
  const parts = s.split('\x01');
  const out = [parts[0]];
  for (let k = 1; k < parts.length; k++) {
    const [m, ...rest] = parts[k].split('\x02');
    out.push(h('mark', {}, m), rest.join(''));
  }
  return out;
}
function chip(cls, ic, txt) { return h('span', { class: 'chip ' + cls }, icon(ic), txt); }
/* 1.2.0: Die Anhänge einer E-Mail stehen eingerückt direkt unter ihrer Mail – soweit beide in der geladenen Liste sind. */
function mailGruppiert(items) {
  const mails = new Set(items.filter(i => i.mail_rolle === 'mail' && i.mail_gruppe).map(i => i.mail_gruppe));
  const anh = {};
  for (const i of items) if (i.mail_rolle === 'anhang' && mails.has(i.mail_gruppe) && !!i.geloescht === !!(items.find(m => m.mail_rolle === 'mail' && m.mail_gruppe === i.mail_gruppe) || {}).geloescht) (anh[i.mail_gruppe] = anh[i.mail_gruppe] || []).push(i);
  const unterMail = new Set(Object.values(anh).flat());
  const out = [];
  for (const i of items) {
    if (unterMail.has(i)) continue;
    const kinder = i.mail_rolle === 'mail' ? (anh[i.mail_gruppe] || []).splice(0) : [];      // 1.13.1: nur unter einer Mail (vor 1.13.1 geteilte E-Mails)
    out.push([i, false, kinder.length > 0, false]);
    kinder.forEach((a, n) => out.push([a, true, false, n === kinder.length - 1]));
  }
  return out;
}
function rowFor(it, unter = false, kopf = false, letzt = false) {
  const cb = h('input', { type: 'checkbox', 'aria-label': tx('bo.74'), title: tx('bo.75'), checked: S.sel.has(it.id),
    onclick: e => { e.stopPropagation(); if (e.target.checked) S.sel.add(it.id); else S.sel.delete(it.id); renderBulk(); } });
  const meta = [];
  const imKorb = !!it.geloescht && !S.f.papierkorb;               // 0.2.39: Treffer aus dem Papierkorb in der gemischten Suchliste kennzeichnen
  if (it.pruefen && !S.f.pruefen && !imKorb) meta.push(h('span', { class: 'chip green', title: tx('bo.89') }, icon('inbox'), tx('stat.68')));      // 1.13.1
  if (imKorb) meta.push(h('span', { class: 'chip red', title: tx('bo.76') }, icon('trash'), tx('bo.77')));
  if (it.mail_rolle === 'mail' && it.mail_anhaenge > 0) meta.push(h('span', { class: 'chip blue', title: tx('bo.78') }, icon('doc'), it.mail_anhaenge === 1 ? tx('bo.79') : tx('ff2.mail_n', { n: it.mail_anhaenge })));
  if (it.mail_rolle === 'anhang') meta.push(h('span', { class: 'chip blue', title: tx('bo.81') }, icon('pages'), tx('bo.82')));
  if (it.ordner) meta.push(h('span', { class: 'chip gold aus-ordner', title: tx('liste.aus_ordner', { pfad: it.ordner }) }, icon('folder'), h('span', {}, ordnerName(it.ordner))));   // 1.13.0
  if (it.korrespondent) meta.push(chip('violet', 'person', it.korrespondent));
  if (it.typ) meta.push(chip('teal', 'type', it.typ));
  meta.push(...feldChips(it));
  const einst = (S.info && S.info.einstellungen) || {};
  if (einst.liste_tags !== false) {                                  // 0.2.32: Tags in der Liste abschaltbar (Ansicht)
    const nTags = einst.dichte === 'kompakt' ? 2 : 4;
    for (const t of it.tags.slice(0, nTags)) meta.push(chip('orange', 'tag', t));
    if (it.tags.length > nTags) meta.push(h('span', { class: 'hint' }, '+' + (it.tags.length - nTags)));
  }
  const row = h('div', { class: 'row' + (S.active === it.id ? ' active' : '') + (imKorb ? ' pk' : '') + (unter ? ' anh' : '') + (kopf ? ' gk' : '') + (unter && letzt ? ' letzt' : '') + (it.ordner ? ' ord' : ''), tabindex: 0, role: 'button', dataset: { id: it.id },
    onclick: () => selectDoc(it.id), onkeydown: e => { if (e.key === 'Enter') selectDoc(it.id); } },
    cb, h('div', { class: 'd' }, fmtDate(it.datum)),
    h('div', { class: 'rb', style: 'min-width:0' }, h('div', { class: 't', title: it.titel || '' }, it.titel || tx('bo.88')),
      it.snippet ? h('div', { class: 'snip' }, snipNodes(it.snippet)) : null,
      meta.length ? h('div', { class: 'meta' }, meta) : null),
    h('div', { class: 'r' }, it.pruefen && S.f.pruefen ? h('span', { title: tx('bo.89') }, icon('inbox', 'c-green')) : null,
      (it.ocr === 'fehlt' || it.ocr === 'fehler') ? h('span', { title: tx('bo.90') }, icon('warn', 'c-gold')) : null,
      h('span', {}, tx('imp.seiten', { n: it.seiten }))));
  return row;
}
const SORTS = () => [['datum|ab', tx('sort.datum_ab')], ['datum|auf', tx('sort.datum_auf')], ['titel|auf', tx('sort.titel')],
  ['korrespondent|auf', tx('sort.korr')], ['importiert|ab', tx('sort.import')], ['relevanz|ab', tx('sort.relevanz')]];
function sortenListe() {
  const extra = [];
  for (const d of S.felderDef) {
    if (d.art === 'datum') extra.push([`feld:${d.id}|auf`, tx('sort.fr', { name: d.name })], [`feld:${d.id}|ab`, tx('sort.sp', { name: d.name })]);
    else if (d.art === 'betrag' || d.art === 'zahl') extra.push([`feld:${d.id}|auf`, tx('sort.kl', { name: d.name })], [`feld:${d.id}|ab`, tx('sort.gr', { name: d.name })]);
    else if (d.art === 'text') extra.push([`feld:${d.id}|auf`, tx('sort.az', { name: d.name })], [`feld:${d.id}|ab`, tx('sort.za', { name: d.name })]);
  }
  const so = SORTS();
  return so.slice(0, 5).concat(extra, [so[5]]);
}
/* 1.3.0: Zähler der Liste – „12 von 357 Dokumenten“, wenn Suche oder Filter die Liste einschränken (gesamt = Archiv ohne Papierkorb) */
function zaehlerText(total, gesamt, eingeschraenkt) {
  if (eingeschraenkt && gesamt > 0 && total <= gesamt) return tx('liste.anz_von', { total: nfmt(total), gesamt: nfmt(gesamt) });
  return txn('liste.anz', total, { zahl: nfmt(total) });
}
function renderList() {
  const el = $('#list'), keep = el.scrollTop;
  const sortSel = h('select', { title: tx('bo.97'), 'aria-label': tx('bo.98'), onchange: e => {
    const [s, d] = e.target.value.split('|'); S.sort = s; S.desc = d === 'ab'; S.sortUser = true; loadDocs(true); } },
    sortenListe().map(([v, l]) => h('option', { value: v, selected: v === `${S.sort}|${S.desc ? 'ab' : 'auf'}` }, l)));
  const chips = [];
  const fl = { korr: tx('liste.fl_korr'), typ: tx('liste.fl_typ'), tag: tx('liste.fl_tag'), jahr: tx('liste.fl_jahr'), ordner: tx('liste.fl_ordner') };
  for (const k of Object.keys(fl)) if (S.f[k]) chips.push(h('span', { class: 'fchip', title: k === 'ordner' ? S.f[k] : null }, `${fl[k]}: ${S.f[k] === 'ohne' ? tx('liste.ohne_datum') : k === 'ordner' ? ordnerName(S.f[k]) : S.f[k]}`,
    h('button', { title: tx('liste.05'), 'aria-label': tx('liste.06'), onclick: () => { S.f[k] = ''; loadDocs(true); } }, icon('x', 'sm'))));
  S.ff.forEach((c, i) => chips.push(h('span', { class: 'fchip' }, ffText(c),
    h('button', { title: tx('liste.07'), 'aria-label': tx('liste.08'), onclick: () => { S.ff.splice(i, 1); loadDocs(true); } }, icon('x', 'sm')))));
  if (S.q.trim()) chips.unshift(h('span', { class: 'fchip', id: 'suchchip', title: tx('liste.09') },   // 0.2.42
    (S.bereich !== 'alles' && BEREICH_TXT[S.bereich] ? tx('suche.in2', { bereich: BEREICH_TXT[S.bereich], q: S.q.trim() }) : tx('suche.ohne2', { q: S.q.trim() })), h('button', { title: tx('liste.12'), 'aria-label': tx('liste.13'), onclick: sucheLeeren }, icon('x', 'sm'))));
  if (S.f.papierkorb) chips.push(h('span', { class: 'fchip' }, tx('liste.14')));
  if (S.f.ocr) chips.push(h('span', { class: 'fchip' }, tx('liste.15')));
  if (S.f.pruefen) chips.push(h('span', { class: 'fchip' }, tx('liste.16')));
  if (S.f.faellig) chips.push(h('span', { class: 'fchip' }, tx('liste.17')));
  if (S.f.neu) chips.push(h('span', { class: 'fchip' }, tx('ff2.neu_importiert', { n: (S.facets && S.facets.neu_tage) || 7 })));
  const allCb = h('input', { type: 'checkbox', title: tx('liste.19'), 'aria-label': tx('liste.20'),
    checked: S.items.length > 0 && S.items.every(i => S.sel.has(i.id)),
    onclick: e => { for (const i of S.items) { if (e.target.checked) S.sel.add(i.id); else S.sel.delete(i.id); } renderList(); } });
  const pkNote = suchePkAktiv() ? (S.totalPk ? tx('liste.pk_davon', { n: nfmt(S.totalPk) }) : tx('liste.22')) : '';
  const pkBox = (S.q.trim() && !isSpecialView()) ? h('label', { class: 'pksuche', title: tx('liste.23') },
    h('input', { type: 'checkbox', checked: suchePkAn(), onchange: e => setAnsicht({ suche_papierkorb: e.target.checked }) }), tx('liste.24')) : null;
  const kopfZaehler = h('span', { class: 'count' }, zaehlerText(S.total, S.facets ? S.facets.gesamt : 0, !isSpecialView() && !suchePkAktiv() && !!(S.q.trim() || S.f.korr || S.f.typ || S.f.tag || S.f.jahr || S.f.ordner || S.ff.length)) + pkNote);
  const head = h('div', { class: 'listhead' }, allCb,
    h('div', { class: 'chips' }, chips), pkBox, h('span', { style: 'margin-left:auto' }),
    h('button', { class: 'btn small', title: tx('liste.25'), onclick: openFeldFilter },
      icon('funnel', 'sm c-violet'), tx('liste.26')), sortSel);
  $('#kopfsumme').replaceChildren(kopfZaehler, ...summenChips());                 // 1.3.0: Zähler und Summen stehen in der Kopfleiste
  const kids = [h('div', { class: 'liststick' }, head, h('div', { id: 'bulk' }))];
  kids.push(h('div', { id: 'updbanner' }), h('div', { id: 'konfigbanner' }), h('div', { id: 'scanrestebanner' }), h('div', { id: 'zusatzbanner' }), h('div', { id: 'idxbanner' }), h('div', { id: 'faellbanner' }), h('div', { id: 'posthinweis' }));
  updateBanner();
  setTimeout(() => { konfigBanner(); scanResteBanner(); }, 0);
  if (S.f.papierkorb) kids.push(h('div', { class: 'note ok trashnote', id: 'trashnote' }, icon('info', 'sm'), tx('liste.27'),
    h('b', {}, tx('liste.28'))));
  if (!S.items.length) {
    const total = S.facets ? S.facets.gesamt : 0;
    const nKorb = (S.facets && S.facets.papierkorb) || 0;
    const korbHinweis = (S.q.trim() && !isSpecialView() && !suchePkAn() && nKorb > 0)
      ? h('p', {}, nKorb === 1 ? tx('liste.29') : tx('liste.pk_nicht', { n: nfmt(nKorb) }),
        h('button', { class: 'btn small', onclick: () => setAnsicht({ suche_papierkorb: true }) }, icon('trash', 'sm c-bordeaux'), tx('liste.31'))) : null;
    // 0.2.42: Sonderansicht mit Suchbegriff – der Zähler links zählt OHNE Suchbegriff, die Liste MIT (Rückmeldung: „Posteingang 1, Liste leer“)
    const fa = S.facets || {};
    const nAnsicht = S.f.pruefen ? fa.pruefen : S.f.neu ? fa.neu : S.f.papierkorb ? fa.papierkorb : S.f.ocr ? fa.ohne_text : S.f.faellig ? (fa.faellig ? (fa.faellig.ueberfaellig || 0) + (fa.faellig.bald || 0) : 0) : 0;
    const suchHinweis = (S.q.trim() && isSpecialView() && nAnsicht > 0)
      ? h('p', { id: 'suchhinweis' }, (nAnsicht === 1 ? tx('liste.ansicht_eins', { q: S.q.trim() }) : tx('liste.ansicht_viele', { n: nfmt(nAnsicht), q: S.q.trim() })),
        h('button', { class: 'btn small primary', onclick: sucheLeeren }, icon('x', 'sm'), tx('liste.33'))) : null;
    kids.push(S.q || S.f.korr || S.f.typ || S.f.tag || S.f.jahr || S.f.ordner || S.ff.length ? h('div', { class: 'empty' }, icon('search', 'big c-blue'), h('div', {}, tx('liste.34')), S.f.ordner ? h('p', { class: 'hint', id: 'ordnerhinweis' }, tx('liste.ordner_leer')) : null, suchHinweis, korbHinweis)
      : S.f.papierkorb ? h('div', { class: 'empty' }, icon('trash', 'big c-bordeaux'), h('div', {}, tx('liste.35')))
        : S.f.ocr ? h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', {}, tx('liste.36')))
          : S.f.pruefen ? h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', {}, tx('liste.37')),
            h('p', { class: 'hint' }, tx('liste.38')))
          : S.f.neu ? h('div', { class: 'empty' }, icon('info', 'big c-blue'), h('div', {}, tx('liste.39')))
          : S.f.faellig ? h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', {}, tx('liste.40')),
            h('p', { class: 'hint' }, tx('liste.41')))
          : (!total && S.info && S.info.indexiert_gerade) ? indexLeerHinweis()
          : h('div', { class: 'empty' }, icon('import', 'big c-green'), h('div', {}, total ? tx('liste.42') : tx('liste.43')),
            h('p', {}, tx('liste.44')),
            h('button', { class: 'btn primary', onclick: () => openImport() }, icon('import'), tx('liste.45'))));
  } else {
    kids.push(h('div', { class: 'rows' }, mailGruppiert(S.items).map(([it, unter, kopf, letzt]) => rowFor(it, unter, kopf, letzt))));
    if (S.items.length < S.total) kids.push(h('button', { class: 'btn loadmore', onclick: () => loadDocs(false) }, tx('liste.mehr', { n: nfmt(S.total - S.items.length) })));
  }
  el.replaceChildren(...kids);
  el.scrollTop = keep;
  updateIndexBanner();
  updateFaellBanner();
  renderBulk();
}
function renderBulk() {
  const el = $('#bulk');
  if (!el) return;
  el.replaceChildren();
  el.className = '';
  const n = S.sel.size;
  if (!n) return;
  el.className = 'bulkbar';
  const ids = () => [...S.sel];
  const gewaehlt = S.items.filter(i => S.sel.has(i.id));
  const idsKorb = gewaehlt.filter(i => i.geloescht).map(i => i.id), idsAktiv = gewaehlt.filter(i => !i.geloescht).map(i => i.id);
  const hatKorb = idsKorb.length > 0;                              // 0.2.39: in der gemischten Suchliste kann die Auswahl beides enthalten
  const run = async (aktion, wert, msg, idl) => {
    try {
      const r = await post('/api/bulk', { ids: idl || ids(), aktion, wert });
      if (r.fehler && r.fehler.length) toast(r.fehler[0], 'err');
      else toast(msg || tx('liste.geaendert', { n: r.geaendert }), 'ok', aktion === 'reocr' || aktion === 'pdfa' || aktion === 'purge' ? null : undoAction);
      if (r.job) openJobs();
      S.sel.clear();
      if (S.active && !S.dirty) { S.meta = null; S.active = null; renderDetail(); }
      await reloadAll();
    } catch (e) { fail(e); }
  };
  const ask = async (title, label, list, ic, color, aktion) => { const v = await promptBox({ title, label, list, icon: ic, color }); if (v !== null) run(aktion, v); };
  const b = (ic, color, txt, fn, title) => h('button', { class: 'btn small', title: title || null, onclick: fn }, icon(ic, 'sm c-' + color), txt);
  // Element.append() würde null/false als Text „null“ ausgeben – deshalb leere Einträge entfernen
  el.append(...[h('b', {}, tx('liste.ausgewaehlt', { n })),
    n >= 2 && !hatKorb ? h('button', { class: 'btn small primary', title: tx('liste.49'), onclick: mergeSelected }, icon('doc', 'sm'), tx('liste.50')) : null,
    b('tag', 'orange', tx('liste.51'), () => ask(tx('liste.52'), tx('liste.53'), 'dl-tag', 'tag', 'orange', 'tags_hinzu')),
    b('tag', 'slate', tx('liste.54'), () => ask(tx('liste.55'), tx('liste.56'), 'dl-tag', 'tag', 'orange', 'tags_entfernen')),
    b('person', 'violet', tx('liste.57'), () => ask(tx('liste.58'), tx('liste.59'), 'dl-korr', 'person', 'violet', 'korrespondent')),
    b('type', 'teal', tx('liste.60'), () => ask(tx('liste.61'), tx('liste.62'), 'dl-typ', 'type', 'teal', 'typ')),
    b('funnel', 'violet', tx('liste.63'), () => run('regeln')),
    S.felderDef.length ? b('euro', 'green', tx('liste.64'), async () => { const v = await feldSetzenDialog(); if (v) run('feld', v); }) : null,
    hatKorb ? null : b('inbox', 'green', tx('liste.65'), () => run('erledigt', null, tx('liste.66'))),
    hatKorb || !faellInfo() ? null : b('check', 'green', tx('liste.67'), () => run('faellig_erledigt', null, tx('liste.68'))),
    hatKorb || S.f.pruefen ? null : b('inbox', 'gold', tx('liste.69'), () => run('zu_pruefen', null, tx('liste.70'))),
    b('tag', 'teal', tx('liste.71'), () => run('tags_einlesen', null, tx('liste.72'))),
    b('ocr', 'blue', tx('liste.73'), () => run('reocr', null, tx('liste.74')), tx(OCR_KNOPF_TITEL)),
    hatKorb ? null : b('doc', 'slate', 'PDF/A', () => pdfaAuswahl(ids()), tx(PDFA_KNOPF_TITEL)),
    hatKorb ? b('restore', 'green', idsAktiv.length ? tx('liste.wiederherstellen_n', { n: idsKorb.length }) : tx('liste.77'), () => run('wiederherstellen', null, tx('liste.78'), idsKorb)) : null,
    idsAktiv.length ? b('trash', 'bordeaux', hatKorb ? tx('liste.papierkorb_n', { n: idsAktiv.length }) : tx('liste.80'), async () => { const idl = await korbMitAnhaengen(idsAktiv); if (idl) run('papierkorb', null, tx('liste.81'), idl); }) : null,
    S.f.papierkorb ? h('button', { class: 'btn small danger', title: tx('liste.82'), onclick: purgeSelected },
      icon('trash', 'sm'), tx('liste.83')) : null,
    h('button', { class: 'btn small', onclick: () => { S.sel.clear(); renderList(); } }, tx('liste.84'))].filter(Boolean));
}
/* Inhalt der Rückfrage „Endgültig löschen“ (0.2.38): sagt ausdrücklich, was gelöscht wird und was NICHT (Quelldateien bleiben) */
function purgeText(was, mehrzahl = false) {
  return h('div', { class: 'purge-text' },
    h('p', {}, h('b', {}, was), tx(mehrzahl ? 'liste.del_a' : 'liste.del_a_eins'), h('b', {}, tx('liste.del_b')), tx('liste.del_c')),
    h('div', { class: 'purge-box purge-weg' }, h('b', {}, tx('bo.103')),
      h('ul', {}, h('li', {}, tx('bo.104')), h('li', {}, tx('bo.105')),
        h('li', {}, tx('bo.106')), h('li', {}, tx('bo.107')))),
    h('div', { class: 'purge-box purge-bleibt' }, h('b', {}, tx('bo.108')),
      h('ul', {}, h('li', {}, tx('bo.109')),
        h('li', {}, tx('bo.110')), h('li', {}, tx('bo.111')))));
}
async function purgeSelected() {
  const ids = [...S.sel];
  if (!ids.length) return;
  const ok = await confirmBox({ title: tx('bo.112'), danger: true, ok: tx('bo.113'), icon: 'trash', color: 'bordeaux',
    text: purgeText(ids.length === 1 ? tx('bo.114') : tx('ff2.n_dokumente', { n: ids.length }), ids.length !== 1) });
  if (!ok) return;
  try {
    const r = await post('/api/bulk', { ids, aktion: 'purge' });
    if (r.fehler && r.fehler.length) toast(r.fehler[0], 'err');
    else toast(tx('ff2.endgueltig', { n: r.geaendert }), 'ok');
    S.sel.clear();
    if (S.active && ids.includes(S.active)) { S.meta = null; S.active = null; S.dirty = false; renderDetail(); }
    await reloadAll();
  } catch (e) { fail(e); }
}


/* ── Frühere Stände (Versionen, 0.14.0) ──────────────────────────────────── */
async function openVersionen(m0) {
  if (S.dirty && !(await saveMeta(true))) return;
  let m, daten;
  try { [m, daten] = await Promise.all([api('/api/doc/' + m0.id), api(`/api/doc/${m0.id}/versionen`)]); } catch (e) { return fail(e); }
  const liste = h('div', { class: 'versionen-liste', id: 'versionen-liste' });
  const zeigen = v => {
    const angaben = [v.titel, v.korrespondent, v.typ, v.datum ? fmtDate(v.datum) : ''].filter(Boolean).join(' · ') || tx('sp.01');
    const zurueck = h('button', { class: 'btn small', dataset: { vid: v.id }, disabled: !!m.geloescht,
      title: m.geloescht ? tx('sp.02') : tx('sp.03'), onclick: async () => {
        const ok = await confirmBox({ title: tx('sp.04'), icon: 'undo', color: 'teal', ok: tx('sp.05'),
          text: tx('sp.zurueck_text', { pdf: v.pdf ? tx('sp.und_seiten') : '', zeit: fmtDT(v.zeit) }) +
            (v.pdf ? tx('sp.07') : '') + tx('sp.08') });
        if (!ok) return;
        try {
          await post(`/api/doc/${m.id}/version/${v.id}/restore`);
          d.close();
          S.meta = await api('/api/doc/' + m.id); S.dirty = false;
          await reloadAll(); renderDetail(); toast(tx('sp.10'), 'ok', undoAction);
        } catch (e) { fail(e); }
      } }, icon('undo', 'sm c-teal'), tx('sp.11'));
    return h('div', { class: 'version', dataset: { vid: v.id } },
      h('div', { class: 'vkopf' }, h('b', {}, fmtDT(v.zeit)), ' ', h('span', { class: 'chip' }, v.pdf ? tx('sp.mit_pdf', { n: v.seiten || '?' }) : tx('sp.13'))),
      h('div', { class: 'vanlass' }, v.anlass ? tx('sp.14') + v.anlass : tx('sp.15')),
      h('div', { class: 'hint' }, angaben + (v.tags.length ? tx('sp.16') + v.tags.join(', ') : '')),
      h('div', { class: 'vknoepfe' },
        v.pdf ? h('a', { class: 'btn small', href: `/doc/${m.id}/version/${v.id}/pdf`, target: '_blank', rel: 'noopener', title: tx('sp.18') }, icon('external', 'sm c-blue'), tx('sp.19')) : null,
        zurueck));
  };
  liste.replaceChildren(...(daten.versionen.length ? daten.versionen.map(zeigen)
    : [h('div', { class: 'note', id: 'versionen-leer' }, tx('sp.20'))]));
  const d = openDialog({ title: tx('sp.fruehere', { titel: m.titel || m.id }), icon: 'undo', color: 'teal', cls: 'wide', focus: false,
    body: h('div', {},
      h('div', { class: 'note ok' }, tx('sp.fruehere_hinweis', { max: daten.max })),
      liste),
    footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('sp.23'))] });
}

/* ── Seiten bearbeiten (ordnen, drehen, löschen, teilen) ───────────────── */
async function openSeiten(m0) {
  if (S.dirty && !(await saveMeta(true))) return;
  let m;
  try { m = await api('/api/doc/' + m0.id); } catch (e) { return fail(e); }
  const n = m.seiten;
  const start = () => [...Array(n).keys()].map(p => ({ p, rot: 0, weg: false, teil: false }));
  let pages = start();
  const stamp = Date.now();
  const grid = h('div', { class: 'pgrid' });
  let dragFrom = null;
  const move = (i, j) => { if (j < 0 || j >= pages.length || i === j) return; const [x] = pages.splice(i, 1); pages.splice(j, 0, x); draw(); };
  const focusAt = i => setTimeout(() => { const c = grid.children[Math.max(0, Math.min(i, pages.length - 1))]; if (c) c.focus(); }, 0);
  const draw = () => {
    let pos = 0;
    grid.replaceChildren(...pages.map((pg, i) => {
      if (!pg.weg) pos++;
      const rot = h('button', { class: 'btn small', title: tx('sp.24'), 'aria-label': tx('sp.25'), onclick: () => { pg.rot = (pg.rot + 90) % 360; draw(); } }, '↻');
      const del = h('button', { class: 'btn small' + (pg.weg ? ' danger' : ''), title: pg.weg ? tx('sp.27') : tx('sp.28'), 'aria-label': pg.weg ? tx('sp.29') : tx('sp.30'), onclick: () => { pg.weg = !pg.weg; draw(); } }, pg.weg ? '↺' : '✕');
      const cut = i > 0 ? h('button', { class: 'pcut' + (pg.teil ? ' on' : ''), title: pg.teil ? tx('sp.32') : tx('sp.33'), 'aria-label': pg.teil ? tx('sp.34') : tx('sp.35'), onclick: () => { pg.teil = !pg.teil; draw(); } }, pg.teil ? tx('sp.36') : '✂') : null;
      const card = h('div', { class: 'pcard' + (pg.p !== i ? ' moved' : '') + (pg.weg ? ' weg' : '') + (pg.teil && i > 0 ? ' teil' : ''), draggable: 'true', tabindex: 0,
        title: tx('sp.urspruenglich', { n: pg.p + 1 }),
        onkeydown: e => { if (e.key === 'ArrowLeft') { e.preventDefault(); move(i, i - 1); focusAt(i - 1); } else if (e.key === 'ArrowRight') { e.preventDefault(); move(i, i + 1); focusAt(i + 1); } else if (e.key === 'r' || e.key === 'R') { pg.rot = (pg.rot + 90) % 360; draw(); focusAt(i); } else if (e.key === 'Delete') { pg.weg = !pg.weg; draw(); focusAt(i); } } },
        cut,
        h('div', { class: 'pimg' }, h('img', { src: `/doc/${m.id}/seite/${pg.p}?w=260&t=${stamp}`, alt: tx('sp.seite_n', { n: pg.p + 1 }), loading: 'lazy', draggable: 'false', style: pg.rot ? `transform: rotate(${pg.rot}deg)` : '' }),
          pg.weg ? h('div', { class: 'pweg' }, tx('sp.44')) : null),
        h('div', { class: 'pbar' },
          h('button', { class: 'btn small', title: tx('sp.45'), 'aria-label': tx('sp.46'), disabled: i === 0, onclick: () => move(i, i - 1) }, '◀'),
          h('span', { class: 'pnum' }, pg.weg ? h('span', { class: 'hint' }, '–') : h('b', {}, String(pos)), pg.p !== i ? h('span', { class: 'hint' }, tx('sp.war', { n: pg.p + 1 })) : null, pg.rot ? h('span', { class: 'hint' }, ` ${pg.rot}°`) : null),
          rot, del,
          h('button', { class: 'btn small', title: tx('sp.49'), 'aria-label': tx('sp.50'), disabled: i === pages.length - 1, onclick: () => move(i, i + 1) }, '▶')));
      card.addEventListener('dragstart', e => { dragFrom = i; card.classList.add('dragging'); e.dataTransfer.effectAllowed = 'move'; try { e.dataTransfer.setData('text/plain', String(i)); } catch (x) { /* */ } });
      card.addEventListener('dragend', () => { card.classList.remove('dragging'); dragFrom = null; });
      card.addEventListener('dragover', e => { if (dragFrom !== null) { e.preventDefault(); card.classList.add('over'); } });
      card.addEventListener('dragleave', () => card.classList.remove('over'));
      card.addEventListener('drop', e => { e.preventDefault(); card.classList.remove('over'); if (dragFrom !== null) move(dragFrom, i); });
      return card;
    }));
    const kept = pages.filter(x => !x.weg);
    const teile = 1 + plan().teilen.length;
    const changed = pages.some((x, i) => x.p !== i || x.rot || x.weg || (x.teil && i > 0));
    saveBtn.disabled = !changed || !kept.length;
    const nweg = pages.length - kept.length;
    info.textContent = !kept.length ? tx('sp.51') : !changed ? tx('sp.52')
      : [tx('sp.n_seiten', { n: kept.length }), nweg ? tx('sp.n_entfernt', { n: nweg }) : '', teile > 1 ? tx('sp.geteilt_in', { n: teile }) : ''].filter(Boolean).join(' · ') + tx('sp.56');
  };
  const plan = () => {
    const seiten = [], teilen = [];
    pages.forEach((x, i) => { if (x.weg) return; if (x.teil && i > 0 && seiten.length > 0) teilen.push(seiten.length); seiten.push({ nr: x.p, drehung: x.rot }); });
    return { seiten, teilen: [...new Set(teilen)].filter(t => t > 0 && t < seiten.length) };
  };
  const info = h('div', { class: 'hint', style: 'margin-right:auto' });
  const saveBtn = h('button', { class: 'btn primary', onclick: async () => {
    const pl = plan();
    const nweg = pages.filter(x => x.weg).length;
    if (nweg || pl.teilen.length) {
      const txt = [nweg ? tx('sp.entfernt_text', { n: nweg }) : '', pl.teilen.length ? tx('sp.teilen_text', { n: pl.teilen.length + 1 }) : '',
        tx('sp.59')].filter(Boolean).join(' ');
      const ok = await confirmBox({ title: tx('sp.60'), text: txt, ok: tx('sp.61'), icon: 'pages', color: 'orange' });
      if (!ok) return;
    }
    saveBtn.disabled = true;
    try {
      const r = await post(`/api/doc/${m.id}/seiten`, pl);
      S.meta = r; S.dirty = false;
      d.close();
      if (r.neu && r.neu.length) { await reloadAll(); toast(tx('sp.geteilt_toast', { n: r.neu.length + 1 }), 'ok', undoAction); }
      else toast(tx('sp.64'), 'ok', undoAction);
      renderDetail();
    } catch (e) { saveBtn.disabled = false; fail(e); }
  } }, icon('save'), tx('sp.65'));
  const d = openDialog({ title: tx('sp.bearbeiten', { titel: m.titel || m.id }), icon: 'pages', color: 'orange', cls: 'wide', focus: false,
    body: h('div', {},
      h('div', { class: 'note ok' }, tx('sp.67')),
      h('div', { style: 'display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap' },
        h('button', { class: 'btn small', onclick: () => { pages.reverse(); draw(); } }, tx('sp.68')),
        h('button', { class: 'btn small', onclick: () => { pages.forEach(x => { if (!x.weg) x.rot = (x.rot + 90) % 360; }); draw(); } }, tx('sp.69')),
        h('button', { class: 'btn small', onclick: () => { pages = start(); draw(); } }, tx('sp.70'))),
      grid),
    footer: [info, h('button', { class: 'btn', onclick: () => d.close() }, tx('sp.71')), saveBtn] });
  draw();
}

/* ── Tags, Korrespondenten, Typen verwalten ────────────────────────────── */
const STAMM = {
  thema: { get t() { return tx('stamm.thema_t'); }, get e() { return tx('stamm.thema_e'); }, ic: 'tag', c: 'teal' },
  tag: { get t() { return tx('stamm.tag_t'); }, get e() { return tx('stamm.tag_e'); }, ic: 'tag', c: 'orange' },
  korrespondent: { get t() { return tx('stamm.korr_t'); }, get e() { return tx('stamm.korr_e'); }, ic: 'person', c: 'violet' },
  typ: { get t() { return tx('stamm.typ_t'); }, get e() { return tx('stamm.typ_e'); }, ic: 'type', c: 'teal' } };
async function openVerwaltung(art = 'thema') {
  if (!S.info || !S.info.konfiguriert) return;
  const body = h('div');
  const footer = h('div', { style: 'display:contents' });
  const d = openDialog({ title: tx('vw.00'), icon: 'gear', color: 'slate', cls: 'wide', body, footer, focus: false });
  let eintraege = [], sel = new Set(), filt = '', nurEins = false;
  const tabs = h('div', { class: 'vtabs', role: 'tablist' });
  const suche = h('input', { class: 'input', placeholder: tx('vw.01'), autocomplete: 'off', 'aria-label': tx('vw.02'), oninput: e => { filt = e.target.value.trim().toLowerCase(); drawList(); } });
  const list = h('div', { class: 'vlist' });
  const count = h('span', { class: 'hint', style: 'margin-right:auto' });
  const btnMerge = h('button', { class: 'btn', onclick: () => merge() }, tx('vw.03'));
  const btnDel = h('button', { class: 'btn danger', onclick: () => loeschen() }, icon('trash'), tx('vw.04'));
  const btnAdd = h('button', { class: 'btn', onclick: () => themaNeu() }, icon('plus', 'sm c-green'), tx('vw.05'));
  const btnUmst = h('button', { class: 'btn primary', onclick: () => { d.close(); openThemenUmstellen(); } }, tx('vw.06'));
  const btnRaus = h('button', { class: 'btn', onclick: () => themenRaus() }, tx('vw.07'));
  const btnMuster = h('button', { class: 'btn', title: tx('vw.08'), onclick: () => themenMuster() }, icon('tag', 'sm c-teal'), tx('vw.09'));
  const eins = h('input', { type: 'checkbox', onchange: e => { nurEins = e.target.checked; drawList(); } });
  const alleBtn = h('button', { class: 'btn small', onclick: () => { sichtbar().forEach(x => sel.add(x.name)); drawList(); } }, tx('vw.10'));
  const keineBtn = h('button', { class: 'btn small', onclick: () => { sel.clear(); drawList(); } }, tx('vw.11'));
  const tools = h('div', { class: 'vtools' }, h('label', { class: 'checks', style: 'display:flex;gap:6px;align-items:center' }, eins, tx('vw.12')), alleBtn, keineBtn);
  const setFooter = () => footer.replaceChildren(...(art === 'thema'
    ? [count, h('button', { class: 'btn', onclick: () => d.close() }, tx('vw.13')), btnMuster, btnAdd, btnRaus, btnUmst]
    : [count, h('button', { class: 'btn', onclick: () => d.close() }, tx('vw.14')), btnMerge, btnDel]));
  const themenMuster = async () => {
    try {
      const r = await api('/api/themen');
      const habe = new Set(r.themen.map(x => x.name.toLowerCase()));
      const fehlt = (r.muster || []).filter(m => !habe.has(m.toLowerCase()));
      if (!fehlt.length) return toast(tx('vw.15'), 'ok');
      await post('/api/themen', { themen: [...r.themen.map(x => x.name), ...fehlt] });
      toast(tx('vw.muster_ergaenzt', { n: fehlt.length }), 'ok', undoAction); await refreshFacets(); await load();
    } catch (e) { fail(e); }
  };
  const themaNeu = async () => {
    const v = await promptBox({ title: tx('vw.17'), label: tx('vw.18'), ok: tx('vw.19'), icon: 'tag', color: 'teal' });
    if (!v) return;
    try { await post('/api/themen', { themen: [...eintraege.map(x => x.name), v] }); toast(tx('vw.thema_hinzu', { v }), 'ok', undoAction); await refreshFacets(); await load(); } catch (e) { fail(e); }
  };
  const themenRaus = async () => {
    if (!sel.size) return;
    try { await post('/api/themen', { themen: eintraege.map(x => x.name).filter(n => !sel.has(n)) }); toast(tx('vw.themen_raus', { n: sel.size }), 'ok', undoAction); sel.clear(); await refreshFacets(); await load(); } catch (e) { fail(e); }
  };
  const alsThema = async x => {
    try { await post('/api/themen', { themen: [...((S.facets && S.facets.themen) || []), x.name] }); toast(tx('vw.jetzt_thema', { name: x.name }), 'ok', undoAction); await refreshFacets(); await load(); } catch (e) { fail(e); }
  };
  const sichtbar = () => eintraege.filter(x => (!filt || x.name.toLowerCase().includes(filt)) && (!nurEins || (x.n + (x.papierkorb || 0)) <= 1));
  const run = async (alte, neu) => {
    try {
      const r = await post('/api/stammdaten', { art: art === 'thema' ? 'tag' : art, alte, neu });
      const teile = [tx('vw.dok_geaendert', { n: r.dokumente })];
      if (r.regeln_geaendert) teile.push(tx('vw.regeln_angepasst', { n: r.regeln_geaendert }));
      if (r.regeln_entfernt && r.regeln_entfernt.length) teile.push(tx('vw.regeln_entfernt', { liste: r.regeln_entfernt.join(', ') }));
      toast(teile.join(' · '), r.fehler && r.fehler.length ? 'err' : 'ok', undoAction, 8000);
      sel.clear();
      if (S.active && !S.dirty) { try { S.meta = await api('/api/doc/' + S.active); } catch (e) { S.meta = null; S.active = null; } }
      await reloadAll(); renderDetail();
      await load();
    } catch (e) { fail(e); }
  };
  const rename = async x => {
    const v = await promptBox({ title: tx('vw.umbenennen', { art: STAMM[art].e }), label: tx('vw.neuer_name', { name: x.name, n: x.n + x.papierkorb }), value: x.name, ok: tx('vw.28'), icon: STAMM[art].ic, color: STAMM[art].c });
    if (v === null || v === x.name || !v) return;
    const ziel = eintraege.find(e => e.name.toLowerCase() === v.toLowerCase() && e.name !== x.name);
    if (ziel && !(await confirmBox({ title: tx('vw.29'), text: tx('vw.gibt_es', { ziel: ziel.name, name: x.name }), ok: tx('vw.31'), icon: 'warn', color: 'gold' }))) return;
    run([x.name], ziel ? ziel.name : v);
  };
  const merge = async () => {
    const alte = [...sel];
    if (alte.length < 2) return;
    const vor = alte.map(n => eintraege.find(e => e.name === n)).sort((a, b) => b.n - a.n)[0].name;
    const v = await promptBox({ title: tx('vw.zusammenfuehren', { art: STAMM[art].t }), label: tx('vw.n_zu_einem', { n: alte.length }), value: vor, ok: tx('vw.34'), icon: STAMM[art].ic, color: STAMM[art].c });
    if (!v) return;
    run(alte, v);
  };
  const loeschen = async () => {
    const alte = [...sel];
    if (!alte.length) return;
    const n = alte.reduce((a, x) => { const e = eintraege.find(y => y.name === x); return a + (e ? e.n + e.papierkorb : 0); }, 0);
    const ok = await confirmBox({ title: tx('vw.loeschen_titel', { art: alte.length === 1 ? STAMM[art].e : STAMM[art].t }), text: tx('vw.loeschen_text', { liste: alte.map(x => '„' + x + '“').join(', '), n }), ok: tx('vw.37'), danger: true, icon: 'trash', color: 'bordeaux' });
    if (ok) run(alte, '');
  };
  const drawList = () => {
    const vis = sichtbar();
    list.replaceChildren(...(vis.length ? vis.map(x => {
      const cb = h('input', { type: 'checkbox', checked: sel.has(x.name), 'aria-label': tx('vw.38') + x.name, onchange: e => { e.target.checked ? sel.add(x.name) : sel.delete(x.name); upd(); } });
      return h('div', { class: 'vrow' }, cb, icon(STAMM[art].ic, 'sm c-' + STAMM[art].c), h('span', { class: 'vname', title: x.name }, x.name),
        x.thema && art === 'tag' ? h('span', { class: 'chip teal', title: tx('vw.39') }, tx('vw.40')) : null,
        h('span', { class: 'chip', title: tx('vw.41') }, String(x.n) + (x.papierkorb ? tx('vw.im_papierkorb', { n: x.papierkorb }) : '')),
        art === 'tag' && !x.thema ? h('button', { class: 'btn small', title: tx('vw.43'), onclick: () => alsThema(x) }, tx('vw.44')) : null,
        h('button', { class: 'btn small', onclick: () => rename(x) }, tx('vw.45')));
    }) : [h('div', { class: 'hint', style: 'padding:10px' }, eintraege.length ? tx('vw.46') : art === 'thema' ? tx('vw.47') : tx('vw.noch_keine', { art: STAMM[art].t }))]));
    upd();
  };
  const upd = () => {
    count.textContent = tx('vw.anzahl', { n: eintraege.length, art: STAMM[art].t }) + (nurEins ? tx('vw.nur_eins', { n: sichtbar().length }) : '') + (sel.size ? tx('vw.n_ausgew', { n: sel.size }) : '');
    btnMerge.disabled = sel.size < 2; btnDel.disabled = sel.size < 1; btnRaus.disabled = sel.size < 1;
  };
  const drawTabs = () => tabs.replaceChildren(...Object.entries(STAMM).map(([k, v]) => h('button', { class: 'vtab' + (k === art ? ' on' : ''), role: 'tab', 'aria-selected': k === art ? 'true' : 'false',
    onclick: () => { art = k; sel.clear(); filt = ''; suche.value = ''; nurEins = false; eins.checked = false; drawTabs(); load(); } }, icon(v.ic, 'sm c-' + v.c), v.t)));
  const load = async () => {
    setFooter();
    tools.hidden = art === 'thema';
    try { eintraege = art === 'thema' ? (await api('/api/themen')).themen.map(x => ({ ...x, papierkorb: 0 })) : (await api('/api/stammdaten?art=' + art)).eintraege; } catch (e) { return fail(e); }
    sel = new Set([...sel].filter(x => eintraege.some(e => e.name === x)));
    drawList();
  };
  body.replaceChildren(tabs,
    h('div', { class: 'hint', style: 'margin:8px 0' }, tx('vw.53')),
    h('div', { class: 'field' }, suche), tools, list);
  drawTabs(); await load();
}

/* ── Auf Themen umstellen (Zuordnungsdatei) ───────────────────────────── */
async function openThemenUmstellen() {
  let datei = null, name = '';
  const pick = h('input', { type: 'file', accept: '.csv,.txt,text/csv', hidden: true });
  const nameEl = h('span', { class: 'hint' }, tx('vw.54'));
  const rest = h('select', { class: 'input', style: 'max-width:420px' },
    h('option', { value: 'loeschen' }, tx('vw.55')), h('option', { value: 'behalten' }, tx('vw.56')));
  const out = h('div');
  const go = h('button', { class: 'btn primary', disabled: true, onclick: async () => {
    const ok = await confirmBox({ title: tx('vw.57'), text: tx('vw.58'), ok: tx('vw.59'), icon: 'tag', color: 'teal' });
    if (!ok) return;
    go.disabled = true;
    try {
      const r = await post('/api/themen/umstellen', { datei, rest: rest.value, vorschau: false });
      d.close();
      toast(tx('vw.umgestellt', { n: r.dokumente, themen: r.themen }) + (r.regeln_entfernt.length ? tx('vw.regeln_entf_teil', { liste: r.regeln_entfernt.join(', ') }) : ''), r.fehler.length ? 'err' : 'ok', undoAction, 10000);
      await reloadAll(); if (S.active && !S.dirty) { try { S.meta = await api('/api/doc/' + S.active); } catch (e) { /* */ } } renderDetail();
    } catch (e) { go.disabled = false; fail(e); }
  } }, tx('vw.62'));
  const vorschau = async () => {
    if (!datei) return;
    go.disabled = true;
    try {
      const v = await post('/api/themen/umstellen', { datei, rest: rest.value, vorschau: true });
      fill(out, h('div', { class: 'note ok' }, h('b', {}, tx('vw.tags_von_nach', { vorher: v.tags_vorher, nachher: v.tags_nachher })), tx('vw.dok_werden_geaendert', { n: v.dokumente, themen: v.themen.length }) + (v.neue_themen.length ? tx('vw.neu', { n: v.neue_themen.length }) : '') + (v.ohne_thema ? tx('vw.ohne_thema', { n: v.ohne_thema }) : '')),
        h('div', { class: 'sugg' }, ...v.themen.map(t => h('span', { class: 'chip teal' }, icon('tag'), t))),
        v.entfallen.length ? h('details', { style: 'margin-top:8px' }, h('summary', {}, tx('vw.entfallen', { n: v.entfallen.length }) + (rest.value === 'loeschen' ? tx('vw.entfallen_ja') : tx('vw.entfallen_nein'))), h('div', { class: 'hint', style: 'padding:6px 0' }, v.entfallen.join(', '))) : null);
      go.disabled = false;
    } catch (e) { out.replaceChildren(h('div', { class: 'note err' }, e.message)); }
  };
  pick.addEventListener('change', async () => {
    const f = pick.files[0]; if (!f) return;
    const buf = new Uint8Array(await f.arrayBuffer());
    let bin = ''; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
    datei = btoa(bin); name = f.name; nameEl.textContent = name; vorschau();
  });
  rest.addEventListener('change', vorschau);
  const d = openDialog({ title: tx('vw.68'), icon: 'tag', color: 'teal', cls: 'wide', focus: false,
    body: h('div', {},
      h('div', { class: 'note' }, tx('vw.69'), h('code', {}, tx('vw.70')), tx('rest.themen_schluss')),
      h('div', { class: 'row2', style: 'display:flex;gap:10px;align-items:center;margin:8px 0' }, h('button', { class: 'btn', onclick: () => pick.click() }, icon('folder', 'c-orange'), tx('vw.71')), nameEl, pick),
      h('div', { class: 'field' }, h('label', {}, tx('vw.72')), rest),
      out),
    footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('vw.73')), go] });
}

/* ── Dokumente zusammenfügen ───────────────────────────────────────────── */
function mergeSelected() {
  if (S.sel.size < 2) return;
  let order = [...S.sel];
  const info = id => S.items.find(x => x.id === id) || { id, titel: id };
  const titel = h('input', { class: 'input', value: info(order[0]).titel || '', maxlength: 200 });
  const alte = h('input', { type: 'checkbox', checked: true });
  const list = h('div', { class: 'mergelist' });
  const draw = () => {
    list.replaceChildren(...order.map((id, i) => h('div', { class: 'fi' },
      h('span', { class: 'hint', style: 'width:1.6em' }, String(i + 1) + '.'),
      h('span', { class: 'nm', title: info(id).titel || id }, info(id).titel || id),
      h('span', { class: 'hint' }, info(id).datum ? fmtDate(info(id).datum) : ''),
      h('button', { title: tx('vw.74'), 'aria-label': tx('vw.75'), disabled: i === 0, onclick: () => { [order[i - 1], order[i]] = [order[i], order[i - 1]]; draw(); } }, '▲'),
      h('button', { title: tx('vw.76'), 'aria-label': tx('vw.77'), disabled: i === order.length - 1, onclick: () => { [order[i + 1], order[i]] = [order[i], order[i + 1]]; draw(); } }, '▼'))));
  };
  draw();
  const go = h('button', { class: 'btn primary', onclick: async () => {
    go.disabled = true;
    try {
      const r = await post('/api/bulk', { ids: order, aktion: 'zusammenfuegen', wert: { titel: titel.value, alte_in_papierkorb: alte.checked } });
      if (r.fehler && r.fehler.length) throw new Error(r.fehler[0]);
      d.close(); S.sel.clear();
      toast(tx('vw.zusammengefuegt', { n: order.length }), 'ok', undoAction);
      await reloadAll();
      if (r.neu) selectDoc(r.neu);
    } catch (e) { go.disabled = false; fail(e); }
  } }, tx('vw.79'));
  const d = openDialog({ title: tx('vw.80'), icon: 'doc', color: 'blue',
    body: h('div', {},
      h('p', { class: 'hint' }, tx('vw.81')),
      list, h('div', { class: 'field', style: 'margin-top:10px' }, h('label', {}, tx('vw.82')), titel),
      h('label', { class: 'checks', style: 'display:flex;gap:8px;align-items:center;margin-top:8px' }, alte, tx('vw.83'))),
    footer: [h('button', { class: 'btn', onclick: () => d.close() }, tx('vw.84')), go] });
}

/* ── Detail ────────────────────────────────────────────────────────────── */
async function selectDoc(id) {
  if (S.active === id) return;
  if (S.dirty && !(await saveMeta(true))) return;
  S.active = id;
  document.querySelectorAll('.row.active').forEach(r => r.classList.remove('active'));
  const r = document.querySelector(`.row[data-id="${id}"]`);
  if (r) r.classList.add('active');
  try { S.meta = await api('/api/doc/' + id); S.dirty = false; renderDetail(); } catch (e) { S.active = null; S.meta = null; renderDetail(); fail(e); }
}
let fieldSeq = 0;
function field(label, ic, color, control, hint, tip) {
  const lab = h('label', tip ? { title: tip } : {}, icon(ic, 'sm c-' + color), label);
  const tgt = control && control.matches && (control.matches('input,select,textarea') ? control : control.querySelector('input,select,textarea'));
  if (tgt) { if (!tgt.id) tgt.id = 'f' + (++fieldSeq); lab.htmlFor = tgt.id; if (tip) tgt.title = tip; }
  return h('div', { class: 'field' }, lab, control, hint ? h('div', { class: 'hint' }, hint) : null);
}
const OCR_TXT = { get ok() { return tx('bp.03'); }, get vorhanden() { return tx('bp.04'); }, get fehlt() { return tx('bp.05'); }, get fehler() { return tx('bp.06'); } };
const OCR_KNOPF_TITEL = 'ocr2.knopf_titel';   // Textschlüssel – tx() erst bei der Anzeige
const OHNE_OCR = ['doc', 'docx', 'odt', 'rtf', 'xls', 'xlsx', 'ods', 'ppt', 'pptx', 'odp', 'csv', 'tsv', 'txt', 'eml', 'msg', 'xml'];
/* Lässt sich das Dokument mit Tesseract (neu) erkennen? Nicht bei Office-, Text- und E-Mail-Dateien – deren Text stammt aus der Datei. */
function ocrFaehig(m) {
  const namen = (m.originale || []).map(o => (o && o.name) || '').filter(Boolean);
  return namen.length > 0 && !namen.every(n => OHNE_OCR.includes(extOf(n)));
}
const DQ_TXT = { get text() { return tx('dq.text'); }, get datei() { return tx('dq.datei'); }, get dateiname() { return tx('dq.dateiname'); }, get eigenschaft() { return tx('dq.eigenschaft'); }, get erechnung() { return tx('dq.erechnung'); }, get mail() { return tx('dq.mail'); }, get manuell() { return tx('dq.manuell'); }, '': '' };

/* ── Größen ändern (Explorer-artig), Fokus, System-Viewer ─────────────── */
const LAYOUT = {
  layout_seite: { css: '--w-side', def: 200, min: 150, max: () => 520 },
  layout_detail: { css: '--w-detail', def: null, min: 380, max: () => Math.max(380, $('#main').clientWidth - 150 - 280 - 12) },
  layout_viewer: { css: '--h-viewer', def: null, min: 200, max: () => Math.max(220, window.innerHeight - 160) },
  layout_vorschau: { css: '--w-vorschau', def: null, min: 160, max: () => Math.max(160, $('#detail').clientWidth - 300 - 6) },
};
/* 0.9.24: Dokumentbereich und Vorschau werden als ANTEIL gespeichert (Promille), nicht als feste Pixel – sonst wuchs beim
   Verbreitern des Fensters nur noch die Dokumentenliste mit (Rückmeldung 03.11.2026). Die Seitenleiste bleibt in Pixeln.
   Alte Pixelwerte werden beim ersten Anzeigen einmal in Anteile umgerechnet. */
const ANTEIL = { layout_detail: { key: 'layout_detail_anteil', basis: () => $('#main') },
  layout_vorschau: { key: 'layout_vorschau_anteil', basis: () => $('#detail') } };
function basisBreite(key) { const el = ANTEIL[key].basis(); return el ? el.getBoundingClientRect().width / zoomFaktor() : 0; }
function zuAnteil(key, px) { const b = basisBreite(key); return (px > 0 && b > 0) ? Math.max(50, Math.min(950, Math.round(px / b * 1000))) : 0; }
function applyLayout() {
  const e = (S.info && S.info.einstellungen) || {};
  const umrechnen = [];
  for (const [k, c] of Object.entries(LAYOUT)) {
    const a = ANTEIL[k] ? Number(e[ANTEIL[k].key]) || 0 : 0;
    const v = Number(e[k]) || 0;
    if (a) $('#main').style.setProperty(c.css, (a / 10) + '%');
    else if (v) { $('#main').style.setProperty(c.css, v + 'px'); if (ANTEIL[k]) umrechnen.push([k, v]); }
    else if (k === 'layout_seite' && enUI()) $('#main').style.setProperty(c.css, '250px');      // 1.4.0: englische Beschriftungen sind länger
    else $('#main').style.removeProperty(c.css);
  }
  if (umrechnen.length) requestAnimationFrame(() => { for (const [k, v] of umrechnen) if (zuAnteil(k, v)) saveLayout(k, v); });
}
async function saveLayout(key, value) {
  const an = ANTEIL[key];
  const a = an ? zuAnteil(key, value) : 0;
  const daten = an ? { [key]: 0, [an.key]: a } : { [key]: value };
  try {
    await post('/api/settings', daten);
    if (S.info && S.info.einstellungen) Object.assign(S.info.einstellungen, daten);
    if (an) { if (a) $('#main').style.setProperty(LAYOUT[key].css, (a / 10) + '%'); else $('#main').style.removeProperty(LAYOUT[key].css); }
  } catch (e) { /* nicht kritisch */ }
}
function setLayoutLive(key, value) {
  const c = LAYOUT[key];
  if (value) $('#main').style.setProperty(c.css, value + 'px'); else $('#main').style.removeProperty(c.css);
}
function clampLayout(key, v) { const c = LAYOUT[key]; return Math.round(Math.max(c.min, Math.min(c.max(), v))); }
function currentSize(key) {
  const main = $('#main');
  if (key === 'layout_seite') return $('#side').getBoundingClientRect().width;
  if (key === 'layout_detail') return $('#detail').getBoundingClientRect().width;
  if (key === 'layout_vorschau') { const fr = $('#dframe'); return fr ? fr.getBoundingClientRect().width : 0; }
  const f = document.querySelector('.viewer'); return f ? f.getBoundingClientRect().height : 0;
}
const zoomFaktor = () => Math.max(0.6, Math.min(1.6, parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--zoom')) || 1));
function makeSplitter(cls, title, key, el) {
  const sp = el || h('div', { class: cls, role: 'separator', tabindex: 0, title });
  const horiz = key === 'layout_viewer';
  let start = null;
  sp.addEventListener('pointerdown', e => {
    e.preventDefault();
    sp.setPointerCapture(e.pointerId);
    sp.classList.add('drag');
    document.documentElement.classList.add('dragging');         // PDF-Vorschau (iframe) darf die Mausereignisse beim Ziehen nicht schlucken
    start = { pos: horiz ? e.clientY : e.clientX, size: currentSize(key) / zoomFaktor() };     // Mausmaße sind sichtbare Pixel, gespeichert wird in Layout-Pixeln
  });
  sp.addEventListener('pointermove', e => {
    if (!start) return;
    const d = ((horiz ? e.clientY : e.clientX) - start.pos) / zoomFaktor();
    const v = clampLayout(key, start.size + (key === 'layout_detail' ? -d : d));
    setLayoutLive(key, v);
    sp.dataset.val = String(v);
  });
  const end = async () => {
    if (!start) return;
    start = null; sp.classList.remove('drag'); document.documentElement.classList.remove('dragging');
    if (sp.dataset.val) { await saveLayout(key, Number(sp.dataset.val)); sp.dataset.val = ''; }
  };
  sp.addEventListener('pointerup', end);
  sp.addEventListener('pointercancel', end);
  sp.addEventListener('dblclick', async () => { setLayoutLive(key, 0); await saveLayout(key, 0); });
  sp.addEventListener('keydown', async e => {
    const inc = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!inc) return;
    e.preventDefault();
    const v = clampLayout(key, currentSize(key) / zoomFaktor() + inc * (key === 'layout_detail' ? -1 : 1) * 24);
    setLayoutLive(key, v); await saveLayout(key, v);
  });
  return sp;
}
function toggleFokus() {
  $('#main').classList.toggle('fokus');
  renderDetail();
  renderTools();
}
function applyAnsicht() {
  const e = (S.info && S.info.einstellungen) || {};
  $('#main').dataset.ansicht = e.ansicht === 'vier' ? 'vier' : 'standard';
  $('#main').dataset.filter = e.filter_sichtbar === false ? 'aus' : 'an';
  $('#main').dataset.dichte = e.dichte === 'kompakt' ? 'kompakt' : 'normal';
  $('#top').dataset.kopf = e.kopf_nur_symbole ? 'symbole' : 'text';
  const z = Math.max(60, Math.min(160, Number(e.zoom) || 100));
  document.documentElement.style.setProperty('--zoom', String(z / 100));
}
async function setAnsicht(changes) {
  try {
    await post('/api/settings', changes);
    Object.assign(S.info.einstellungen, changes);
    applyAnsicht(); renderTools();
    if (('dichte' in changes || 'liste_tags' in changes) && S.items) renderList();
    if ('suche_papierkorb' in changes && S.info && S.info.konfiguriert) await loadDocs(true);
  } catch (e) { fail(e); }
}
async function resetLayout() {
  setLayoutLive('layout_seite', 0); setLayoutLive('layout_detail', 0); setLayoutLive('layout_viewer', 0); setLayoutLive('layout_vorschau', 0);
  await setAnsicht({ layout_seite: 0, layout_detail: 0, layout_viewer: 0, layout_vorschau: 0, layout_detail_anteil: 0, layout_vorschau_anteil: 0 });
  toast(tx('rest.groessen'), 'ok', null, 2500);
}
async function openExtern(was, nr) {
  if (!S.meta) return;
  try {
    const r = await post(`/api/doc/${S.meta.id}/open-extern`, { was, nr });
    toast(tx('bp.10') + r.datei, 'ok');
  } catch (e) { fail(e); }
}

/* 1.2.0: Original im Explorer zeigen – richtiger Ordner, Datei markiert */
/* ── Knopf „Original“ mit Menü (1.10.0): je Original öffnen / im Ordner / speichern ───────────────── */
function originalMenue(m) {
  const menu = h('div', { class: 'menu links', hidden: true });
  const mehrere = m.originale.length > 1;
  const item = (ic, titel, txt, fn) => h('button', { title: titel, role: 'menuitem', onclick: () => { menu.hidden = true; fn(); } }, icon(ic, 'c-teal'), txt);
  m.originale.forEach((o, i) => {
    if (i) menu.append(h('hr'));
    if (mehrere) menu.append(h('div', { class: 'vkopf' }, tx('det.orig_kopf', { n: i + 1, name: o.name || '' })));
    menu.append(
      item('external', tx('det.87') + (o.name || ''), tx('det.89'), () => openExtern('original', i)),
      item('folder', bsp(tx('det.90'), tx('det.90_lin')) + (o.name || ''), tx('det.92'), () => originalZeigen(i)),
      item('download', tx('det.94') + (o.name || ''), tx('det.96'), () => {
        const a = h('a', { href: `/doc/${m.id}/original/${i}`, download: o.name || '' });
        document.body.append(a); a.click(); a.remove();
      }));
  });
  const knopf = h('button', { class: 'btn', title: tx('det.orig_knopf_titel'), 'aria-haspopup': 'menu',
    onclick: e => { e.stopPropagation(); if (menuEl && menuEl !== menu) menuEl.hidden = true; menu.hidden = !menu.hidden; menuEl = menu; if (!menu.hidden) menueBeobachten(menu); } },
    icon('external', 'c-teal'), tx('det.orig_knopf'), icon('chev', 'sm'));
  return h('div', { class: 'menuwrap' }, knopf, menu);
}

/* 1.11.1: Das Menü bleibt im rollbaren Bereich, in dem sein Knopf steht - sonst wird es rechts abgeschnitten */
function menueEinpassen(menu) {
  menu.style.left = '0px';
  menu.style.maxWidth = '';
  let box = menu.parentElement;
  while (box && getComputedStyle(box).overflowX === 'visible' && getComputedStyle(box).overflowY === 'visible') box = box.parentElement;
  const rahmen = box || document.documentElement;
  const zoom = Number(getComputedStyle(document.documentElement).zoom) || 1;      // „Größe der Oberfläche“
  const links = (box ? box.getBoundingClientRect().left : 0) + rahmen.clientLeft * zoom + 8;
  const rechts = links + rahmen.clientWidth * zoom - 16;
  if (menu.getBoundingClientRect().width > rechts - links) menu.style.maxWidth = `${(rechts - links) / zoom}px`;
  const r = menu.getBoundingClientRect();
  menu.style.left = `${Math.max(Math.min(0, rechts - r.right), links - r.left) / zoom}px`;
}

/* 1.11.2: Ändert sich die Breite des Bereichs bei offenem Menü (Fenster, Spaltentrenner, „Größe der Oberfläche“),
   wird neu eingepasst - sonst bleibt die alte Verschiebung stehen und das Menü ist links abgeschnitten */
let menueWaechter = null;
function menueBeobachten(menu) {
  menueEinpassen(menu);
  if (menueWaechter) menueWaechter.disconnect();
  let box = menu.parentElement;
  while (box && getComputedStyle(box).overflowX === 'visible' && getComputedStyle(box).overflowY === 'visible') box = box.parentElement;
  menueWaechter = new ResizeObserver(() => { if (!menu.hidden) requestAnimationFrame(() => menueEinpassen(menu)); });
  menueWaechter.observe(box || document.documentElement);
  menueWaechter.observe(menu.parentElement);
}

async function originalZeigen(nr) {
  if (!S.meta) return;
  try {
    const r = await post(`/api/doc/${S.meta.id}/original-zeigen`, { nr });
    toast(tx('bp.12') + r.datei, 'ok');
  } catch (e) { fail(e); }
}

/* ── Eingabefeld mit vollständiger Auswahlliste (das Browser-Datalist filtert nach dem aktuellen Wert) ── */
function comboField(input, listId) {
  const menu = h('div', { class: 'combo-menu', hidden: true, role: 'listbox' });
  const btn = h('button', { class: 'combo-btn', type: 'button', title: tx('bp.13'), 'aria-label': tx('bp.14') }, '▾');
  const close = () => { menu.hidden = true; document.removeEventListener('mousedown', outside, true); };
  const outside = e => { if (!menu.contains(e.target) && e.target !== btn) close(); };
  btn.addEventListener('click', () => {
    if (!menu.hidden) { close(); return; }
    const opts = [...document.querySelectorAll(`#${listId} option`)].map(o => o.value).filter(Boolean);
    menu.replaceChildren(...(opts.length ? opts.map(v => h('button', { type: 'button', role: 'option',
      class: v === input.value ? 'sel' : '', onclick: () => { input.value = v; input.dispatchEvent(new Event('input', { bubbles: true })); close(); input.focus(); } }, v))
      : [h('div', { class: 'hint', style: 'padding:6px 10px' }, tx('bp.16'))]));
    menu.hidden = false;
    document.addEventListener('mousedown', outside, true);
  });
  input.addEventListener('keydown', e => { if (e.key === 'Escape' && !menu.hidden) { e.stopPropagation(); close(); } });
  return h('div', { class: 'combo' }, input, btn, menu);
}
/* 0.2.43: Kennzeichnung „automatisch – bitte prüfen“ (Korrespondent, Typ, Betrag, Fälligkeit) bis zum Speichern */
function autoMarke(wofuer, title) {
  return h('span', { class: 'automark', dataset: { auto: wofuer }, title }, h('span', { class: 'chip violet' }, icon('check', 'sm'), tx('det.auto')), tx('det.bitte_pruefen'));
}
function renderDetail() {
  const d = $('#detail'), m = S.meta;
  if (!m) {
    S.viewerKey = '';
    d.replaceChildren(h('div', { class: 'empty', style: 'padding-top:20vh' }, icon('doc', 'big c-blue'),
      h('div', {}, tx('detail.leer1')), h('p', { class: 'hint' }, tx('detail.leer2'))));
    return;
  }
  if (!d.querySelector('#dframe')) d.replaceChildren(h('div', { id: 'dhead' }), h('div', { id: 'dframe' }),
    makeSplitter('split dsplit', tx('det.01'), 'layout_vorschau'), h('div', { id: 'dbody' }));
  const key = `${m.id}:${m.ocr}:${m.seiten}:${m.ocr_sprache}:${(m.seitenfolge || []).join(',')}:${m.pdf}`;
  if (S.viewerKey !== key) {
    S.viewerKey = key;
    $('#dframe').replaceChildren(h('iframe', { class: 'viewer', title: tx('det.03'), src: `/doc/${m.id}/pdf?v=${encodeURIComponent(key)}#navpanes=0&view=FitH` }),
      makeSplitter('vsplit', tx('det.05'), 'layout_viewer'));
  }
  const inp = (id, v, extra = {}) => h('input', { id, class: 'input', value: v || '', autocomplete: 'off', ...extra });
  const fT = inp('f-titel', m.titel, { maxlength: 200 });
  const fD = datumFeld({ id: 'f-datum', value: m.datum || '' });
  const fK = inp('f-korr', m.korrespondent, { list: 'dl-korr', maxlength: 80 });
  const fY = inp('f-typ', m.typ, { list: 'dl-typ', maxlength: 60 });
  const fG = inp('f-tags', (m.tags || []).join(', '), { placeholder: tx('det.06') });
  const fN = h('textarea', { id: 'f-notiz', class: 'input', maxlength: 5000 }, '');
  fN.value = m.notiz || '';
  const dirtyEl = h('span', { class: 'dirty', hidden: true }, tx('det.07'));
  // Posteingang: Wer ein Dokument bearbeitet, hat es durchgesehen – der Haken fällt dann von selbst weg
  // (wieder setzen = bleibt im Posteingang). Hat der Nutzer den Haken selbst bedient, bleibt seine Wahl.
  const pruefChk = h('input', { type: 'checkbox', id: 'f-pruefen', checked: !!m.pruefen });
  const markDirty = () => {
    if (pruefChk.checked && !pruefChk.dataset.manuell) pruefChk.checked = false;
    S.dirty = true; dirtyEl.hidden = false;
  };
  pruefChk.addEventListener('change', () => { pruefChk.dataset.manuell = '1'; S.dirty = true; dirtyEl.hidden = false; });
  const feldInputs = {};
  const felderEls = S.felderDef.map(d => {
    const v = (m.felder || {})[d.id];
    let el;
    if (d.art === 'datum') el = datumFeld({ value: v || '', dataset: { feld: d.id } });
    else if (d.art === 'ja_nein') el = h('select', { class: 'input', dataset: { feld: d.id } },
      [['', '–'], ['ja', tx('det.08')], ['nein', tx('det.09')]].map(([val, l]) => h('option', { value: val, selected: feldEingabeWert(d, v) === val }, l)));
    else el = h('input', { class: 'input', value: feldEingabeWert(d, v), autocomplete: 'off', maxlength: 200, dataset: { feld: d.id },
      inputmode: d.art === 'text' ? 'text' : 'decimal', placeholder: d.art === 'betrag' ? tx('fmt.bsp_betrag', { b: bspBetrag() }) : d.art === 'zahl' ? tx('fmt.bsp_zahl', { b: bspZahl() }) : '' });
    el.addEventListener('input', markDirty);
    el.addEventListener('change', markDirty);
    feldInputs[d.id] = el;
    const [ic, col] = FELD_UI[d.art] || FELD_UI.text;
    const auto = (m.felder_auto || []).includes(d.id);           // 0.2.43: beim Import automatisch eingetragen
    return field(d.name, ic, col, el, auto ? autoMarke(d.id, tx('det.10'))
      : d.art === 'betrag' ? tx('det.11', { w: waehrCode(), b1: bspBetrag(), b2: bspZahl() }) : '');
  });
  for (const x of [fT, fD, fK, fY, fG, fN]) x.addEventListener('input', markDirty);
  // Fälligkeit erledigt + Vorschläge für Betrag/Fälligkeit aus dem Text (0.2.30)
  const fi = faellInfo();
  const erlChk = h('input', { type: 'checkbox', id: 'f-faellig-erledigt', checked: !!m.faellig_erledigt });
  const faellStat = h('span', { class: 'faellstat', id: 'faellstat' });
  const zeigeFaell = () => {
    const st = fi && feldInputs[fi.feld] ? faellStatusJS(feldInputs[fi.feld].value, erlChk.checked) : null;
    faellStat.className = 'faellstat' + (st ? ' ' + st.status : '');
    faellStat.textContent = st ? faellText(st) : tx('det.12');
  };
  erlChk.addEventListener('change', () => { markDirty(); zeigeFaell(); });
  if (fi && feldInputs[fi.feld]) { feldInputs[fi.feld].addEventListener('input', zeigeFaell); feldInputs[fi.feld].addEventListener('change', zeigeFaell); zeigeFaell(); }
  const faellRow = fi && feldInputs[fi.feld] ? h('div', { class: 'full faellrow' },
    h('label', { class: 'faellchk', title: tx('det.13') }, erlChk, tx('det.14')),
    faellStat) : null;
  const vorschlag = h('div', { class: 'full sugg vorschlag', id: 'feldvorschlaege' });
  const ladeVorschlaege = async (nochmal = true) => {
    if (!S.felderDef.length) return;
    try {
      const r = await api(`/api/doc/${m.id}/vorschlaege`);
      if (!vorschlag.isConnected || !S.meta || S.meta.id !== m.id) return;
      const chips = [];
      const mk = (fid, art, liste, label, ic) => {
        const el = fid ? feldInputs[fid] : null;
        if (!el) return;
        for (const v of liste || []) {
          const wert = art === 'betrag' ? feldEingabeWert({ art: 'betrag' }, v.wert) : v.wert;
          if (el.value === wert) continue;                         // steht schon so im Feld
          chips.push(h('button', { class: 'chip violet', type: 'button',
            title: tx('det.vorschlag_titel', { grund: v.grund + (v.hergeleitet ? tx('det.hergeleitet') : '') }),
            onclick: e => { el.value = wert; el.dispatchEvent(new Event('input', { bubbles: true })); e.currentTarget.remove(); if (!vorschlag.querySelector('button')) vorschlag.replaceChildren(); } },
            icon(ic), tx('ff3.vorschlag', { l: label, a: v.anzeige, g: v.grund })));
        }
      };
      mk(r.betrag_feld, 'betrag', r.betrag, (S.felderDef.find(x => x.id === r.betrag_feld) || {}).name || tx('det.18'), 'euro');
      mk(r.faelligkeit_feld, 'datum', r.faelligkeit, (S.felderDef.find(x => x.id === r.faelligkeit_feld) || {}).name || tx('det.19'), 'calendar');
      vorschlag.replaceChildren(...(chips.length ? [h('span', { class: 'hint' }, tx('det.20')), ...chips] : []));
    } catch (e) { if (nochmal) setTimeout(() => ladeVorschlaege(false), 700); /* Vorschläge sind nur Beiwerk: ein zweiter Versuch, sonst ohne */ }
  };
  // 1.14.0: Bei großen Beständen lernt das Programm im Hintergrund („laeuft“). Der Server antwortet dann sofort, gefragt wird später
  // erneut, solange dieses Dokument offen ist. Vorher hielten wartende Anfragen alle Verbindungen des Browsers besetzt.
  const holeGelernt = async (pfad, el) => {
    for (let pause = 1500; ; pause = Math.min(pause * 1.5, 15000)) {
      const r = await api(pfad);
      if (!r.laeuft) return r;
      await new Promise(f => setTimeout(f, pause));
      if (!el.isConnected || !S.meta || S.meta.id !== m.id) return r;
    }
  };
  const typVor = h('div', { class: 'sugg vorschlag', id: 'typvorschlaege' });      // 0.2.40: gelernte Typ-Vorschläge, solange das Typ-Feld leer ist
  const ladeTypVorschlag = async () => {
    try {
      const r = await holeGelernt(`/api/doc/${m.id}/typvorschlag`, typVor);
      if (!typVor.isConnected || !S.meta || S.meta.id !== m.id || !r.vorschlaege.length) return;
      const zeige = () => {
        const chips = fY.value.trim() ? [] : r.vorschlaege.map(v => h('button', { class: 'chip ' + (v.sicher ? 'green' : 'violet'), type: 'button',
          title: (v.sicher ? tx('det.22') : tx('det.23'))
            + tx('det.24'),
          onclick: () => { fY.value = v.typ; fY.dispatchEvent(new Event('input', { bubbles: true })); zeige(); } }, icon('type'), v.typ));
        typVor.replaceChildren(...(chips.length ? [h('span', { class: 'hint' }, tx('det.25')), ...chips] : []));
      };
      fY.addEventListener('input', zeige);
      zeige();
    } catch (e) { /* Vorschläge sind nur Beiwerk */ }
  };
  // 0.2.43: Korrespondent über Namen/Kennzeichen – Hinweis bei automatisch erkanntem, Vorschläge bei leerem Feld
  const korrVor = h('div', { class: 'sugg vorschlag', id: 'korrvorschlaege' });
  const ladeKorrVorschlag = async () => {
    try {
      const r = await holeGelernt(`/api/doc/${m.id}/korrvorschlag`, korrVor);
      if (!korrVor.isConnected || !S.meta || S.meta.id !== m.id) return;
      const zeige = () => {
        if (r.auto && fK.value.trim() === r.korrespondent) {
          const v = r.vorschlaege.find(x => x.name === r.korrespondent);
          korrVor.replaceChildren(autoMarke('korr', tx('det.27') + (v ? tx('det.korr_klammer', { begriff: v.begriff, wo: v.wo }) : '') + tx('det.korr_bestaetigt')));
          return;
        }
        const chips = fK.value.trim() ? [] : r.vorschlaege.map(v => h('button', { class: 'chip ' + (v.sicher ? 'green' : 'violet'), type: 'button',
          title: tx('det.gefunden', { begriff: v.begriff, wo: v.wo }) + (v.sicher ? tx('det.30') : (r.grund ? tx('det.31') + r.grund + '. ' : tx('det.32'))) + tx('det.33'),
          onclick: () => { fK.value = v.name; fK.dispatchEvent(new Event('input', { bubbles: true })); zeige(); } }, icon('person'), v.name));
        korrVor.replaceChildren(...(chips.length ? [h('span', { class: 'hint' }, tx('det.34')), ...chips] : []));
      };
      fK.addEventListener('input', zeige);
      zeige();
    } catch (e) { /* Vorschläge sind nur Beiwerk */ }
  };
  const typAuto = m.typ_auto ? h('div', { class: 'sugg vorschlag', id: 'typauto' }, autoMarke('typ', tx('det.35'))) : null;
  if (typAuto) fY.addEventListener('input', () => { typAuto.hidden = fY.value !== m.typ; });
  // 0.12.0: Tags, die eine Regel beim Import gesetzt hat (Marke bis zum Speichern) und die Regeln, die gegriffen haben
  const tagsAutoListe = m.tags_auto || [];
  const tagsAuto = tagsAutoListe.length ? h('div', { class: 'sugg vorschlag', id: 'tagsauto' }, autoMarke('tags',
    tx('det.36') + tagsAutoListe.join(', ') + tx('det.tags_bestaetigt')),
    ' ', h('span', { class: 'hint' }, tagsAutoListe.join(', '))) : null;
  if (tagsAuto) fG.addEventListener('input', () => {
    const jetzt = new Set(fG.value.split(',').map(x => x.trim().toLowerCase()));
    tagsAuto.hidden = !tagsAutoListe.some(t => jetzt.has(t.toLowerCase()));
  });
  const regelnInfo = (m.regeln_treffer || []).length ? h('div', { class: 'hint', id: 'regeln-treffer',
    title: tx('det.37') },
    tx('det.38'), h('b', {}, m.regeln_treffer.join(', '))) : null;
  // 0.2.43: gelernte Themen (nur Vorschlag, höchstens drei)
  const themenVor = h('div', { class: 'sugg vorschlag', id: 'themenvorschlaege' });
  const ladeThemenVorschlag = async () => {
    try {
      const r = await holeGelernt(`/api/doc/${m.id}/themenvorschlag`, themenVor);
      if (!themenVor.isConnected || !S.meta || S.meta.id !== m.id || !r.vorschlaege.length) return;
      const zeige = () => {
        const have = new Set(fG.value.split(',').map(x => x.trim().toLowerCase()).filter(Boolean));
        const chips = r.vorschlaege.filter(v => !have.has(v.thema.toLowerCase())).map(v => h('button', { class: 'chip teal', type: 'button',
          title: tx('det.40'),
          onclick: () => { addTag(v.thema); zeige(); } }, icon('tag'), v.thema));
        themenVor.replaceChildren(...(chips.length ? [h('span', { class: 'hint' }, tx('det.41')), ...chips] : []));
      };
      fG.addEventListener('input', zeige);
      zeige();
    } catch (e) { /* Vorschläge sind nur Beiwerk */ }
  };
  const sugg = h('div', { class: 'sugg' });
  const tagHint = h('div', { class: 'taghint' });
  const addTag = name => { fG.value = (fG.value.trim() ? fG.value.trim().replace(/,\s*$/, '') + ', ' : '') + name; markDirty(); tippend = false; fillSugg(); };
  let tippend = false;                                   // erst nach Eingabe im Feld filtern Themen mit
  const themenOffen = () => !!((S.info && S.info.einstellungen) || {}).themen_offen;     // je Rechner gespeichert (die lokale Adresse wechselt bei jedem Start, Browserspeicher ginge verloren)
  const themenBtn = h('button', { class: 'btn small', type: 'button', title: tx('det.42') });
  themenBtn.addEventListener('click', async () => {
    const neu = !themenOffen();
    if (S.info && S.info.einstellungen) S.info.einstellungen.themen_offen = neu;      // sofort sichtbar, Speichern danach
    tippend = false;
    fillSugg();
    try { await post('/api/settings', { themen_offen: neu }); } catch (e) { /* nicht kritisch */ }
  });
  // Begrenzt die Chips auf zwei Zeilen (kein Bildlauf). Schaltfläche „Alle … anzeigen“ nur, wenn mehr da ist.
  const fitSugg = () => {
    sugg.style.maxHeight = '';
    sugg.classList.remove('cap');
    const chips = sugg.children;
    if (!sugg.isConnected || !chips.length || sugg.dataset.tippt) { themenBtn.hidden = true; return; }
    const hoehe = chips[0].offsetHeight, gap = 5;
    const ueber = sugg.scrollHeight > 2 * hoehe + gap + 2;                         // mehr als zwei Zeilen?
    const offen = themenOffen();
    if (ueber && !offen) { sugg.style.maxHeight = (2 * hoehe + gap) + 'px'; sugg.classList.add('cap'); }
    themenBtn.hidden = !ueber;
    themenBtn.replaceChildren(icon('tag', 'c-teal'), offen ? tx('det.43') : tx('det.alle_n', { art: sugg.dataset.art, n: chips.length }));
  };
  const fillSugg = () => {
    const list = fG.value.split(',').map(s => s.trim()).filter(Boolean);
    const have = new Set(list.map(s => s.toLowerCase()));
    const themen = (S.facets && S.facets.themen) || [];
    const th = new Set(themen.map(t => t.toLowerCase()));
    // 0.10.18: Themen alphabetisch (deutsche Sortierung, Groß-/Kleinschreibung egal); ohne Themenliste die meistgenutzten Tags
    const zaehl = new Map((S.facets ? S.facets.tags : []).map(t => [t.name.toLowerCase(), t.n]));
    const quelle = themen.length
      ? themen.map((n, i) => ({ name: n, i })).sort((a, b) => a.name.localeCompare(b.name, 'de', { sensitivity: 'base' }) || a.i - b.i)
      : (S.facets ? S.facets.tags : []).slice(0, 10);
    const frei = quelle.filter(t => !have.has(t.name.toLowerCase()));
    const tippt = tippend ? fG.value.split(',').pop().trim().toLowerCase() : '';      // gerade getipptes Stück
    // immer sichtbar, ohne Bildlauf: beim Tippen nur die passenden (höchstens 8), sonst alle – auf zwei Zeilen gekürzt (fitSugg)
    const zeige = tippt ? frei.filter(t => t.name.toLowerCase().includes(tippt)).slice(0, 8) : frei;
    sugg.className = 'sugg';
    sugg.dataset.tippt = tippt ? '1' : '';
    sugg.dataset.art = themen.length ? tx('det.45') : tx('det.46');
    sugg.replaceChildren(...zeige.map(t =>
      h('button', { class: 'chip ' + (themen.length ? 'teal' : 'orange'), type: 'button', title: themen.length ? tx('det.47') : tx('det.48'), onclick: () => addTag(t.name) }, icon('tag'), t.name)));
    fitSugg();
    // Hinweise: zu lang, sieht nach Beschreibung aus, kein Thema
    const lang = list.filter(t => t.length > 40);
    const beschr = list.filter(t => t.length <= 40 && (t.length > 25 || t.split(/\s+/).length > 3));
    const fremd = themen.length ? list.filter(t => !th.has(t.toLowerCase()) && t.length <= 40) : [];
    tagHint.replaceChildren(...[
      lang.length ? h('div', { class: 'note err' }, tx('det.zu_lang', { liste: lang.join(tx('det.sep')) })) : null,
      beschr.length ? h('div', { class: 'hint warnhint' }, tx('det.beschr', { liste: beschr.join(tx('det.sep')) })) : null,
      fremd.length ? h('div', { class: 'hint' }, tx('det.51'), ...fremd.flatMap((t, i) => [i ? ', ' : '', h('b', {}, t), ' ',
        h('button', { class: 'btn small', type: 'button', title: tx('det.thema_aufnehmen', { t }), onclick: async () => {
          try { await post('/api/themen', { themen: [...themen, t] }); await refreshFacets(); fillSugg(); toast(tx('det.thema_jetzt', { t }), 'ok', undoAction); } catch (e) { fail(e); } } }, tx('det.54'))])) : null].filter(Boolean));
  };
  fG.addEventListener('input', () => { tippend = true; fillSugg(); });
  fillSugg();
  const textSugg = h('div', { class: 'sugg' });
  const textBtn = h('button', { class: 'btn small', type: 'button', title: tx('det.55') },
    icon('ocr', 'c-violet'), tx('det.56'));
  textBtn.addEventListener('click', async () => {
    textBtn.disabled = true;
    try {
      const r = await api(`/api/doc/${m.id}/tagvorschlaege`);
      if (S.meta && S.meta.id !== m.id) return;
      const have = () => new Set(fG.value.split(',').map(x => x.trim().toLowerCase()).filter(Boolean));
      const items = r.vorschlaege.filter(v => !have().has(v.tag.toLowerCase()));
      const chip = v => h('button', { class: 'chip ' + (v.thema ? 'teal' : v.bekannt ? 'green' : 'violet'), type: 'button',
        title: (v.thema ? tx('det.58') : v.bekannt ? tx('det.59') : tx('det.60')) + ' · ' + v.anzahl + tx('det.61'),
        onclick: e => { addTag(v.tag); e.currentTarget.remove(); } }, icon('tag'), v.tag);
      const vorn = items.filter(v => v.thema || v.bekannt), neu = items.filter(v => !v.thema && !v.bekannt);
      const mehr = neu.length ? h('button', { class: 'btn small', type: 'button', title: tx('det.62'), onclick: e => { e.currentTarget.replaceWith(...neu.map(chip)); } }, tx('det.mehr_woerter', { n: neu.length })) : null;
      textSugg.replaceChildren(...(items.length ? [...vorn.map(chip), mehr].filter(Boolean)
        : [h('span', { class: 'hint' }, r.hat_text ? tx('det.64') : tx('det.65'))]));
      if (!vorn.length && neu.length) textSugg.prepend(h('span', { class: 'hint' }, tx('det.66')));
    } catch (e) { fail(e); } finally { textBtn.disabled = false; }
  });
  const ocrNachholen = m.ocr === 'fehlt' || m.ocr === 'fehler';
  const ocrMoeglich = S.info.ocr.verfuegbar && ocrFaehig(m);            // 0.2.41: auch bei vorhandener Textebene (erkennt wirklich neu)
  const textHinweis = m.text_unbrauchbar && !m.geloescht ? h('div', { class: 'note err full', id: 'textmuell' }, icon('warn', 'sm c-bordeaux'),
    tx('det.zeichensalat', { q: Math.round((m.text_qualitaet || 0) * 100) }),
    ocrMoeglich ? h('button', { class: 'btn small', onclick: () => reocr(m.id) }, icon('ocr', 'sm c-blue'), tx('det.68'))
      : h('span', {}, S.info.ocr.verfuegbar ? tx('det.69') : tx('det.70'))) : null;
  const actions = h('div', { class: 'actions' },
    h('button', { class: 'btn primary', id: 'btn-save', onclick: () => saveMeta(false) }, icon('save'), tx('det.71')),
    m.pruefen ? h('button', { class: 'btn', id: 'btn-erledigt', title: tx('det.72'), onclick: () => { pruefChk.checked = false; pruefChk.dataset.manuell = '1'; saveMeta(false); } },
      icon('check', 'c-green'), S.f.pruefen ? tx('det.73') : tx('det.74')) : null,
    fi && !m.geloescht && !m.faellig_erledigt && (m.felder || {})[fi.feld] ? h('button', { class: 'btn', id: 'btn-faellig-erledigt', title: tx('det.75'),
      onclick: () => { erlChk.checked = true; erlChk.dispatchEvent(new Event('change')); saveMeta(false); } }, icon('check', 'c-green'), tx('det.76')) : null,
    h('button', { class: 'btn', title: bsp(tx('det.77'), tx('det.78')), onclick: () => openExtern('pdf', 0) }, icon('doc', 'c-bordeaux'), tx('det.79')),
    h('a', { class: 'btn', href: `/doc/${m.id}/pdf`, target: '_blank', rel: 'noopener', title: tx('det.81') }, icon('external', 'c-blue'), tx('det.82')),
    h('button', { class: 'btn', title: tx('det.83'), onclick: () => openSeiten(m) }, icon('pages', 'c-orange'), tx('det.84')),
    h('button', { class: 'btn', id: 'btn-versionen', title: tx('det.85'), onclick: () => openVersionen(m) }, icon('undo', 'c-teal'), tx('det.86')),
    originalMenue(m),
    ocrMoeglich ? h('button', { class: 'btn', id: 'btn-reocr', title: tx(OCR_KNOPF_TITEL), onclick: () => reocr(m.id) }, icon('ocr', 'c-blue'), ocrNachholen ? tx('det.97') : tx('det.98')) : null,
    m.pdfa || m.geloescht || !/\.pdf$/i.test(m.pdf || '') ? null : h('button', { class: 'btn', id: 'btn-pdfa', title: tx(PDFA_KNOPF_TITEL), onclick: () => pdfaDokument(m.id) }, icon('doc', 'c-slate'), tx('det.99')),
    h('button', { class: 'btn', onclick: applyRules }, icon('funnel', 'c-violet'), tx('det.100')),
    h('button', { class: 'btn', title: tx('det.101'), onclick: rereadTags }, icon('tag', 'c-teal'), tx('det.102')),
    h('button', { class: 'btn', title: tx('det.103'), onclick: showTagReport }, icon('info', 'c-slate'), tx('det.104')),
    m.geloescht ? [
      h('button', { class: 'btn', onclick: () => trashDoc(false) }, icon('restore', 'c-green'), tx('det.105')),
      h('button', { class: 'btn danger', onclick: purgeDoc }, icon('trash'), tx('det.106'))]
      : h('button', { class: 'btn', onclick: () => trashDoc(true) }, icon('trash', 'c-bordeaux'), tx('det.107')));
  const her = m.herkunft;
  const info = h('dl', { class: 'infogrid' },
    h('dt', {}, 'ID'), h('dd', {}, m.id),
    h('dt', {}, tx('det.109')), h('dd', {}, tx('det.herkunft', { zeit: fmtDT(m.importiert_am), quelle: enUI() ? (HERKUNFT_NAME[m.quelle] || m.quelle) : m.quelle })),
    her && her.art === 'E-Mail' ? [h('dt', {}, tx('det.111')), h('dd', {}, tx('ff3.von_betreff', { v: her.von || '', b: her.betreff || '' }))] : null,
    (m.mail_beziehung && m.mail_beziehung.mail) ? [h('dt', {}, tx('det.113')), h('dd', {},
      h('a', { href: '#', class: 'mailink', onclick: e => { e.preventDefault(); selectDoc(m.mail_beziehung.mail.id); } }, m.mail_beziehung.mail.titel),
      m.mail_beziehung.mail.geloescht ? tx('det.114') : '')] : null,
    (m.mail_beziehung && m.mail_beziehung.anhaenge.length) ? [h('dt', {}, tx('det.115')), h('dd', {},
      ...m.mail_beziehung.anhaenge.flatMap((x, i) => [i ? ', ' : '',
        h('a', { href: '#', class: 'mailink', onclick: e => { e.preventDefault(); selectDoc(x.id); } }, x.titel), x.geloescht ? tx('det.116') : '']))] : null,
    h('dt', {}, tx('det.117')), h('dd', {}, fmtDT(m.geaendert_am)),
    h('dt', {}, tx('det.118')), h('dd', {}, String(m.seiten)),
    h('dt', {}, tx('det.119')), h('dd', {}, h('span', { class: 'chip ' + (m.ocr === 'ok' || m.ocr === 'vorhanden' ? 'green' : m.ocr === 'fehler' ? 'red' : 'gold') },
      OCR_TXT[m.ocr] || m.ocr), m.ocr_sprache ? ` (${m.ocr_sprache})` : ''),
    m.pdfa ? [h('dt', {}, tx('det.121')), h('dd', {}, h('span', { class: 'chip green', title: tx('det.122') }, 'PDF/A-' + m.pdfa))] : null,
    h('dt', {}, tx('det.124')), h('dd', {}, m.pdf),
    (m.originale || []).filter(o => o && o.quell_pfad).map(o => [h('dt', {}, tx('det.125')), h('dd', { title: tx('det.126') }, o.quell_pfad)]),
    h('dt', {}, tx('det.127')), h('dd', {}, m.originale.map(o => tx('ff3.original', { n: o.name, b: fmtBytes(o.groesse || 0) })).join(', ')));
  const pre = h('pre', {}, tx('det.129'));
  const det = h('details', { class: 'text' }, h('summary', {}, tx('det.text_titel', { n: nfmt(m.text_laenge) })), pre);
  det.addEventListener('toggle', async () => {
    if (det.open && pre.dataset.loaded !== '1') {
      try { const r = await api(`/api/doc/${m.id}/text`); pre.textContent = r.text || tx('det.132'); pre.dataset.loaded = '1'; } catch (e) { pre.textContent = e.message; }
    }
  });
  $('#dhead').className = 'dhead';
  fill($('#dhead'), icon('doc', 'c-blue'), h('h2', { title: m.titel }, m.titel || tx('det.133')),
    m.geloescht ? chip('red', 'trash', tx('det.134')) : null,
    h('label', { class: 'pruef', title: tx('det.135') }, pruefChk, tx('det.136')),
    dirtyEl,
    // 1.2.1 (Wunsch Nutzer 04.12.2026): Der Knopf stand nur unten in der langen Knopfleiste; im Kopf bleibt er beim Blättern sichtbar
    h('button', { class: 'btn', id: 'btn-korb-kopf', title: m.geloescht ? tx('det.137') : tx('det.138'), onclick: () => trashDoc(!m.geloescht) },
      icon(m.geloescht ? 'restore' : 'trash', m.geloescht ? 'c-green' : 'c-bordeaux'), m.geloescht ? tx('det.139') : tx('det.140')),
    $('#main').classList.contains('fokus') ? h('button', { class: 'btn', id: 'btn-fokus', title: tx('det.141'), onclick: toggleFokus },
      icon('eye', 'c-blue'), tx('det.142')) : null);
  $('#dbody').className = 'dbody';
  $('#dbody').replaceChildren(...[
    mailBox(m),
    textHinweis,
    h('div', { class: 'form' },
      h('div', { class: 'full' }, field(tx('det.143'), 'doc', 'blue', fT)),
      field(tx('det.144'), 'calendar', 'gold', fD, DQ_TXT[m.datum_quelle] ? tx('det.145') + DQ_TXT[m.datum_quelle] : ''),
      h('div', {}, field(tx('det.146'), 'person', 'violet', comboField(fK, 'dl-korr'), tx('det.147'), tx('det.148')), korrVor),
      h('div', {}, field(tx('det.149'), 'type', 'teal', comboField(fY, 'dl-typ')), typAuto, typVor, h('div', { class: 'tagbtns' }, themenBtn, textBtn)),
      field(tx('det.150'), 'tag', 'orange', h('div', {}, fG, tagHint, tagsAuto, regelnInfo)),
      h('div', { class: 'full tagzone' }, themenVor, sugg, textSugg),
      felderEls,
      faellRow,
      vorschlag,
      h('div', { class: 'full' }, h('button', { class: 'btn small', type: 'button', title: tx('det.151'), onclick: openFelder },
        icon('gear', 'sm c-slate'), S.felderDef.length ? tx('det.152') : tx('det.153'))),
      h('div', { class: 'full' }, field(tx('det.154'), 'info', 'slate', fN))),
    actions, info, det].filter(Boolean));   // 0.2.43: ohne Zeichensalat-Hinweis stand oben „null“ (seit 0.2.41)
  if (window.ResizeObserver) {                          // Zeilenzahl der Chips neu bestimmen, wenn sich die Breite ändert
    let breite = 0;
    new ResizeObserver(() => { const w = sugg.clientWidth; if (w !== breite) { breite = w; fitSugg(); } }).observe(sugg);
  }
  requestAnimationFrame(fitSugg);
  ladeVorschlaege();
  ladeTypVorschlag();
  ladeKorrVorschlag();
  ladeThemenVorschlag();
}
async function saveMeta(silent) {
  if (!S.meta) return true;
  const g = id => document.getElementById(id);
  if (!g('f-titel')) return true;
  const body = { titel: g('f-titel').value, datum: g('f-datum').value, korrespondent: g('f-korr').value,
    typ: g('f-typ').value, tags: g('f-tags').value, notiz: g('f-notiz').value };
  const pc = g('f-pruefen');
  // 1.13.1 (Meldung Nutzer, 29.12.2026): „Speichern“ heißt erledigt, auch ohne Änderung – sonst meldet das Programm „Gespeichert“ und das
  // Dokument bleibt trotzdem im Posteingang. Nur ein selbst gesetzter Haken hält es dort.
  if (pc) { if (!silent && pc.checked && !pc.dataset.manuell) pc.checked = false; body.pruefen = pc.checked; }
  const fc = g('f-faellig-erledigt');
  if (fc) body.faellig_erledigt = fc.checked;
  const fe = document.querySelectorAll('#dbody [data-feld]');
  if (fe.length) { body.felder = {}; fe.forEach(el => { const fd = S.felderDef.find(x => x.id === el.dataset.feld); body.felder[el.dataset.feld] = zahlFuerServer(fd && fd.art, el.value); }); }
  try {
    const vorherPost = !!S.meta.pruefen;
    const m = await post('/api/doc/' + S.meta.id, body);
    m.text_laenge = S.meta.text_laenge;
    S.meta = m; S.dirty = false;
    const idx = S.items.findIndex(i => i.id === m.id);
    if (idx >= 0) Object.assign(S.items[idx], { titel: m.titel, datum: m.datum, korrespondent: m.korrespondent, typ: m.typ, tags: m.tags, felder: m.felder || {}, pruefen: m.pruefen, faellig_erledigt: !!m.faellig_erledigt,
      faellig: faellInfo() ? faellStatusJS((m.felder || {})[faellInfo().feld], !!m.faellig_erledigt) : null });
    const raus = (S.f.pruefen && !m.pruefen) || (S.f.faellig && !faelligPasst(m));
    if (!silent && raus && idx >= 0) {        // Posteingang erledigt bzw. nicht mehr fällig -> aus der Liste, nächstes Dokument öffnen
      S.items.splice(idx, 1); S.total = Math.max(0, S.total - 1); S.sel.delete(m.id);
      const nxt = S.items[Math.min(idx, S.items.length - 1)];
      S.active = null; S.meta = null;
      renderList(); refreshFacets(); refreshSummen();
      toast(S.f.faellig ? (S.items.length ? tx('ff3.gespeichert_faellig', { n: nfmt(S.total) }) : tx('bp.35'))
        : (S.items.length ? tx('ff3.gespeichert_post', { n: nfmt(S.total) }) : tx('bp.37')), 'ok', undoAction, 2600);
      if (nxt) await selectDoc(nxt.id); else renderDetail();
      return true;
    }
    if (alleAnsicht() && vorherPost !== !!m.pruefen) loadDocs(true);          // 1.13.1: wechselt zwischen Posteingang und „Alle Dokumente“
    if (!silent) { renderDetail(); toast(tx('bp.38'), 'ok', undoAction, 2200); }
    renderList();
    refreshFacets();
    refreshSummen();
    return true;
  } catch (e) { fail(e); return false; }
}
/* 1.2.0: Sammelleiste „In den Papierkorb“: Ist eine E-Mail mit noch aktiven Anhang-Dokumenten markiert, aber nicht alle ihre Anhänge, kommt dieselbe Frage wie im Dokument.
   Rückgabe: die Ids, die in den Papierkorb sollen – oder null (Abbruch). */
/* 1.2.1: Einzahl und Mehrzahl stimmen. 1.3.0 (Wunsch Nutzer 07.12.2026): erst die Frage, dann die Anhänge darunter (je Titel eine Zeile), dann der Hinweis */
function anhaengeFrage(einleitung, liste, schluss) {
  const kopf = txn('ff3.kopf', liste.length, { e: einleitung });
  return h('div', {}, h('p', {}, kopf), h('ul', { class: 'anhliste' }, liste.map(x => h('li', {}, '„' + x.titel + '“'))), h('p', {}, schluss));
}
async function korbMitAnhaengen(ids) {
  const mails = S.items.filter(i => ids.includes(i.id) && i.mail_rolle === 'mail' && i.mail_anhaenge > 0);
  if (!mails.length) return ids;
  try {
    const fehlen = [];
    for (const m of mails) {
      const d = await api('/api/doc/' + m.id);
      for (const x of ((d.mail_beziehung || {}).anhaenge || [])) if (!x.geloescht && !ids.includes(x.id)) fehlen.push(x);
    }
    if (!fehlen.length) return ids;
    const ja = await confirmBox({ title: tx('bp.41'), icon: 'trash', color: 'bordeaux',
      text: anhaengeFrage(mails.length === 1 ? tx('bp.42') : tx('bp.43'), fehlen,
        tx('ff3.frage_schluss', { x: fehlen.length === 1 ? tx('ff3.er') : tx('ff3.sie') })),
      ok: tx('bp.45'), cancel: tx('bp.46') });
    return ja ? [...ids, ...fehlen.map(x => x.id)] : ids;
  } catch (e) { fail(e); return null; }
}
async function trashDoc(del) {
  if (!S.meta) return;
  const id = S.meta.id;
  try {
    let mitAnhaengen = false;
    const akt = del ? ((S.meta.mail_beziehung || {}).anhaenge || []).filter(x => !x.geloescht) : [];
    if (akt.length) {          // 1.2.0: Mail mit Anhang-Dokumenten – Anhänge bleiben, wenn man es so will
      mitAnhaengen = await confirmBox({ title: tx('bp.47'), icon: 'trash', color: 'bordeaux',
        text: anhaengeFrage(tx('bp.48'), akt, tx('bp.49')),
        ok: tx('bp.50'), cancel: tx('bp.51') });
    }
    await post(`/api/doc/${id}/${del ? 'delete' : 'restore'}`, mitAnhaengen ? { anhaenge: true } : undefined);
    S.items = S.items.filter(i => i.id !== id); S.total = Math.max(0, S.total - 1);
    S.active = null; S.meta = null; S.dirty = false; renderDetail(); renderList();
    toast(del ? tx('bp.53') : tx('bp.54'), 'ok', undoAction);
    refreshFacets();
  } catch (e) { fail(e); }
}
/* 1.2.0: Hinweiskasten im Dokument einer E-Mail bzw. ihres Anhangs – mit der Option, alles zu einem Dokument zusammenzufügen. */
function mailBox(m) {
  const b = m.mail_beziehung;
  if (!b || (!b.mail && !(b.anhaenge || []).length)) return null;
  const knoten = [];
  if (m.herkunft && m.herkunft.mail_rolle === 'mail') {
    const n = b.anhaenge.length;
    knoten.push(h('b', {}, txn('ff3.mail_hat', n)));
    b.anhaenge.forEach((x, i) => knoten.push(i ? ', ' : '', h('a', { href: '#', onclick: e => { e.preventDefault(); selectDoc(x.id); } }, x.titel), x.geloescht ? tx('bp.61') : ''));
  } else if (b.mail) {
    knoten.push(h('b', {}, tx('bp.62')), h('a', { href: '#', onclick: e => { e.preventDefault(); selectDoc(b.mail.id); } }, b.mail.titel), b.mail.geloescht ? tx('bp.63') : '');
  }
  const ids = b.zusammenfuegbar || [];
  const knopf = ids.length >= 2 ? h('button', { class: 'btn small primary', id: 'btn-mail-zusammen', title: tx('bp.64'),
    onclick: () => mailZusammenfuegen(m, ids) }, icon('doc', 'sm'), tx('bp.65')) : null;
  return h('div', { class: 'note info mailbox', id: 'mailbox' }, icon('info', 'sm'), ' ', ...knoten, knopf ? h('div', { class: 'mailact' }, knopf) : null);
}
async function mailZusammenfuegen(m, ids) {
  const mailId = ids[0];
  const titel = m.herkunft && m.herkunft.mail_rolle === 'mail' ? (m.titel || '') : ((m.mail_beziehung.mail || {}).titel || m.titel || '');
  const ok = await confirmBox({ title: tx('bp.66'), icon: 'doc', color: 'blue', ok: tx('bp.67'),
    text: tx('ff3.zusammen_text', { a: ids.length - 1 === 1 ? tx('ff3.ihrem_anhang') : tx('ff3.ihren_anhaengen', { n: ids.length - 1 }), t: titel, n: ids.length }) });
  if (!ok) return;
  try {
    const r = await post('/api/bulk', { ids, aktion: 'zusammenfuegen', wert: { titel, alte_in_papierkorb: true } });
    if (r.fehler && r.fehler.length) throw new Error(r.fehler[0]);
    S.dirty = false; S.active = null; S.meta = null;
    toast(tx('bp.69'), 'ok', undoAction);
    await reloadAll();
    if (r.neu) selectDoc(r.neu);
  } catch (e) { fail(e); }
}
async function purgeDoc() {
  const m = S.meta;
  if (!m) return;
  const ok = await confirmBox({ title: tx('bp.70'), danger: true, ok: tx('bp.71'), icon: 'trash', color: 'bordeaux',
    text: purgeText(`„${m.titel || m.id}“`) });
  if (!ok) return;
  try { await post(`/api/doc/${m.id}/purge`); S.active = null; S.meta = null; S.dirty = false; toast(tx('bp.74'), 'ok'); renderDetail(); await reloadAll(); } catch (e) { fail(e); }
}
async function applyRules() {
  if (!S.meta) return;
  try {
    if (S.dirty && !(await saveMeta(true))) return;
    const m = await post(`/api/doc/${S.meta.id}/rules`);
    m.text_laenge = S.meta.text_laenge; S.meta = m; renderDetail(); toast(tx('bp.76'), 'ok'); await reloadAll();
  } catch (e) { fail(e); }
}
async function rereadTags() {
  if (!S.meta) return;
  try {
    if (S.dirty && !(await saveMeta(true))) return;
    const before = S.meta.tags.length;
    const m = await post(`/api/doc/${S.meta.id}/tags`);
    m.text_laenge = S.meta.text_laenge; S.meta = m; renderDetail();
    const n = m.tags.length - before;
    toast(n > 0 ? tx('ff3.tags_ergaenzt', { n }) : tx('bp.79'),
      n > 0 ? 'ok' : '', n > 0 ? null : { label: tx('bp.80'), fn: showTagReport });
    await reloadAll();
  } catch (e) { fail(e); }
}
async function showTagReport() {
  if (!S.meta) return;
  try {
    const r = await api(`/api/doc/${S.meta.id}/tagbericht`);
    const body = h('div', {},
      h('p', { class: 'hint' }, tx('bp.82') +
        bsp(tx('bp.83'), tx('bp.83_lin'))),
      ...r.dateien.map(f => h('div', { class: 'comp' },
        h('div', { class: 'ch' }, h('b', {}, f.name), h('span', { class: 'chip ' + (f.tags.length ? 'green' : 'gold') }, f.tags.length ? tx('ff3.tags_gefunden', { n: f.tags.length }) : tx('bp.85'))),
        f.tags.length ? h('div', {}, tx('bp.86'), f.tags.join(', '), f.neu.length ? '' : tx('bp.87')) : null,
        h('dl', { class: 'kv' }, f.zeilen.flatMap(z => [h('dt', {}, z[0]), h('dd', {}, z[1])])))),
      r.dateien.length ? null : h('div', { class: 'note' }, tx('bp.88')));
    openDialog({ title: tx('bp.89'), icon: 'tag', color: 'teal', focus: false, body,
      footer: [h('button', { class: 'btn primary', onclick: e => e.target.closest('.overlay').querySelector('.x').click() }, tx('bp.90'))] });
  } catch (e) { fail(e); }
}
/* ── PDF/A (0.9.0) ── */
const PDFA_KNOPF_TITEL = 'pdfa2.knopf_titel';   // Textschlüssel – tx() erst bei der Anzeige
async function pdfaAuswahl(ids) {
  const g = (S.info || {}).ghostscript || {};
  if (g.gesperrt) { gsHinweis(g); return; }       // 0.9.9: gesperrt = fehlt oder zu alt; der Kern sperrt zusätzlich selbst
  try { await post('/api/bulk', { ids, aktion: 'pdfa' }); toast(tx('ff3.pdfa_n', { n: ids.length }), 'ok'); openJobs(); } catch (e) { fail(e); }
}
async function pdfaDokument(id) {
  const g = (S.info || {}).ghostscript || {};
  if (g.gesperrt) { gsHinweis(g); return; }
  try { await post(`/api/doc/${id}/pdfa`); toast(tx('bp.94'), 'ok'); openJobs(); } catch (e) { fail(e); }
}
/* 0.9.9: Sperre mit Erklärung. Sagt, was los ist, warum die Aktualisierung wichtig ist und was ein Klick tut – und bietet
   die Aktualisierung gleich als Knopf an (Windows: Installer laden, Signatur prüfen, starten; sonst: Download-Seite). */
const GS_INSTALL_ERKLAERUNG = 'gs2.erklaerung';   // Textschlüssel – tx() erst bei der Anzeige
function gsHinweis(g) { gsSperreDialog(g || {}); }
function gsSperreDialog(g) {
  const fehlt = !g.verfuegbar;
  const zu = () => { const ov = d.el; if (ov && ov.isConnected) d.close(); };
  const body = h('div', {},
    h('div', { class: 'note' }, g.erklaerung || tx('bp.96')),
    g.installierbar ? h('p', { class: 'hint' }, tx(GS_INSTALL_ERKLAERUNG))
      : h('p', { class: 'hint' }, tx('bp.97')));
  const footer = [];
  if (g.installierbar) footer.push(h('button', { class: 'btn primary', id: 'btn-gs-aktualisieren', onclick: () => { zu(); gsInstallLos(); } },
    icon('download', 'sm'), fehlt ? tx('bp.98') : tx('bp.99')));
  footer.push(h('a', { class: 'btn' + (g.installierbar ? '' : ' primary'), href: g.link, target: '_blank', rel: 'noopener noreferrer' }, icon('external', 'sm'), tx('bp.100')));
  footer.push(h('button', { class: 'btn', onclick: () => zu() }, tx('bp.101')));
  const d = openDialog({ title: fehlt ? tx('bp.102') : tx('bp.103'), icon: 'warn', color: 'gold', focus: false, cls: 'narrow', body, footer });
  return d;
}
async function gsInstallFrage(vorspann) {
  const ok = await confirmBox({ title: tx('bp.104'),
    text: (vorspann ? vorspann + '\n\n' : '') + tx(GS_INSTALL_ERKLAERUNG) + tx('bp.105'),
    ok: tx('bp.106'), icon: 'download', color: 'blue' });
  if (!ok) return;
  await gsInstallLos();
}
async function gsInstallLos() {
  try { await post('/api/gs-install', { zustimmung: true }); } catch (e) { return fail(e); }
  toast(tx('bp.107'), 'ok', null, 4000);
  for (let i = 0; i < 900; i++) {
    await new Promise(r => setTimeout(r, 2000));
    try { await refreshState(); } catch (e) { /* weiter versuchen */ }
    const st = ((S.info || {}).ghostscript || {}).install || {};
    if (st.state === 'fertig') { toast(st.meldung, 'ok', null, 15000); break; }
    if (st.state === 'fehler') { toast(st.meldung, 'err', null, 15000); break; }
  }
}
async function reocr(id) {
  try { await post(`/api/doc/${id}/reocr`); toast(tx('bp.109'), 'ok'); openJobs(); } catch (e) { fail(e); }
}

/* ── Import ────────────────────────────────────────────────────────────── */
function walkEntry(entry, out) {
  return new Promise(async (resolve) => {
    try {
      if (entry.isFile) out.push(await new Promise((res, rej) => entry.file(res, rej)));
      else if (entry.isDirectory) {
        const rd = entry.createReader();
        let batch;
        do {
          batch = await new Promise((res, rej) => rd.readEntries(res, rej));
          for (const e of batch) await walkEntry(e, out);
        } while (batch.length);
      }
    } catch (e) { /* unlesbar – überspringen */ }
    resolve();
  });
}
async function filesFromDrop(dt) {
  const out = [];
  const items = dt.items ? [...dt.items] : [];
  const entries = items.map(i => (i.webkitGetAsEntry ? i.webkitGetAsEntry() : null)).filter(Boolean);   // synchron lesen!
  if (entries.length) { for (const e of entries) await walkEntry(e, out); } else out.push(...dt.files);
  return out;
}
function xhrUpload(session, file, onProgress) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open('POST', `/api/stage?session=${session}&name=${encodeURIComponent(file.name)}&mtime=${Math.round(file.lastModified || 0)}`);
    x.upload.onprogress = e => onProgress(e.loaded);
    x.onload = () => { if (x.status === 200) resolve(); else { let m = tx('bq.02'); try { m = JSON.parse(x.responseText).fehler || m; } catch (e) { /* */ } reject(new Error(tx('ff4.upload_zeile', { f: file.name, m }))); } };
    x.onerror = () => reject(new Error(tx('ff4.unterbrochen', { f: file.name })));
    x.send(file);
  });
}
let importDlg = null, importAdd = null;
function openImport(preset = [], pfad = '') {
  if (!S.info.konfiguriert) return toast(tx('imp.00'), 'err');
  if (importDlg) { importAdd(preset); return; }
  let files = [];
  const listEl = h('div', { class: 'filelist', hidden: true });
  const info = h('div', { class: 'hint' });
  const merge = h('input', { type: 'checkbox' });
  const quelle = h('select', { class: 'input', style: 'width:auto' },
    [['', tx('herk.auto')], ['Scanner', tx('herk.scanner')], ['Foto', tx('herk.foto')], ['E-Mail', tx('herk.email')], ['Datei', tx('herk.datei')], ['Ordner', tx('herk.ordner')]].map(([v, l]) => h('option', { value: v }, l)));
  const bar = h('div', { class: 'bar', hidden: true }, h('i'));
  const goBtn = h('button', { class: 'btn primary', disabled: true }, icon('import'), tx('imp.06'));
  const pathInp = h('input', { class: 'input', placeholder: bsp(tx('imp.07'), tx('imp.08')), autocomplete: 'off', value: pfad });
  const rec = h('input', { type: 'checkbox', checked: true });
  const draw = () => {
    listEl.hidden = !files.length;
    listEl.replaceChildren(...files.map((f, i) => h('div', { class: 'fi' }, icon(extOf(f.name) === 'pdf' ? 'doc' : ['eml', 'msg'].includes(extOf(f.name)) ? 'mail' : 'doc', 'sm c-blue'),
      h('span', { class: 'nm', title: f.name }, f.name), h('span', { class: 'hint' }, fmtBytes(f.size)),
      h('button', { title: tx('imp.09'), 'aria-label': tx('imp.10'), onclick: () => { files.splice(i, 1); draw(); } }, icon('x', 'sm')))));
    const imgs = files.filter(f => ZUSAMMENFASSBAR.includes(extOf(f.name))).length;   // 0.14.1: nur, was der Server zusammenfasst
    goBtn.disabled = !files.length;
    goBtn.lastChild.textContent = files.length ? tx('imp.n_dateien', { n: files.length }) : tx('imp.12');
    info.textContent = files.length ? tx(imgs > 1 ? 'imp.gesamt_bilder' : 'imp.gesamt', { groesse: fmtBytes(files.reduce((a, f) => a + f.size, 0)), n: imgs }) : '';
  };
  const add = list => {
    let skipped = 0;
    for (const f of list) {
      if (!SUPPORTED.includes(extOf(f.name)) || f.name.startsWith('.') || f.name.startsWith('~$')) { skipped++; continue; }
      if (f.size === 0) { skipped++; continue; }
      files.push(f);
    }
    if (skipped) toast(tx('imp.uebersprungen', { n: skipped }), '');
    draw();
  };
  importAdd = add;
  const pickFiles = h('input', { type: 'file', multiple: true, hidden: true, accept: SUPPORTED.map(e => '.' + e).join(',') });
  const pickDir = h('input', { type: 'file', hidden: true, webkitdirectory: true, directory: true });
  pickFiles.addEventListener('change', () => { add([...pickFiles.files]); pickFiles.value = ''; });
  pickDir.addEventListener('change', () => { add([...pickDir.files]); pickDir.value = ''; });
  const lo = S.info.office || { verfuegbar: true };
  const officeAlt = lo.verfuegbar && lo.zu_alt ? h('div', { class: 'note', id: 'office-veraltet' },
    h('b', {}, tx('imp.15') + (lo.version || '') + tx('imp.16')), tx('imp.17') + lo.mindest + tx('imp.18'),
    h('a', { class: 'btn small primary', href: lo.link, target: '_blank', rel: 'noopener noreferrer', title: lo.link }, icon('download', 'sm'), tx('imp.19')), ' ',
    h('button', { class: 'btn small', onclick: () => { importDlg && importDlg.close && importDlg.close(); openSystemcheck(); } }, icon('info', 'sm c-blue'), tx('imp.20'))) : null;
  const officeNote = lo.verfuegbar ? officeAlt : h('div', { class: 'note', id: 'office-hinweis' },
    h('b', {}, tx('imp.21')), tx('imp.22'),
    h('a', { class: 'btn small primary', href: lo.link, target: '_blank', rel: 'noopener noreferrer', title: lo.link }, icon('download', 'sm'), tx('imp.23')), ' ',
    h('button', { class: 'btn small', onclick: () => { importDlg && importDlg.close && importDlg.close(); openSystemcheck(); } }, icon('info', 'sm c-blue'), tx('imp.24')));
  const drop = h('div', { class: 'drop' }, icon('import', 'big c-green'), h('div', {}, h('b', {}, tx('imp.25'))),
    h('div', { class: 'hint' }, tx('imp.26')),
    h('div', { class: 'btns' },
      h('button', { class: 'btn', onclick: () => pickFiles.click() }, icon('doc', 'c-blue'), tx('imp.27')),
      h('button', { class: 'btn', onclick: () => pickDir.click() }, icon('folder', 'c-orange'), tx('imp.28'))), pickFiles, pickDir);
  goBtn.addEventListener('click', async () => {
    if (!files.length) return;
    goBtn.disabled = true; bar.hidden = false;
    const session = randHex(16), total = files.reduce((a, f) => a + f.size, 0);
    let sent = 0;
    try {
      for (const f of files) {
        await xhrUpload(session, f, l => { bar.firstChild.style.width = Math.min(100, ((sent + l) / total) * 100) + '%'; });
        sent += f.size;
      }
      await post('/api/stage/commit', { session, zusammenfassen: merge.checked, quelle: quelle.value });
      toast(tx('imp.29'), 'ok');
      dlg.close();
      openJobs();
    } catch (e) { fail(e); goBtn.disabled = false; bar.hidden = true; }
  });
  const folderBtn = h('button', { class: 'btn', onclick: async () => {
    try {
      const r = await post('/api/import-folder', { pfad: pathInp.value, rekursiv: rec.checked, quelle: quelle.value });
      toast(tx('imp.ordner_gestartet', { n: r.anzahl }), 'ok'); dlg.close(); openJobs();
    } catch (e) { fail(e); }
  } }, icon('folder', 'c-orange'), tx('imp.31'));
  const body = h('div', {},
    h('div', { class: 'sect' }, drop, officeNote, listEl, h('div', { style: 'margin-top:8px' }, info), bar),
    h('div', { class: 'sect checks' }, h('label', {}, merge, tx('imp.32')),
      h('div', { class: 'field', style: 'margin-top:6px;display:flex;gap:8px;align-items:center' }, h('label', { style: 'margin:0' }, tx('imp.33')), quelle)),
    h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-orange'), tx('imp.34')),
      h('div', { class: 'row2', style: 'grid-template-columns:1fr auto auto' }, h('div', { class: 'field' }, pathInp), ordnerKnopf(pathInp, { titel: tx('imp.35'), neu: false }), folderBtn),
      h('div', { class: 'checks' }, h('label', {}, rec, tx('imp.36'))),
      h('div', { class: 'hint' }, bsp(tx('imp.37'), tx('imp.37_lin')))));
  const dlg = openDialog({ title: tx('imp.38'), icon: 'import', color: 'green', body, focus: false, footer: [goBtn], onclose: () => { importDlg = null; importAdd = null; } });
  importDlg = dlg;
  for (const ev of ['dragenter', 'dragover']) drop.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); drop.classList.add('over'); });
  for (const ev of ['dragleave', 'drop']) drop.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); drop.classList.remove('over'); });
  drop.addEventListener('drop', async e => { hideVeil(); add(await filesFromDrop(e.dataTransfer)); });
  add(preset);
}

/* ── Aufträge ──────────────────────────────────────────────────────────── */
const JOB_ST = { get wartet() { return [tx('job.wartet'), 'gold']; }, get laeuft() { return [tx('job.laeuft'), 'blue']; }, get fertig() { return [tx('job.fertig'), 'green']; }, get abgebrochen() { return [tx('job.abgebrochen'), 'gold']; }, get fehler() { return [tx('job.fehler'), 'red']; } };
function resLine(r) {
  const ic = r.status === 'importiert' ? ['check', 'green'] : (r.status === 'duplikat' || r.status === 'uebersprungen') ? ['info', 'blue'] : r.status === 'fehler' ? ['xcircle', 'bordeaux'] : ['warn', 'gold'];
  let txt = r.name;
  if (r.status === 'importiert') {
    // 0.14.3: Texterkennung/PDF/A liefern weder titel noch (bei PDF/A) seiten – kein „→ <ID> (undefined S.)“ mehr
    if (r.titel) txt += ` → ${r.titel}`;
    const zus = [Number.isFinite(r.seiten) ? tx('imp.seiten', { n: r.seiten }) : '',
      r.ocr === 'fehlt' ? tx('imp.41') : r.ocr === 'fehler' ? tx('imp.42') : ''].filter(Boolean);
    if (zus.length) txt += ` (${zus.join(', ')})`;
  } else if (r.meldung) txt += ' – ' + r.meldung;
  if (r.status === 'importiert' && r.meldung) txt += ' – ' + r.meldung;
  if (r.status === 'importiert' && r.tags && r.tags.length) txt += tx('imp.44') + r.tags.join(', ');
  // 0.14.1: Hinweis „gescannte Seiten aufbewahrt“ mit Knopf zum Ordner
  const knopf = r.status === 'hinweis' && r.ordner ? h('button', { class: 'btn small', onclick: async () => { try { await post('/api/open-folder', { was: r.ordner }); } catch (e) { fail(e); } } }, icon('folder', 'sm c-orange'), tx('imp.45')) : null;
  return h('div', {}, icon(ic[0], 'sm c-' + ic[1]), h('span', {}, txt), knopf);
}
function jobCard(j) {
  const [lbl, col] = JOB_ST[j.state] || [j.state, 'slate'];
  const pct = j.total ? Math.round((j.done / j.total) * 100) : (j.state === 'fertig' ? 100 : 0);
  const z = j.zaehler;
  const sum = [z.importiert ? tx('imp.s_imp', { n: z.importiert }) : '', z.duplikat ? tx('imp.s_dup', { n: z.duplikat }) : '', z.fehler ? tx('imp.s_fehler', { n: z.fehler }) : '', z.uebersprungen ? tx('imp.s_uebersp', { n: z.uebersprungen }) : ''].filter(Boolean).join(' · ');
  return h('div', { class: 'job' },
    h('div', { class: 'jh' }, icon(j.art === 'eingang' ? 'inbox' : j.art === 'ocr' ? 'ocr' : j.art === 'ordner' ? 'folder' : 'import', 'c-' + col), h('b', {}, j.titel),
      h('span', { class: 'chip ' + col }, lbl),
      (j.state === 'wartet' || j.state === 'laeuft') ? h('button', { class: 'btn small', onclick: async () => { try { await post(`/api/jobs/${j.id}/cancel`); } catch (e) { fail(e); } } }, tx('imp.51')) : null),
    h('div', { class: 'bar' }, h('i', { style: `width:${pct}%` })),
    h('div', { class: 'cur' }, tx('imp.von', { done: j.done, total: j.total }) + (j.aktuell ? ` · ${j.aktuell}` : '') + (sum ? ` · ${sum}` : '')),
    j.ergebnisse.length ? h('div', { class: 'res' }, j.ergebnisse.map(resLine)) : null);
}
function renderJobsBody() {
  if (!S.jobsModal) return;
  const body = S.jobsModal.el.querySelector('.dcontent');
  const jobs = S.info.jobs;
  body.replaceChildren(...(jobs.length ? jobs.map(jobCard) : [h('div', { class: 'empty' }, icon('jobs', 'big c-teal'), h('div', {}, tx('imp.56')))]));
}
function openJobs() {
  if (S.jobsModal) { renderJobsBody(); return; }
  S.jobsModal = openDialog({ title: tx('imp.57'), icon: 'jobs', color: 'teal', body: h('div'), focus: false, cls: 'wide',
    footer: [h('button', { class: 'btn', onclick: async () => { try { await post('/api/jobs/clear'); await refreshState(); renderJobsBody(); } catch (e) { fail(e); } } }, tx('imp.58')),
      h('button', { class: 'btn primary', onclick: () => S.jobsModal.close() }, tx('imp.59'))],
    onclose: () => { S.jobsModal = null; } });
  refreshState().then(renderJobsBody).catch(fail);
}

/* ── Typ lernen (0.2.40) ───────────────────────────────────────────────── */
const proz = x => Math.round(x * 100) + ' %';
/* Zustand des Typ-Lernens in Klartext (Einstellungen, Regeldialog): was gelernt wurde, wann der Typ automatisch gesetzt wird, was nicht */
function typLernenInfo(st) {
  if (!st.aktiv) return [h('div', {}, tx('typlern.00'))];
  if (!st.bereit) return [h('div', { class: 'note' }, st.grund + tx('typlern.01'))];
  const selten = st.typen.filter(x => !x.gelernt);
  return [
    h('div', {}, tx('typlern.gelernt', { n: st.dokumente, typen: st.typen.filter(x => x.gelernt).length })),
    st.auto
      ? h('div', { class: 'note ok', id: 'typ-auto-info' }, tx('typlern.auto', { anteil: proz(st.anteil), erwartet: proz(st.erwartet) }))
      : h('div', { class: 'note', id: 'typ-auto-info' }, st.grund),
    selten.length ? h('div', { class: 'hint' }, tx('typlern.04') + selten.map(x => `${x.typ} (${x.anzahl})`).join(', ') + '.') : null,
  ].filter(Boolean);
}
const TYP_LERN_ERKLAERUNG = () => tx('typlern.06');

/* ── Ordnerauswahl zum Anklicken (0.10.17) ────────────────────────────────
   Gemeinsam für alle Ordnerfelder: Laufwerke und Ordner durchklicken, neuen Ordner anlegen.
   ordnerWahl() liefert den gewählten Pfad oder null (Abbruch). ordnerKnopf() hängt „Durchsuchen …“ an ein Feld. */
function ordnerWahl(o = {}) {
  return new Promise(res => {
    let fertig = false, d = null, fehler = '', laedt = true;
    const fin = v => { if (!fertig) { fertig = true; res(v); } };
    const content = h('div'), footer = h('div', { style: 'display:contents' });
    const dlg = openDialog({ title: o.titel || tx('bq.12'), icon: 'folder', color: 'orange', cls: 'wide', body: content, focus: false, footer, onclose: () => fin(null) });
    const laden = async (pfad, still) => {
      laedt = true; fehler = ''; zeige();
      try { d = await api('/api/ordner?pfad=' + encodeURIComponent(pfad || '')); }
      catch (er) {
        if (pfad && !still) return laden('', true);     // Startpfad gibt es nicht (mehr): bei den Laufwerken beginnen
        fehler = er.message; if (!d) d = { pfad: '', eltern: null, ordner: [], laufwerke: [], hinweis: '' };
      }
      laedt = false; zeige();
    };
    const neuAnlegen = async name => {
      if (!name.trim()) return toast(tx('bq.13'), 'err');
      try {
        const r = await post('/api/ordner-anlegen', { pfad: d.pfad, name });
        toast(r.neu ? tx('bq.14') + r.pfad : tx('bq.15') + r.pfad, 'ok');
        await laden(r.pfad);
      } catch (er) { fehler = er.message; zeige(); }
    };
    const zeige = () => {
      const x = d || { pfad: '', eltern: null, ordner: [], laufwerke: [] };
      const fPfad = h('input', { class: 'input', value: x.pfad, placeholder: x.pfad ? '' : tx('bq.16'), autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('bq.17') });
      fPfad.addEventListener('keydown', e => { if (e.key === 'Enter') laden(fPfad.value.trim()); });
      const fName = h('input', { class: 'input', placeholder: tx('bq.18'), autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('bq.19'), style: 'max-width:260px' });
      fName.addEventListener('keydown', e => { if (e.key === 'Enter') neuAnlegen(fName.value); });
      const anLaufwerken = !x.pfad;
      const trenn = x.pfad.includes('\\') || /^[A-Za-z]:/.test(x.pfad) ? '\\' : '/';
      const liste = anLaufwerken
        ? ((x.laufwerke || []).length ? x.laufwerke.map(l => h('button', { class: 'orow', title: l.typ, onclick: () => laden(l.pfad) },
            icon(l.art === 'usb' ? 'save' : l.art === 'netz' ? 'cloud' : 'folder', 'sm c-' + (l.art === 'usb' ? 'orange' : l.art === 'netz' ? 'blue' : 'teal')),
            tx('si2.ziel_zeile', { pfad: l.pfad, name: l.name ? ' „' + l.name + '“' : '', art: l.art === 'usb' ? tx('si2.usb') : l.art === 'netz' ? tx('si2.netz') : tx('si2.platte'), frei: l.frei !== null && l.frei !== undefined ? tx('si2.frei', { b: siBytes(l.frei) }) : '' })))
          : [h('div', { class: 'hint' }, bsp(tx('bq.21'), tx('bq.22')))])
        : (x.ordner.length ? x.ordner.map(n => h('button', { class: 'orow', onclick: () => laden(x.pfad.replace(/[\\/]+$/, '') + trenn + n) }, icon('folder', 'sm c-orange'), n))
          : [h('div', { class: 'hint', style: 'padding:8px' }, tx('bq.23'))]);
      fill(content,
        h('div', { class: 'note' }, o.hinweis || tx('bq.24')),
        h('div', { style: 'display:flex;gap:6px;align-items:center' }, fPfad, h('button', { class: 'btn small', onclick: () => laden(fPfad.value.trim()) }, tx('bq.25'))),
        h('div', { style: 'display:flex;gap:6px;flex-wrap:wrap;margin:8px 0' },
          h('button', { class: 'btn small', disabled: x.eltern === null || x.eltern === undefined, onclick: () => laden(x.eltern) }, tx('bq.26')),
          d && d.windows && x.pfad ? h('button', { class: 'btn small', onclick: () => laden('') }, icon('folder', 'sm c-teal'), tx('bq.27')) : null),
        laedt ? h('div', { class: 'hint' }, tx('bq.28')) : null,
        fehler ? h('div', { class: 'note err' }, icon('warn', 'sm'), ' ', fehler) : null,
        x.hinweis ? h('div', { class: 'hint' }, x.hinweis) : null,
        h('div', { class: 'olist', role: 'list' }, ...liste),
        x.gekuerzt ? h('div', { class: 'hint' }, tx('bq.29')) : null,
        !anLaufwerken && o.neu !== false ? h('div', { class: 'sect', style: 'margin-top:12px' }, h('h3', {}, icon('plus', 'c-green'), tx('bq.30')),
          h('div', { style: 'display:flex;gap:6px;flex-wrap:wrap;align-items:center' }, fName,
            h('button', { class: 'btn small', onclick: () => neuAnlegen(fName.value) }, icon('plus', 'sm c-green'), tx('bq.31'))),
          h('div', { class: 'hint' }, tx('bq.32'))) : null);
      footer.replaceChildren(h('button', { class: 'btn', onclick: () => dlg.close() }, tx('bq.33')),
        h('button', { class: 'btn primary', disabled: anLaufwerken || laedt, onclick: () => { const p = d && d.pfad; if (!p) return toast(tx('bq.34'), 'err'); fin(p); dlg.close(); } }, icon('check'), tx('kand.verwenden')));
    };
    zeige(); laden(o.start || '');
  });
}
/* Pfad in ein Feld übernehmen: Einzelfeld ersetzt den Text, Mehrzeilenfeld (viele=true) fügt eine Zeile an, ohne Doppelte. */
function pfadInFeld(feld, pfad, viele) {
  if (viele) {
    const zeilen = feld.value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    const gleich = s => s.replace(/[\\/]+$/, '').toLowerCase() === pfad.replace(/[\\/]+$/, '').toLowerCase();
    if (zeilen.some(gleich)) { toast(tx('bq.35'), 'ok'); return false; }
    zeilen.push(pfad); feld.value = zeilen.join('\n');
  } else feld.value = pfad;
  feld.dispatchEvent(new Event('input', { bubbles: true }));
  return true;
}
function ordnerKnopf(feld, o = {}) {
  const viele = !!o.viele;
  return h('button', { type: 'button', class: 'btn small ordner-knopf', title: viele ? tx('ordnerk.00') : tx('ordnerk.01'),
    onclick: async () => {
      const zeilen = viele ? feld.value.split(/\r?\n/).map(s => s.trim()).filter(Boolean) : [];
      const start = viele ? (zeilen[zeilen.length - 1] || '') : feld.value.trim();
      const p = await ordnerWahl({ titel: o.titel, start, hinweis: o.hinweis, neu: o.neu });
      if (p) pfadInFeld(feld, p, viele);
    } }, icon('folder', 'sm c-orange'), viele ? tx('ordnerk.02') : tx('ordnerk.03'));
}
function ordnerZeile(feld, o) { return h('div', { class: 'row2 ordner-zeile' }, h('div', { class: 'field', style: 'margin:0' }, feld), ordnerKnopf(feld, o)); }

/* ── Einstellungen ─────────────────────────────────────────────────────── */
function faellFeldName() { const f = faellInfo(); return ((S.felderDef || []).find(x => x.id === f.feld) || {}).name || f.feld; }
function openSettings(tab) {
  const e = S.info.einstellungen;
  const t = (id, v, ph = '') => h('input', { id, class: 'input', value: v || '', placeholder: ph, autocomplete: 'off' });
  const cb = (v, txt) => { const i = h('input', { type: 'checkbox', checked: !!v }); return [i, h('label', {}, i, txt)]; };
  const fA = t('s-arch', S.info.archiv_pfad), fE = t('s-ein', e.eingang_pfad, bsp(tx('einst.p_eingang_win'), tx('einst.p_eingang_lin'))), fT = t('s-tess', e.tesseract_pfad, tx('einst.p_leer_suchen')), fLO = t('s-lo', e.libreoffice_pfad, tx('einst.p_leer_suchen')), fGS = t('s-gs', e.gs_pfad, tx('einst.p_leer_suchen'));
  const fL = t('s-lang', e.ocr_sprache, 'deu+eng'), fDpi = h('input', { class: 'input', type: 'number', min: 150, max: 600, step: 50, value: e.render_dpi });
  const [cAct, lAct] = cb(e.eingang_aktiv, tx('einst.00'));
  const [cMov, lMov] = cb(e.eingang_verschieben, tx('einst.verschieben'));
  const [cMeld, lMeld] = cb(e.eingang_melden !== false, tx('einst.01'));   // 0.7.0
  const [cKopfS, lKopfS] = cb(e.kopf_nur_symbole, tx('einst.kopf_symbole'));
  const [cTraySicht, lTraySicht] = cb(e.tray_sichtbar !== false, tx('einst.02'));
  const [cHandy, lHandy] = cb(e.handy_aktiv, tx('handy.einst_ein'));   // 1.11.0
  const [cAuto, lAuto] = cb(e.autoexit, bsp(tx('einst.03'), tx('einst.04')));
  const [cTag, lTag] = cb(e.tags_auslesen, tx('einst.05'));
  const [cPdfa, lPdfa] = cb(e.pdfa_import, tx('einst.06'));
  cPdfa.disabled = !!(S.info.ghostscript || {}).gesperrt && !e.pdfa_import;   // 0.9.9 Poka-Yoke: erst Ghostscript in Ordnung bringen; ein schon eingeschalteter Schalter bleibt bedienbar (zum Ausschalten)
  if (cPdfa.disabled) lPdfa.title = tx('einst.07');
  const [cLern, lLern] = cb(e.typ_lernen !== false, tx('einst.08'));
  const lernBox = h('div', { class: 'typlern-status', id: 's-typ-status' }, h('div', { class: 'hint' }, tx('einst.09')));
  const [cKorr, lKorr] = cb(e.korr_erkennen !== false, tx('einst.10'));
  const [cVorb, lVorb] = cb(e.felder_vorbelegen !== false, tx('einst.11'));
  api('/api/typ_lernen').then(st => { if (lernBox.isConnected) { st.aktiv = cLern.checked; lernBox.replaceChildren(...typLernenInfo(st)); cLern.addEventListener('change', () => { st.aktiv = cLern.checked; lernBox.replaceChildren(...typLernenInfo(st)); }); } })
    .catch(() => { if (lernBox.isConnected) lernBox.replaceChildren(h('div', { class: 'hint' }, tx('einst.12'))); });
  const [cTagO, lTagO] = cb(e.tags_aus_ordnern, tx('einst.13'));
  const [cBSeite, lBSeite] = cb(e.bilder_seitenordner_ueberspringen, tx('einst.14'));
  const [cBVar, lBVar] = cb(e.bilder_varianten_zusammenfassen, tx('einst.15'));
  const PQ = [['Scanner', tx('einst.16')], ['Foto', tx('einst.pq_foto')], ['Datei', tx('einst.pq_datei')],
    ['E-Mail', tx('einst.18')], ['Ordner', tx('einst.20')]];
  const pqAn = new Set(String(e.posteingang_quellen || '').split(',').map(x => x.trim()).filter(Boolean));
  const pqEls = PQ.map(([k, txt]) => { const i = h('input', { type: 'checkbox', checked: pqAn.has(k), dataset: { q: k } }); return h('label', {}, i, txt); });
  const fBpx = h('input', { class: 'input', type: 'number', min: 0, max: 5000, step: 50, value: e.bilder_min_px, style: 'max-width:120px' });
  const fEr = h('input', { class: 'input', type: 'number', min: 0, max: 365, step: 1, value: e.erinnerung_tage === undefined ? 7 : e.erinnerung_tage, style: 'max-width:120px', 'aria-label': tx('einst.21') });
  const fVer = h('input', { class: 'input', id: 's-versionen', type: 'number', min: 1, max: 99, step: 1, value: e.versionen_max === undefined ? 10 : e.versionen_max, style: 'max-width:120px', 'aria-label': tx('einst.22') });   // 0.14.0
  const [cErS, lErS] = cb(e.erinnerung_start !== false, tx('einst.23'));
  const sel = (id, opts, cur) => h('select', { id, class: 'input' }, opts.map(([v, l]) => h('option', { value: v, selected: v === cur }, l)));
  const fSprache = sel('s-sprache', [['system', tx('sprache.name.system')], ['de', tx('sprache.name.de')], ['en', tx('sprache.name.en')]], e.sprache || 'system');
  const fFormat = sel('s-zahlformat', [['system', tx('einst.format.system')], ['de', tx('einst.format.de')], ['en-GB', tx('einst.format.gb')], ['en-US', tx('einst.format.us')]], e.zahlformat || 'system');
  const fWaehr = sel('s-waehrung', Object.keys(WAEHR_SYM).map(c => [c, c + ' – ' + tx('waehrung.' + c.toLowerCase())]), e.waehrung || 'EUR');
  const hSprEntwurf = h('div', { class: 'hint' }, tx('einstellungen.sprache_entwurf'));
  const sprZeigen = () => { hSprEntwurf.style.display = (fSprache.value === 'en' || (fSprache.value === 'system' && S.info.sprache === 'en')) ? '' : 'none'; };
  fSprache.addEventListener('change', sprZeigen); sprZeigen();
  const fHandyMin = sel('s-handymin', [5, 10, 15, 30].map(n => [n, tx('handy.einst_minuten_n', { n })]), Number(e.handy_minuten) || 15);
  const fTheme = sel('s-theme', [['system', bsp(tx('einst.wie_windows'), tx('rest.wie_system'))], ['hell', tx('ansicht.hell')], ['dunkel', tx('ansicht.dunkel')]], e.theme);
  const fBr = sel('s-br', [['auto', tx('einst.br_auto')], ['chromium', tx('einst.br_chromium')], ['chrome', tx('einst.br_chrome')], ['edge', tx('einst.br_edge')], ['firefox', tx('einst.br_firefox')], ['standard', tx('einst.br_standard')]], e.browser);
  const fBrP = t('s-brp', e.browser_pfad, bsp(tx('einst.p_browser_win'), tx('einst.p_browser_lin')));
  const fQu = h('textarea', { id: 's-quell', class: 'input', rows: 3, placeholder: bsp(tx('einst.25'), tx('einst.26')), spellcheck: 'false' }, e.quellabgleich_ordner || '');
  const upd = updateAbschnitt(e);
  const save = async (aelterOk = false, neuOk = false) => {
    try {
      const sprGeaendert = fSprache.value !== (e.sprache || 'system');    // 1.4.1: Hinweis auf den Neustart nur bei geänderter Sprache
      await post('/api/settings', { ...(aelterOk === true ? { archiv_aelter_ok: true } : {}), ...(neuOk === true ? { archiv_neu_ok: true } : {}), ...upd.werte(), archiv_pfad: fA.value, eingang_pfad: fE.value, eingang_aktiv: cAct.checked, handy_aktiv: cHandy.checked, handy_minuten: Number(fHandyMin.value), eingang_verschieben: cMov.checked, eingang_melden: cMeld.checked,
        tesseract_pfad: fT.value, libreoffice_pfad: fLO.value, gs_pfad: fGS.value, pdfa_import: cPdfa.checked, ocr_sprache: fL.value, render_dpi: Number(fDpi.value), theme: fTheme.value, sprache: fSprache.value, zahlformat: fFormat.value, waehrung: fWaehr.value, browser: fBr.value, browser_pfad: fBrP.value, autoexit: cAuto.checked, tray_sichtbar: cTraySicht.checked, kopf_nur_symbole: cKopfS.checked,
        tags_auslesen: cTag.checked, tags_aus_ordnern: cTagO.checked, typ_lernen: cLern.checked, korr_erkennen: cKorr.checked, felder_vorbelegen: cVorb.checked,
        bilder_seitenordner_ueberspringen: cBSeite.checked, bilder_varianten_zusammenfassen: cBVar.checked, bilder_min_px: Number(fBpx.value) || 0, quellabgleich_ordner: fQu.value, erinnerung_tage: Number(fEr.value), erinnerung_start: cErS.checked, versionen_max: Number(fVer.value),
        posteingang_quellen: pqEls.map(l => l.firstChild).filter(i => i.checked).map(i => i.dataset.q).join(',') });
      const changed = fA.value.trim() !== S.info.archiv_pfad;
      await refreshState(); datumFelderAktualisieren(); applyAnsicht(); renderTools(); dlg.close(); toast(tx('einst.gespeichert'), 'ok');
      if (sprGeaendert) toast(tx('einstellungen.sprache_neustart'), '', null, 40000);
      if (changed) { clearFilters(); S.active = null; S.meta = null; renderDetail(); }
      await reloadAll();
    } catch (er) {
      if (neuOk !== true && neuAbgelehnt(er)) {    // 1.9.1: Ordner nicht vorhanden – fragen; „Abbrechen“ ist keine Fehlermeldung
        if (await neuBestaetigen(er)) { await save(aelterOk, true); return; }
        try { await refreshState(); } catch (_e) { /* nichts zu melden */ }
        if (S.info && fA.value.trim() !== (S.info.archiv_pfad || '')) fA.value = S.info.archiv_pfad || '';
        return;
      }
      if (aelterOk !== true && await aelterBestaetigen(er)) { await save(true, neuOk); return; }    // 0.14.5 (Review C2, F3)
      // 0.14.3: Abgelehnt → Feld zeigt wieder den tatsächlich eingestellten Dokumentenordner (nicht den abgelehnten Pfad)
      try { await refreshState(); } catch (_e) { /* Meldung kommt unten */ }
      if (S.info && fA.value.trim() !== (S.info.archiv_pfad || '')) fA.value = S.info.archiv_pfad || '';
      fail(er);
    }
  };
  const body = h('div', {},
    h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-orange'), tx('einst.27')),
      h('div', { class: 'field' }, h('label', {}, tx('einst.28')), ordnerZeile(fA, { titel: tx('einst.29') }), h('div', { class: 'hint' }, tx('einst.30')),
        h('div', { class: 'hint', id: 's-ordnersprache' }, tx('ordnersprache.name') + ': ' + tx('sprache.name.' + (S.info.ordnersprache || 'de')) + '. ' + tx('ordnersprache.warnung')),
        // 0.14.8 (Vormerkung 17.11.2026): Umzug erklären statt raten lassen; 0.15.0 (Wunsch Nutzer, D5 (7)): deutlicher – Hinweiskasten mit Knöpfen
        h('div', { class: 'note info', id: 's-archiv-umziehen' }, h('b', {}, tx('einst.umzug_titel')), bsp(tx('einst.umzug_text'), tx('einst.umzug_text_lin')),
          h('div', { class: 'knoepfe' },
            h('a', { class: 'btn small', href: '/handbuch#umziehen', target: '_blank', rel: 'noopener' }, icon('info', 'sm c-blue'), tx('einst.umzug_anleitung')),
            h('a', { class: 'btn small', href: '/handbuch#wo', target: '_blank', rel: 'noopener' }, icon('folder', 'sm c-orange'), tx('einst.wo_liegt_was')),
            inhaltKnopf('s-inhalt-oeffnen')),
          h('div', { class: 'hint', id: 's-inhalt-satz' }, INHALT_SATZ())))),
    sicherungAbschnitt(() => dlg.close()),
    autostartAbschnitt(cAuto),
    upd.sect,
    h('div', { class: 'sect' }, h('h3', {}, icon('inbox', 'c-green'), tx('begriff.eingangsordner')),
      h('div', { class: 'field' }, h('label', {}, tx('einst.31')), ordnerZeile(fE, { titel: tx('einst.32') }), h('div', { class: 'hint' }, tx('einst.33')),
        // 0.14.8 (Nutzer 17.11.2026): Der Eingangsordner wirkt wie ein zweites Archiv – klarstellen, was dort wichtig ist
        h('div', { class: 'note', id: 's-eingang-briefkasten' }, h('b', {}, tx('einst.briefkasten_titel')), tx('einst.briefkasten_text'),
          h('a', { href: '/handbuch#wo', target: '_blank', rel: 'noopener' }, tx('einst.wo_liegt_was')))), h('div', { class: 'checks' }, lAct, lMov, lMeld),
      h('div', { class: 'hint' }, tx('einst.34')),
      S.info.eingang.fehler ? h('div', { class: 'note err' }, S.info.eingang.fehler) : null),
    h('div', { class: 'sect' }, h('h3', {}, icon('ocr', 'c-blue'), tx('einst.ocr_titel')),
      S.info.ocr.verfuegbar && !S.info.ocr.hinweis ? h('div', { class: 'note ok' }, tx('einst.ocr_gefunden', { version: S.info.ocr.version.replace(/^tesseract\s*/i, 'Tesseract '), exe: S.info.ocr.exe })) : null,
      S.info.ocr.hinweis ? h('div', { class: 'note' }, S.info.ocr.hinweis + ' ',
        h('button', { class: 'btn small', onclick: () => { dlg.close(); openSystemcheck(); } }, icon('download', 'sm c-blue'), tx('einst.download_links'))) : null,
      h('div', { class: 'form' }, h('div', { class: 'field full' }, h('label', {}, bsp(tx('einst.pfad_tesseract'), tx('einst.pfad_tesseract_lin'))), fT),
        h('div', { class: 'field' }, h('label', {}, tx('einst.ocr_sprachen')), fL), h('div', { class: 'field' }, h('label', {}, tx('einst.35')), fDpi))),
    h('div', { class: 'sect' }, h('h3', {}, icon('doc', 'c-blue'), tx('einst.lo_titel')),
      (lo => h('div', { class: lo.verfuegbar && !lo.zu_alt ? 'note ok' : 'note' }, lo.verfuegbar ? [(tx('einst.lo_gefunden', { version: lo.version ? tx('einst.lo_version', { v: lo.version }) : tx('einst.36'), exe: lo.exe }) + tx('einst.37')),
          lo.zu_alt ? h('div', {}, h('b', {}, tx('einst.veraltet')), tx('einst.lo_alt', { v: lo.mindest }),
            h('a', { class: 'btn small primary', href: lo.link, target: '_blank', rel: 'noopener noreferrer', title: lo.link }, icon('download', 'sm'), tx('einst.neue_fassung')), ' ',
            h('button', { class: 'btn small', onclick: () => { dlg.close(); openSystemcheck(); } }, icon('info', 'sm c-blue'), tx('einst.schritte'))) : null]
          : [tx('einst.38'),
        h('a', { class: 'btn small primary', href: lo.link, target: '_blank', rel: 'noopener noreferrer', title: lo.link }, icon('download', 'sm'), tx('einst.lo_download'))]))(S.info.office),
      h('div', { class: 'form' }, h('div', { class: 'field full' }, h('label', {}, bsp(tx('einst.39'), tx('einst.39_lin'))), fLO)),
      h('div', { class: 'hint' }, tx('einst.40'))),
    h('div', { class: 'sect' }, h('h3', {}, icon('doc', 'c-slate'), tx('einst.pdfa_titel')),
      (g => h('div', { class: g.verfuegbar && !g.zu_alt ? 'note ok' : 'note' }, g.verfuegbar ? (tx('einst.gs_gefunden', { exe: g.exe }) + (g.version ? tx('einst.gs_version', { v: g.version }) : '') + (g.zu_alt ? tx('einst.gs_zu_alt', { v: g.mindest }) : '')) : tx('einst.gs_fehlt'),
        !g.verfuegbar || g.zu_alt ? (g.installierbar ? h('button', { class: 'btn small primary', onclick: () => { dlg.close(); gsHinweis(g); } }, icon('download', 'sm'), g.verfuegbar ? tx('einst.gs_aktualisieren') : tx('einst.gs_installieren'))
          : h('a', { class: 'btn small primary', href: g.link, target: '_blank', rel: 'noopener noreferrer' }, icon('download', 'sm'), tx('einst.gs_download'))) : null,
        g.zu_alt && g.erklaerung ? h('div', { class: 'hint' }, g.erklaerung) : null))(S.info.ghostscript || {}),
      h('div', { class: 'checks' }, lPdfa),
      cPdfa.disabled ? h('div', { class: 'hint' }, tx('einst.gs_zuerst')) : null,
      h('div', { class: 'form' }, h('div', { class: 'field full' }, h('label', {}, bsp(tx('einst.41'), tx('einst.41_lin'))), fGS)),
      h('div', { class: 'hint' }, tx('einst.42'))),
    h('div', { class: 'sect' }, h('h3', {}, icon('type', 'c-teal'), tx('einst.43')),
      h('div', { class: 'checks' }, lLern), lernBox,
      h('div', { class: 'hint' }, TYP_LERN_ERKLAERUNG())),
    h('div', { class: 'sect', id: 's-erkennung' }, h('h3', {}, icon('person', 'c-violet'), tx('einst.44')),
      h('div', { class: 'checks' }, lKorr, lVorb),
      h('div', { class: 'hint' }, tx('einst.45'),
        tx('einst.46'),
        tx('einst.47')),
      h('button', { class: 'btn small', style: 'margin-top:8px', onclick: () => { dlg.close(); openKorrErkennung(); } }, icon('person', 'sm c-violet'), tx('menue.korr_erkennung'))),
    h('div', { class: 'sect' }, h('h3', {}, icon('tag', 'c-orange'), tx('einst.tags_import')),
      h('div', { class: 'checks' }, lTag, lTagO),
      h('div', { class: 'hint' }, tx('einst.48'))),
    h('div', { class: 'sect' }, h('h3', {}, icon('inbox', 'c-green'), tx('begriff.posteingang')),
      h('div', { class: 'hint', style: 'margin:0 0 6px' }, tx('einst.49')),
      h('div', { class: 'checks' }, ...pqEls)),
    h('div', { class: 'sect' }, h('h3', {}, icon('broom', 'c-orange'), tx('einst.bilder_import')),
      h('div', { class: 'checks' }, lBSeite, lBVar),
      h('div', { class: 'field' }, h('label', {}, tx('einst.50')), fBpx),
      h('div', { class: 'hint' }, tx('einst.51')),
      h('button', { class: 'btn small', style: 'margin-top:8px', onclick: () => { dlg.close(); openAufraeumen(); } }, icon('broom', 'sm c-orange'), tx('einst.52'))),
    h('div', { class: 'sect' }, h('h3', {}, icon('bell', 'c-orange'), tx('einst.53')),
      h('div', { class: 'hint', style: 'margin:0 0 6px' }, faellInfo() ? tx('einst.faell_feld', { name: faellFeldName() })
        : tx('einst.54')),
      h('div', { class: 'field' }, h('label', {}, tx('einst.55')), fEr),
      h('div', { class: 'checks' }, lErS)),
    h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-teal'), tx('einst.56')),
      // 1.12.0 (Nutzer 25.12.2026): Das Feld wirkte wie eine Importquelle; ein gerade eingetragener Ordner geht mit ins Import-Fenster
      h('div', { class: 'note info' }, h('b', {}, tx('einst.nur_merkliste')), ' ', tx('einst.nur_merkliste_weg'),
        h('div', { class: 'knoepfe' }, h('button', { class: 'btn small', id: 's-ordner-import', onclick: () => {
          const alt = (e.quellabgleich_ordner || '').split(/\r?\n/).map(s => s.trim());
          const neu = fQu.value.split(/\r?\n/).map(s => s.trim()).find(s => s && !alt.includes(s)) || '';
          dlg.close(); openImport([], neu);
        } }, icon('import', 'sm c-green'), tx('einst.ordner_importieren')))),
      h('div', { class: 'field' }, h('label', {}, tx('einst.57')), fQu, h('div', { style: 'margin-top:6px' }, ordnerKnopf(fQu, { viele: true, titel: tx('einst.58'), neu: false }))),
      // 1.2.1 (Nutzer 06.12.2026): Eingangsordner = Neues; hier stehen nur die Ordner, aus denen der alte Bestand übernommen wurde
      h('div', { class: 'hint' }, tx('einst.59')),
      h('button', { class: 'btn small', style: 'margin-top:8px', title: tx('einst.60'), onclick: () => { dlg.close(); openQuellabgleich(); } }, icon('folder', 'sm c-teal'), tx('einst.61'))),
    h('div', { class: 'sect', id: 's-uebertragen' }, h('h3', {}, icon('refresh', 'c-teal'), tx('einst.62')),
      h('div', { class: 'hint', style: 'margin:0 0 6px' }, tx('einst.63'),
        tx('einst.64')),
      h('div', { class: 'checks' }, h('div', {},
        h('button', { class: 'btn small', id: 's-export', title: tx('einst.65'), onclick: einstellungenExportieren }, icon('external', 'sm c-teal'), tx('einst.exportieren')), ' ',
        h('button', { class: 'btn small', id: 's-import', title: tx('einst.66'), onclick: () => einstellungenImportieren(() => dlg.close()) }, icon('import', 'sm c-teal'), tx('einst.importieren')))),
      h('div', { class: 'hint' }, tx('einst.67'))),
    h('div', { class: 'sect' }, h('h3', {}, icon('theme', 'c-gold'), tx('einst.darstellung')),
      h('div', { class: 'form' }, h('div', { class: 'field' }, h('label', {}, tx('ansicht.erscheinungsbild')), fTheme), h('div', { class: 'field' }, h('label', {}, 'Browser'), fBr),
        h('div', { class: 'field' }, h('label', {}, tx('einstellungen.sprache')), fSprache, h('div', { class: 'hint' }, tx('einstellungen.sprache_hinweis')), hSprEntwurf),
        h('div', { class: 'field' }, h('label', {}, tx('einstellungen.zahlformat')), fFormat, h('div', { class: 'hint' }, tx('einstellungen.zahlformat_hinweis'))),
        h('div', { class: 'field' }, h('label', {}, tx('einstellungen.waehrung')), fWaehr, h('div', { class: 'hint' }, tx('einstellungen.waehrung_hinweis'))),
        h('div', { class: 'field full' }, h('label', {}, tx('einst.pfad_browser')), fBrP,
          h('div', { class: 'hint' }, tx('einst.68') + BROWSER_HIER + '.'))),
      h('div', { class: 'checks', style: 'margin-top:8px' }, lAuto, bsp(lTraySicht, null), lKopfS)),
    h('div', { class: 'sect', id: 's-scanner' }, h('h3', {}, icon('pages', 'c-blue'), tx('einst.scanner_titel')),
      h('div', { class: e.scan_aktiv ? 'note ok' : 'hint' }, e.scan_aktiv ? tx('einst.scan_ein', { adresse: e.scan_adresse || tx('einst.adresse_fehlt') }) : tx('einst.69')),
      h('button', { class: 'btn small', style: 'margin-top:8px', onclick: () => { dlg.close(); scanOeffnen('openScanSetup'); } }, icon('pages', 'sm c-blue'), tx('einst.scanner_einrichten'))),
    h('div', { class: 'sect', id: 's-handy' }, h('h3', {}, icon('cloud', 'c-teal'), tx('handy.einst_titel')),
      h('div', { class: 'checks' }, lHandy),
      h('div', { class: 'field' }, h('label', { for: 's-handymin' }, tx('handy.einst_minuten')), fHandyMin),
      h('div', { class: 'hint' }, tx('handy.einst_hinweis'))),
    h('div', { class: 'sect', id: 's-versionen-abschnitt' }, h('h3', {}, icon('undo', 'c-teal'), tx('einst.70')),
      h('div', { class: 'field' }, h('label', {}, tx('einst.71')), fVer),
      h('div', { class: 'hint' }, tx('einst.72'))));
  // 0.5.3: Reiter statt einer langen Liste (Rückmeldung 09.10.2026: „etwas unsortiert“)
  const teile = [...body.children];
  if (teile.length !== EINST_ORDNUNG.length) console.error(tx('einst.73'), teile.length);
  const panels = {}, knoepfe = {};
  for (const [id, titel, ic] of EINST_REITER) panels[id] = h('div', { class: 'einst-panel', id: 's-panel-' + id, role: 'tabpanel', hidden: true });
  for (const [reiter, idx] of EINST_ORDNUNG) if (teile[idx]) panels[reiter].append(teile[idx]);
  const zeigeReiter = id => {
    if (!panels[id]) id = 'allgemein';
    S.einstTab = id;
    for (const [k] of EINST_REITER) { panels[k].hidden = k !== id; knoepfe[k].classList.toggle('aktiv', k === id); knoepfe[k].setAttribute('aria-selected', k === id ? 'true' : 'false'); }
    const dc = body.closest('.dcontent'); if (dc) dc.scrollTop = 0;
  };
  const leiste = h('div', { class: 'einst-reiter', role: 'tablist' }, EINST_REITER.map(([id, titel, ic]) =>
    (knoepfe[id] = h('button', { class: 'einst-tab', type: 'button', role: 'tab', id: 's-tab-' + id, onclick: () => zeigeReiter(id) }, icon(ic, 'sm'), tx('einst.reiter.' + id)))));
  body.replaceChildren(leiste, ...EINST_REITER.map(([id]) => panels[id]));
  zeigeReiter((typeof tab === 'string' && tab) || S.einstTab || 'allgemein');   // Knöpfe übergeben das Klick-Ereignis – nur Text zählt
  const dlg = openDialog({ title: tx('tool.einstellungen'), icon: 'gear', color: 'slate', body, focus: false, cls: 'wide',
    footer: [h('button', { class: ((S.info.zusatz_veraltet || []).length ? 'btn primary' : 'btn'), style: 'margin-right:auto', title: tx('einst.74'), onclick: () => { dlg.close(); openSystemcheck(); } }, icon('info', (S.info.zusatz_veraltet || []).length ? '' : 'c-blue'), tx('einst.versionen_pruefen')),
      h('button', { class: 'btn', onclick: () => dlg.close() }, tx('einst.abbrechen')), h('button', { class: 'btn primary', onclick: save }, icon('save'), tx('einst.speichern'))] });
}

/* ── Einstellungen: Reiter (0.5.3) ─────────────────────────────────────────
   Reihenfolge der Abschnitte im Aufbau von openSettings (Index) → Reiter. Neue Abschnitte hier eintragen. */
const EINST_REITER = [['allgemein', 'Allgemein', 'gear'], ['import', 'Import', 'import'], ['erkennung', 'Erkennung', 'type'],
  ['sicherung', 'Sicherungskopie', 'cloud'], ['darstellung', 'Darstellung', 'theme']];
const EINST_ORDNUNG = [   // [Reiter, Index des Abschnitts im Aufbau]
  ['allgemein', 0], ['allgemein', 19], ['allgemein', 2], ['allgemein', 3], ['allgemein', 15],            // Archiv, Frühere Stände (19, seit 0.14.0; vorher 18), Programmstart, Updates, Übertragen
  ['import', 4], ['import', 17], ['import', 18], ['import', 14], ['import', 11], ['import', 12], ['import', 10], ['import', 5], ['import', 6], ['import', 7],   // Eingang, Scanner (17, seit 0.10.0), Handy-Übergabe (18, seit 1.11.0), bisherige Dokumente, Posteingang, Bilder, Tags, Texterkennung, Office, PDF/A (0.9.0)
  ['erkennung', 8], ['erkennung', 9], ['erkennung', 13],                              // Dokumenttyp, Korrespondent/Betrag, Fälligkeit
  ['sicherung', 1],
  ['darstellung', 16]];
/* Sicherung (0.5.3): nur noch hier – Stand in Kurzform und das Sicherungsfenster (einrichten, sichern, prüfen, wiederherstellen) */
function sicherungAbschnitt(schliessen) {
  const si = (S.info && S.info.sicherung) || {};
  const l = si.letzte || {};
  const wannText = (si.wann || []).map(w => (si.wann_text || {})[w] || w);
  const zeilen = si.eingerichtet ? [
    h('div', { class: 'as-zeile' }, h('b', {}, tx('sich.00')), si.ordner),
    h('div', { class: 'as-zeile' }, h('b', {}, tx('sich.01')), wannText.length ? wannText.join(' · ') : tx('sich.02')),
    h('div', { class: 'as-zeile' }, h('b', {}, tx('sich.03')), si.laeuft ? tx('sich.04') : l.zeit ? (fmtDT(l.zeit) + (l.ok === false ? tx('sich.05') + (l.text || '') : tx('sich.06'))) : (si.frueheres_ziel ? tx('sich.07') + fmtDT(si.frueheres_ziel.erfolg_zeit) + tx('sich.08') + si.frueheres_ziel.ordner + ')' : tx('sich.09'))),
  ] : [h('div', { class: 'note' }, tx('sich.10'))];
  return h('div', { class: 'sect', id: 's-sicherung' }, h('h3', {}, icon('cloud', 'c-green'), tx('begriff.sicherungskopie')),
    ...zeilen,
    h('button', { class: 'btn small', id: 's-sicherung-oeffnen', style: 'margin-top:8px', onclick: () => { schliessen(); openSicherung(); } }, icon('cloud', 'sm c-green'),
      si.eingerichtet ? tx('sich.11') : tx('sich.12')),
    h('div', { class: 'hint', style: 'margin-top:6px' }, tx('sich.13')));
}

/* ── Neue Version (0.5.0) ──────────────────────────────────────────────────
   Nur Hinweis: Babierlos installiert nie selbst. Quelle: Update-Ordner (ZIP) und/oder Versionsdatei der Website. */
function updateNeu(i) { const n = i && i.update && i.update.neu; return n && !n.ignoriert ? n : null; }
function updateMelden(i) {
  const n = updateNeu(i);
  if (!n || S.updGemeldet === n.version) return;
  S.updGemeldet = n.version;
  renderTools();
  updateBanner();
  toast(tx('ff4.neue_version', { v: n.version, a: i.update.aktuell }), 'ok', { label: tx('bq.46'), fn: () => openUpdate() }, 20000);
}
/* 0.10.21: Wichtiges Update (Versionsdatei „dringend“): Banner, nicht dauerhaft ausblendbar (nur bis zum nächsten Start) */
function updateBanner() {
  const box = document.querySelector('#updbanner');
  if (!box) return;
  const n = updateNeu(S.info);
  if (!n || !n.dringend || S.updBannerWeg) { box.replaceChildren(); return; }
  box.replaceChildren(h('div', { class: 'banner err updb', role: 'alert' },
    icon('download', 'sm c-bordeaux'), h('span', {}, h('b', {}, tx('upd2.00')), tx('upd2.wichtig_text', { version: n.version, aktuell: S.info.update.aktuell })),
    h('button', { class: 'btn small primary', onclick: () => openUpdate() }, icon('download', 'sm c-green'), tx('upd2.02')),
    h('button', { class: 'btn small', title: tx('upd2.03'), onclick: () => { S.updBannerWeg = true; updateBanner(); } }, tx('upd2.04'))));
}
/* 0.14.3 (Review C4, F4): Ein Zusatzprogramm (LibreOffice, Tesseract, Ghostscript) ist veraltet → ein ruhiger Hinweis mit
   dem Weg zur Systemprüfung. Dort stehen die Schritte; nach der Installation zeigt „Jetzt prüfen“ wieder Grün. */
function zusatzBanner() {
  const box = document.querySelector('#zusatzbanner');
  if (!box) return;
  const liste = (S.info && S.info.zusatz_veraltet) || [];
  if (!liste.length || S.zusatzWeg) { box.replaceChildren(); return; }
  const namen = liste.map(z => z.name + (z.version ? ' ' + z.version : '')).join(', ');
  box.replaceChildren(h('div', { class: 'banner updb', role: 'status' },
    icon('info', 'sm c-gold'), h('span', {}, h('b', {}, tx('upd2.05')), namen + (liste.length > 1 ? tx('upd2.06') : tx('upd2.07')) + tx('upd2.08')),
    h('button', { class: 'btn small primary', onclick: () => openSystemcheck() }, icon('gear', 'sm'), tx('upd2.09')),
    h('button', { class: 'btn small', title: tx('upd2.10'), onclick: () => { S.zusatzWeg = true; zusatzBanner(); } }, tx('upd2.11'))));
}
function updateStatus(i) {
  const n = updateNeu(i);
  if (!n) return null;
  return h('a', { id: 'upd-status', onclick: openUpdate, tabindex: 0, title: tx('upd2.12'), style: 'color:#7BD88F;font-weight:600',
    onkeydown: e => { if (e.key === 'Enter') openUpdate(); } }, tx('upd2.neu_klein', { version: n.version }));
}
function updateAenderungen(liste) {
  if (!liste || !liste.length) return h('div', { class: 'hint' }, tx('upd2.14'));
  return h('div', { class: 'upd-aend' }, liste.map(a => h('div', { style: 'margin:0 0 10px' },
    h('b', {}, tx('upd2.15') + a.version + (a.datum ? ' (' + a.datum + ')' : '')),
    h('ul', { style: 'margin:4px 0 0 18px;padding:0' }, a.punkte.map(p => h('li', { style: 'margin:2px 0' }, p))))));
}
async function openUpdate() {
  let u;
  try { u = await api('/api/update'); } catch (e) { fail(e); return; }
  const n = u.neu;
  if (!n) { toast(tx('upd2.keine', { aktuell: u.aktuell }), 'ok'); return; }
  const wo = n.quellen.map(q => q === 'ordner' ? tx('upd2.17') : tx('upd2.18')).join(tx('upd2.und'));
  const oeffne = was => async () => { try { const r = await post('/api/open-folder', { was }); toast(tx('upd2.19') + (r && r.ordner ? r.ordner : '') + tx('upd2.20'), 'ok', null, 8000); } catch (e) { fail(e); } };
  const prog = u.programm || S.info.programm || {};
  const istExe = prog.exe === true;
  /* 0.10.23: Schrittanleitung – je Schritt ein Kasten mit genau einem Knopf und dem Tipp, was danach kommt */
  const schritt = (nr, titel, text, knopf, danach) => h('div', { class: 'upd-schritt', style: 'display:flex;gap:10px;margin:8px 0;padding:8px 10px;border:1px solid var(--line,#ccc);border-radius:8px' },
    h('div', { style: 'font:700 18px/1.2 sans-serif;min-width:22px' }, String(nr)),
    h('div', { style: 'flex:1' }, h('b', {}, titel), h('div', { class: 'hint', style: 'margin:3px 0' }, text),
      knopf ? h('div', { style: 'margin:6px 0' }, knopf) : null,
      danach ? h('div', { class: 'hint', style: 'font-style:italic' }, tx('upd2.21') + danach) : null));
  const ordnerKnopf = (was, text) => h('button', { class: 'btn', onclick: oeffne(was) }, icon('folder', 'c-orange'), text);
  const schritte = [];
  if (prog.deb) {                      // 1.12.0: .deb-Fassung – neue Fassung als .deb, nie ZIP oder EXE
    const laden = n.download_deb
      ? h('a', { class: 'btn primary', href: n.download_deb, rel: 'noopener noreferrer', title: n.download_deb }, icon('download', 'c-green'), tx('upd2.deb_laden'))
      : (n.seite ? h('a', { class: 'btn primary', href: n.seite, target: '_blank', rel: 'noopener noreferrer', title: n.seite }, icon('external', 'c-blue'), tx('upd2.69')) : null);
    schritte.push(
      schritt(1, tx('upd2.53'), tx('upd2.deb_1'), laden, tx('upd2.deb_1d')),
      schritt(2, tx('upd2.deb_2t'), tx('upd2.deb_2'), ordnerKnopf('downloads', tx('upd2.59')), tx('upd2.deb_2d')),
      schritt(3, tx('upd2.61'), tx('upd2.deb_3'), null, tx('upd2.63') + n.version + tx('upd2.64')));
  } else if (istExe && n.download_exe) {
    const exeZip = /\.zip$/i.test(n.download_exe.split(/[?#]/)[0]);       // EXE liegt in einem ZIP (z. B. exe.zip)
    const dname = n.download_exe.split(/[?#]/)[0].split('/').pop();
    const nr = exeZip ? 1 : 0;
    schritte.push(
      schritt(1, tx('upd2.22'), tx('upd2.23') + dname + tx('upd2.24'),
        h('a', { class: 'btn primary', href: n.download_exe, rel: 'noopener noreferrer', title: n.download_exe }, icon('download', 'c-green'), exeZip ? tx('upd2.25') : tx('upd2.26')),
        exeZip ? tx('upd2.27') : tx('upd2.28')));
    if (exeZip) {
      schritte.push(
        schritt(2, tx('upd2.29'), tx('upd2.30') + n.version.replace(/\./g, '_') + '.exe).',
          ordnerKnopf('downloads', tx('upd2.31')), tx('upd2.32')));
    }
    schritte.push(
      schritt(2 + nr, exeZip ? tx('upd2.33') : tx('upd2.34'), (exeZip ? tx('upd2.35') : tx('upd2.36')) + (prog.ordner || '–') + tx('upd2.37') + (exeZip ? tx('upd2.38') : tx('upd2.39')) + tx('upd2.40'),
        h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap' }, ordnerKnopf('downloads', tx('upd2.41')), ordnerKnopf('programm', tx('upd2.42'))), tx('upd2.43') + (3 + nr) + tx('upd2.44')),
      schritt(3 + nr, tx('upd2.45'), tx('upd2.46') + n.version.replace(/\./g, '_') + '.exe). Die alte Version beendet sich dabei von selbst. Ihre Dokumente und Einstellungen bleiben erhalten.', null,
        tx('upd2.47') + n.version + tx('upd2.48')),
      schritt(4 + nr, tx('upd2.49'), tx('upd2.50') + (exeZip ? tx('upd2.51') : ''), null, tx('upd2.52')));
  } else if (!istExe && n.download_zip) {
    schritte.push(
      schritt(1, tx('upd2.53'), tx('upd2.54'),
        h('a', { class: 'btn primary', href: n.download_zip, rel: 'noopener noreferrer', title: n.download_zip }, icon('download', 'c-green'), tx('upd2.55')), tx('upd2.56')),
      schritt(2, tx('upd2.57'), tx('upd2.58'),
        ordnerKnopf('downloads', tx('upd2.59')), tx('upd2.60')),
      schritt(3, tx('upd2.61'), bsp(tx('upd2.62'), tx('upd2.62_lin')), null,
        tx('upd2.63') + n.version + tx('upd2.64')));
  } else {
    schritte.push(
      schritt(1, tx('upd2.65'), n.datei ? tx('upd2.66') : tx('upd2.67'),
        h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap' }, n.datei ? ordnerKnopf('update', tx('upd2.68')) : null,
          n.seite ? h('a', { class: 'btn', href: n.seite, target: '_blank', rel: 'noopener noreferrer', title: n.seite }, icon('external', 'c-blue'), tx('upd2.69')) : null),
        tx('upd2.70')));
  }
  const body = h('div', { id: 'upd-dlg' },
    n.dringend ? h('div', { class: 'note err' }, h('b', {}, tx('upd2.71')), tx('upd2.72')) : null,
    h('div', { class: 'note ok' }, h('b', {}, tx('upd2.version', { version: n.version })), tx('upd2.liegt', { wo, aktuell: u.aktuell })),
    h('h3', { style: 'margin:12px 0 6px' }, tx('upd2.75')),
    ...schritte,
    h('details', { style: 'margin-top:8px' }, h('summary', {}, tx('upd2.76')), updateAenderungen(n.aenderungen)),
    prog.deb ? null : h('details', { style: 'margin-top:6px' }, h('summary', {}, tx('upd2.77')),
      h('div', { class: 'hint' }, tx('upd2.78')),
      n.download_zip && istExe ? h('div', { style: 'margin-top:6px' }, h('a', { class: 'btn', href: n.download_zip, rel: 'noopener noreferrer' }, icon('download', 'c-blue'), tx('upd2.79'))) : null));
  const dlg = openDialog({ title: tx('upd2.80'), icon: 'download', color: 'green', body, focus: false,
    footer: [n.dringend ? null : h('button', { class: 'btn', id: 'upd-ignorieren', style: 'margin-right:auto', title: tx('upd2.81'),
      onclick: async () => { try { await post('/api/update/ignorieren', { version: n.version }); await refreshState(); renderTools(); dlg.close(); toast(tx('upd2.nicht_mehr', { version: n.version }), 'ok'); } catch (e) { fail(e); } } }, tx('upd2.83')),
      h('button', { class: 'btn primary', onclick: () => dlg.close() }, tx('upd2.84'))] });
}
/* Einstellungen → Updates (0.5.0) */
function updateAbschnitt(e) {
  const [cPr, lPr] = (() => { const i = h('input', { type: 'checkbox', id: 's-upd', checked: e.update_pruefen !== false }); return [i, h('label', {}, i, tx('upd.00'))]; })();
  const fOrd = h('input', { id: 's-upd-ordner', class: 'input', value: e.update_ordner || '', placeholder: bsp(tx('upd.01'), tx('upd.02')), autocomplete: 'off' });
  const [cWeb, lWeb] = (() => { const i = h('input', { type: 'checkbox', id: 's-upd-web', checked: e.update_web !== false }); return [i, h('label', {}, i, tx('upd.03'))]; })();
  const fUrl = h('input', { id: 's-upd-url', class: 'input', value: e.update_url || '', autocomplete: 'off' });
  const status = h('div', { id: 's-upd-status' });
  const zeigen = u => {
    if (!status.isConnected) return;
    const zeile = (titel, d) => h('div', { class: 'hint' }, h('b', {}, titel + ': '), (d && d.meldung) || tx('upd.04'));
    status.replaceChildren(
      u.neu ? h('div', { class: 'note ok' }, tx('upd.neu_a', { version: u.neu.version }) + (u.neu.ignoriert ? tx('upd.neu_b') : '') + '. ',
        h('button', { class: 'btn small', onclick: () => { status.closest('.overlay').querySelector('.x').click(); openUpdate(); } }, icon('download', 'sm c-green'), tx('upd.06')),
        u.neu.ignoriert ? [' ', h('button', { class: 'btn small', onclick: async () => { try { zeigen(await post('/api/update/ignorieren', { version: '' })); await refreshState(); } catch (er) { fail(er); } } }, tx('upd.07'))] : null)
        : h('div', { class: 'hint' }, tx('upd.installiert', { aktuell: u.aktuell })),
      zeile(tx('upd.09'), u.ordner), zeile(tx('upd.10'), u.web),
      h('div', { class: 'hint' }, tx('upd.11') + (u.geprueft ? fmtDT(u.geprueft) : tx('upd.12')) + ' ',
        h('button', { class: 'btn small', id: 's-upd-jetzt', onclick: async ev => { ev.target.disabled = true; try { zeigen(await post('/api/update/pruefen')); await refreshState(); } catch (er) { fail(er); } ev.target.disabled = false; } }, icon('refresh', 'sm c-teal'), tx('upd.13'))));
  };
  api('/api/update').then(zeigen).catch(() => {});
  const sect = h('div', { class: 'sect', id: 's-updates' }, h('h3', {}, icon('download', 'c-green'), tx('upd.14')),
    h('div', { class: 'checks' }, lPr),
    h('div', { class: 'field' }, h('label', {}, S.info.deb ? tx('upd.15_deb') : tx('upd.15')), ordnerZeile(fOrd, { titel: tx('upd.16'), neu: false })),
    h('div', { class: 'checks' }, lWeb),
    h('div', { class: 'field' }, h('label', {}, tx('upd.17')), fUrl),
    status,
    h('div', { class: 'hint' }, tx('upd.18'),
      h('a', { href: '/handbuch#updates', target: '_blank', rel: 'noopener' }, tx('upd.19'))));
  return { sect, werte: () => ({ update_pruefen: cPr.checked, update_ordner: fOrd.value, update_web: cWeb.checked, update_url: fUrl.value }) };
}

/* ── Mit Windows starten / Infobereich (0.4.0) ──────────────────────────────
   Wirkt sofort (Eintrag in der Windows-Registrierung), nicht erst mit „Speichern“. cAuto = Haken „Programm beenden,
   wenn das Fenster geschlossen wird“ im selben Dialog – wird mitgeführt, sonst schriebe „Speichern“ den alten Wert zurück. */
/* 0.5.3: Autostart-Eintrag in Klartext („EXE 0.5.2 – C:\…\babierlos_v0_5_2.exe“ statt der rohen Befehlszeile) */
function progText(d, roh) {
  if (!d || d.art === 'unbekannt') return roh || '–';
  return (d.art === 'EXE' ? tx('upd.20') : d.art === 'Paket' ? tx('upd.21_deb') : tx('upd.21')) + (d.version ? ' ' + d.version : '') + ' – ' + d.datei;
}
function bauHinweis(d) {
  if (d && d.vorlaeufig && !d.bauordner) return h('div', { class: 'note err', style: 'margin-top:6px' }, h('b', {}, tx('upd.22')),   // 0.14.5 (Review C3, F4)
    tx('upd.23'));
  if (!d || !d.bauordner) return null;
  return h('div', { class: 'note err', style: 'margin-top:6px' }, h('b', {}, tx('upd.24')),
    tx('upd.25'));
}
function autostartAbschnitt(cAuto) {
  const box = h('input', { type: 'checkbox', id: 's-autostart', disabled: true });
  const lbl = h('label', {}, box, bsp(tx('autostart.00'), tx('autostart.01')));
  const status = h('div', { id: 's-autostart-status' }, h('div', { class: 'hint' }, tx('autostart.02')));
  const zeigen = st => {
    if (!status.isConnected) return;
    box.checked = !!st.aktiv; box.disabled = !st.verfuegbar;
    if (st.geaendert && st.geaendert.autoexit === false) cAuto.checked = false;
    const teile = [];
    if (!st.verfuegbar) teile.push(h('div', { class: 'hint' }, st.grund || tx('autostart.03')));
    else if (!st.aktiv) teile.push(h('div', { class: 'hint' }, tx('autostart.04')));
    else {
      if (st.in_windows_aus) teile.push(h('div', { class: 'note' }, h('b', {}, tx('autostart.05')), tx('autostart.06')));
      if (st.ziel_fehlt) teile.push(h('div', { class: 'note err' }, h('b', {}, tx('autostart.07')), st.befehl + bsp(tx('autostart.08'), tx('autostart.08_lin'))));
      else if (!st.passt) teile.push(h('div', { class: 'note', id: 's-autostart-anders' },
        h('div', {}, h('b', {}, bsp(tx('autostart.09'), tx('autostart.09_lin')))),
        h('div', { class: 'as-zeile' }, h('b', {}, tx('autostart.10')), progText(st.eingetragen, st.befehl)),
        h('div', { class: 'as-zeile' }, h('b', {}, tx('autostart.11')), progText(st.laeuft, st.dieser)),
        // 0.14.8 (Windows-Test 17.11.2026): ohne Knopf (vorübergehender Ordner) auch kein Satz, der auf ihn verweist
        st.laeuft && st.laeuft.vorlaeufig ? null
          : h('div', { style: 'margin-top:6px' }, bsp(tx('autostart.12'), tx('autostart.12_lin'))),
        bauHinweis(st.laeuft),
        // 0.14.7 (Poka-Yoke, Windows-Test 16.11.2026): aus einem vorübergehenden Ordner nichts eintragen – kein Knopf, das Programm lehnt zusätzlich ab
        st.laeuft && st.laeuft.vorlaeufig ? null
          : h('div', { style: 'margin-top:6px' }, h('button', { class: 'btn small', id: 's-autostart-umstellen', onclick: () => setzen({ an: true }) }, icon('refresh', 'sm c-teal'), tx('autostart.13')))));
      else if (!st.in_windows_aus) teile.push(h('div', { class: 'note ok' }, bsp(tx('autostart.14'), tx('autostart.14_lin')),
        h('div', { class: 'as-zeile', style: 'margin-top:6px' }, h('b', {}, tx('autostart.15')), progText(st.eingetragen, st.befehl)), bauHinweis(st.eingetragen)));
      if (st.autoexit) teile.push(h('div', { class: 'note' }, bsp(tx('autostart.16'), tx('autostart.16_lin'))));
      if (st.sicherung_hinweis) teile.push(h('div', { class: 'note', id: 's-autostart-sicherung' }, h('b', {}, tx('autostart.17')), st.sicherung_hinweis, ' ',
        st.sicherung_hinweis.startsWith('Es ist keine') ? h('button', { class: 'btn small', onclick: () => { status.closest('.overlay').querySelector('.x').click(); openSicherung(); } }, icon('cloud', 'sm c-green'), tx('autostart.18'))
          : h('button', { class: 'btn small', id: 's-autostart-stuendlich', onclick: () => setzen({ sicherung_stuendlich: true }) }, icon('cloud', 'sm c-green'), tx('autostart.19'))));
    }
    if (st.umgestellt) teile.push(h('div', { class: 'hint' }, tx('autostart.umgestellt', { grund: st.umgestellt.grund, alt: st.umgestellt.alt })));
    if (st.nicht_umgestellt) teile.push(h('div', { class: 'note err', id: 's-autostart-vorlaeufig' }, tx('autostart.21') + st.nicht_umgestellt.grund));
    teile.push(h('div', { class: 'hint' }, bsp(tx('autostart.22'), tx('autostart.22_lin')),
      h('a', { href: '/handbuch#autostart', target: '_blank', rel: 'noopener' }, tx('autostart.23'))));
    status.replaceChildren(...teile);
  };
  const setzen = async body => {
    box.disabled = true;
    try {
      const st = await post('/api/autostart', body);
      zeigen(st);
      if ('an' in body) toast(body.an ? bsp(tx('autostart.24'), tx('autostart.24_lin')) + (st.geaendert.autoexit === false ? tx('autostart.25') : '') : bsp(tx('autostart.26'), tx('autostart.26_lin')), 'ok', null, 8000);
      else if (st.geaendert.sicherung_wann) toast(tx('autostart.27'), 'ok');
      await refreshState();
    } catch (e) { fail(e); api('/api/autostart').then(zeigen).catch(() => {}); }
  };
  box.addEventListener('change', () => setzen({ an: box.checked }));
  api('/api/autostart').then(zeigen).catch(() => { if (status.isConnected) status.replaceChildren(h('div', { class: 'hint' }, tx('autostart.28'))); });
  return h('div', { class: 'sect', id: 's-programmstart' }, h('h3', {}, icon('power', 'c-teal'), tx('autostart.29')), h('div', { class: 'checks' }, lbl), status);
}

/* ── Sicherung (0.2.27) ────────────────────────────────────────────────── */
const SI_WANN = [['immer', 'si2.wann_immer'], ['stuendlich', 'si2.wann_stuendlich'],
  ['start', 'si2.wann_start'], ['ende', 'si2.wann_ende']];
function siVor(sek) {
  if (sek === null || sek === undefined) return tx('si.04');
  if (sek < 90) return tx('si.05');
  if (sek < 5400) return tx('si2.vor_min', { n: Math.round(sek / 60) });
  if (sek < 172800) return tx('si2.vor_std', { n: Math.round(sek / 3600) });
  return tx('si2.vor_tagen', { n: Math.round(sek / 86400) });
}
const siBytes = n => (n === null || n === undefined ? '?' : n < 1048576 ? (n / 1024).toFixed(0) + ' KB' : n < 1073741824 ? (n / 1048576).toLocaleString(loc(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' MB' : gbText(n / 1073741824));
let siDlg = null;
/* 0.14.8 (Windows-Test D3, 17.11.2026): „1. Woher?“ zeigte immer das gespeicherte Ziel, die Zusammenfassung dagegen den Ordner
   aus dem Feld – Widerspruch im selben Fenster. Jetzt dieselbe Quelle wie Prüfung und Zurückspielen: Ergebnis der Prüfung
   (c.quelle, findet auch einen USB-Stick unter neuem Buchstaben), sonst der Ordner aus dem Feld, erst ohne Eingabe das gespeicherte. */
function siEffektiv(o) {
  const p = String(o || '').trim().replace(/^"+|"+$/g, '').replace(/[\\/]+$/, '');
  if (!p) return '';
  return /(^|[\\/])Babierlos-Sicherung$/i.test(p) ? p : p + '\\Babierlos-Sicherung';
}
function woherText(c, feld, gespeichert) {
  return (c && c.quelle) || siEffektiv(feld) || gespeichert || '–';
}
async function openSicherung() {
  if (!S.info || !S.info.konfiguriert) { toast(tx('si.16'), 'err'); return; }
  if (siDlg) return;
  const content = h('div');
  const footer = h('div', { style: 'display:contents' });
  let timer = null, closed = false, info = null, ansicht = 'haupt', zielMeldung = null, whOrdner = '', whArt = '', whCheck = null, whNr = 0, whLetzte = '';
  let ow = null;   // Ordnerauswahl (0.2.28): { zweck: 'ziel'|'wiederherstellen', d: Antwort von /api/ordner, fehler, laedt }
  const geoeffnet = Date.now();
  const stopTimer = () => { if (timer) { clearTimeout(timer); timer = null; } };
  const dlg = openDialog({ title: tx('si.17'), icon: 'cloud', color: 'green', cls: 'wide', body: content, focus: false, footer,
    onclose: () => { closed = true; stopTimer(); siDlg = null; if (info && info.letzte && info.letzte.zeit_ts) S.siGemeldet = info.letzte.zeit_ts; } });
  siDlg = dlg;
  const setFoot = (...k) => footer.replaceChildren(...k.filter(Boolean));
  const closeBtn = () => h('button', { class: 'btn', onclick: () => dlg.close() }, tx('si.18'));
  const e0 = (S.info && S.info.einstellungen) || {};
  const fOrdner = h('input', { class: 'input', value: e0.sicherung_ordner || '', placeholder: bsp(tx('si.19'), tx('si.20')), autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('si.21') });
  const wannAn = new Set(String(e0.sicherung_wann || '').split(',').map(x => x.trim()).filter(Boolean));
  const wannEls = SI_WANN.map(([k, txt]) => { const i = h('input', { type: 'checkbox', checked: wannAn.has(k), dataset: { w: k } }); return h('label', {}, i, tx(txt)); });
  const fAlt = h('input', { class: 'input', id: 'si-alt-tage', 'aria-label': tx('si.22'), type: 'number', min: 0, max: 3650, step: 1, value: e0.sicherung_alt_tage === undefined ? 30 : e0.sicherung_alt_tage, style: 'max-width:110px' });
  const wannWert = () => wannEls.map(l => l.firstChild).filter(i => i.checked).map(i => i.dataset.w).join(',');

  const speichern = async (still) => {
    const neu = { sicherung_ordner: fOrdner.value.trim(), sicherung_wann: wannWert(), sicherung_alt_tage: Number(fAlt.value) || 0 };
    await post('/api/settings', neu);
    await refreshState();
    if (!still) toast(tx('si.23'), 'ok');
  };
  const holen = async () => { info = await api('/api/sicherung'); return info; };
  const starte = async (art, extra = {}) => {
    try {
      // 0.10.32: Nur „Speichern und jetzt sichern“ speichert das Ziel. Prüfen und Zurückspielen lesen aus dem Ordner,
      // der im Feld steht, und lassen die gespeicherten Einstellungen unverändert.
      if (art === 'sichern') await speichern(true);
      const ziel = (art === 'pruefen' || art === 'wiederherstellen') ? { ordner: fOrdner.value.trim() } : {};
      const r = await post('/api/sicherung/start', { art, ...ziel, ...extra });
      if (!r.gestartet) toast(tx('si.24'), 'err');
    } catch (er) { return fail(er); }
    if (art === 'wiederherstellen') { whLetzte = whArt; whArt = ''; whCheck = null; whNr++; }
    ansicht = 'haupt'; stopTimer(); await new Promise(r => setTimeout(r, 200)); poll();
  };

  const ziel = async () => {
    const o = fOrdner.value.trim();
    if (!o) { zielMeldung = { ok: false, meldung: tx('si.25') }; return zeige(); }
    zielMeldung = { ok: true, meldung: tx('si.26'), laeuft: true }; zeige();
    try { zielMeldung = await post('/api/sicherung/ziel-pruefen', { ordner: o }); } catch (er) { zielMeldung = { ok: false, meldung: er.message }; }
    zeige();
  };
  // Ordnerauswahl (0.2.28): durch Laufwerke und Ordner klicken, neuen Ordner anlegen
  const owLaden = async (pfad) => {
    ow.laedt = true; ow.fehler = ''; zeige();
    try { ow.d = await api('/api/ordner?pfad=' + encodeURIComponent(pfad || '')); }
    catch (er) { ow.fehler = er.message; if (!ow.d) ow.d = { pfad: '', eltern: null, ordner: [], laufwerke: [], hinweis: '' }; }
    ow.laedt = false; zeige();
  };
  const ordnerWaehlen = (zweck, start) => { ow = { zweck, d: null, fehler: '', laedt: true }; ansicht = 'ordner'; owLaden(start); };
  const owNeu = async (name) => {
    if (!name.trim()) return toast(tx('si.27'), 'err');
    try {
      const r = await post('/api/ordner-anlegen', { pfad: ow.d.pfad, name });
      toast(r.neu ? tx('si.28') + r.pfad : tx('si.29') + r.pfad, 'ok');
      await owLaden(r.pfad);
    } catch (er) { ow.fehler = er.message; zeige(); }
  };
  const owUebernehmen = () => {
    const p = ow.d && ow.d.pfad;
    if (!p) return toast(tx('si.30'), 'err');
    const zweck = ow.zweck; ow = null; ansicht = zweck === 'wiederherstellen' ? 'wiederherstellen' : 'haupt';
    if (zweck === 'wiederherstellen') { whOrdner = p; zeige(); whPruefen(); }
    else { fOrdner.value = p; ziel(); }      // gleich prüfen, ob das Ziel taugt
  };
  const ordnerAnsicht = () => {
    const d = ow.d || { pfad: '', eltern: null, ordner: [], laufwerke: [] };
    const fPfad = h('input', { class: 'input', value: d.pfad, placeholder: d.pfad ? '' : bsp(tx('si.31'), tx('si.32')), autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('si.33') });
    fPfad.addEventListener('keydown', e => { if (e.key === 'Enter') owLaden(fPfad.value.trim()); });
    const fName = h('input', { class: 'input', placeholder: tx('si.34'), autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('si.35'), style: 'max-width:260px' });
    fName.addEventListener('keydown', e => { if (e.key === 'Enter') owNeu(fName.value); });
    const anLaufwerken = !d.pfad;
    const liste = anLaufwerken
      ? ((d.laufwerke || []).length ? (d.laufwerke || []).map(x => h('button', { class: 'orow', title: x.typ, onclick: () => owLaden(x.pfad) },
          icon(x.art === 'usb' ? 'save' : x.art === 'netz' ? 'cloud' : 'folder', 'sm c-' + (x.art === 'usb' ? 'orange' : x.art === 'netz' ? 'blue' : 'teal')),
          tx('si2.ziel_zeile', { pfad: x.pfad, name: x.name ? ' „' + x.name + '“' : '', art: x.art === 'usb' ? tx('si2.usb') : x.art === 'netz' ? tx('si2.netz') : tx('si2.platte'), frei: x.frei !== null && x.frei !== undefined ? tx('si2.frei', { b: siBytes(x.frei) }) : '' })))
        : [h('div', { class: 'hint' }, bsp(tx('si.37'), tx('si.38')))])
      : (d.ordner.length ? d.ordner.map(n => h('button', { class: 'orow', onclick: () => owLaden(d.pfad.replace(/[\\/]+$/, '') + (d.pfad.includes('\\') || /^[A-Za-z]:/.test(d.pfad) ? '\\' : '/') + n) }, icon('folder', 'sm c-orange'), n))
        : [h('div', { class: 'hint', style: 'padding:8px' }, tx('si.39'))]);
    const istWh = ow.zweck === 'wiederherstellen';
    fill(content,
      h('div', { class: 'note' }, istWh ? tx('si.40')
        : tx('si.41')),
      h('div', { style: 'display:flex;gap:6px;align-items:center' }, fPfad,
        h('button', { class: 'btn small', onclick: () => owLaden(fPfad.value.trim()) }, tx('si.42'))),
      h('div', { style: 'display:flex;gap:6px;flex-wrap:wrap;margin:8px 0' },
        h('button', { class: 'btn small', disabled: d.eltern === null || d.eltern === undefined, onclick: () => owLaden(d.eltern) }, tx('si.43')),
        S.info && d.pfad && (ow.d && ow.d.windows) ? h('button', { class: 'btn small', onclick: () => owLaden('') }, icon('folder', 'sm c-teal'), tx('si.44')) : null),
      ow.laedt ? h('div', { class: 'hint' }, tx('si.45')) : null,
      ow.fehler ? h('div', { class: 'note err' }, icon('warn', 'sm'), ' ', ow.fehler) : null,
      d.hinweis ? h('div', { class: 'hint' }, d.hinweis) : null,
      h('div', { class: 'olist', role: 'list' }, ...liste),
      d.gekuerzt ? h('div', { class: 'hint' }, tx('si.46')) : null,
      !anLaufwerken ? h('div', { class: 'sect', style: 'margin-top:12px' }, h('h3', {}, icon('plus', 'c-green'), tx('si.47')),
        h('div', { style: 'display:flex;gap:6px;flex-wrap:wrap;align-items:center' }, fName,
          h('button', { class: 'btn small', onclick: () => owNeu(fName.value) }, icon('plus', 'sm c-green'), tx('si.48'))),
        h('div', { class: 'hint' }, tx('si.49'))) : null,
      !anLaufwerken && !istWh ? h('div', { class: 'hint', style: 'margin-top:4px' }, tx('si.50') + (/[\\/]babierlos-sicherung[\\/]?$/i.test(d.pfad) ? d.pfad : d.pfad.replace(/[\\/]+$/, '') + (d.pfad.includes('/') && !d.pfad.includes('\\') ? '/' : '\\') + 'Babierlos-Sicherung')) : null);
    setFoot(h('button', { class: 'btn', onclick: () => { const z = ow.zweck; ow = null; ansicht = z === 'wiederherstellen' ? 'wiederherstellen' : 'haupt'; zeige(); } }, tx('si.52')),
      h('button', { class: 'btn primary', disabled: anLaufwerken || ow.laedt, onclick: owUebernehmen }, icon('check'), tx('kand.verwenden')));
  };

  const kopf = () => {
    const l = info.letzte || {}, st = info.status || {};
    const kids = [];
    if (!info.eingerichtet) kids.push(h('div', { class: 'note' }, tx('si.53')));
    else {
      const alter = info.erfolg_alter_s;
      const fz = info.frueheres_ziel;
      if (!l.erfolg_zeit && fz) {      // 0.10.32: anderes Ziel eingestellt – kein roter Alarm, sondern Klartext
        kids.push(h('div', { class: 'note' }, icon('info', 'sm'), ' ', tx('si.54'),
          h('div', { class: 'hint' }, tx('si2.zuletzt', { t: fmtDT(fz.erfolg_zeit), o: fz.ordner }))));
        return kids;
      }
      const ok = l.erfolg_zeit ? tx('si2.letzte_ok', { v: siVor(alter), t: fmtDT(l.erfolg_zeit) }) : tx('si.57');
      const veraltet = alter === null || alter === undefined || alter > 3 * 86400;
      kids.push(h('div', { class: veraltet ? 'note err' : 'note ok' }, icon(veraltet ? 'warn' : 'check', 'sm'), ' ', ok,
        l.text && l.zeit && l.erfolg_zeit !== l.zeit ? h('div', { class: 'hint' }, tx('si.58') + fmtDT(l.zeit) + '): ' + l.text) : (l.text ? h('div', { class: 'hint' }, l.text) : null)));
    }
    return kids;
  };

  const ergebnisBlock = () => {
    const st = info.status || {};
    if (st.state === 'leer' || st.state === 'laeuft' || !st.beendet || st.beendet * 1000 < geoeffnet - 600000) return null;
    const art = { sichern: tx('si.59'), pruefen: tx('si.60'), wiederherstellen: tx('si.61') }[st.art] || tx('si.62');
    const r = st.ergebnis;
    if (st.state === 'fehler' || st.state === 'angehalten' || st.state === 'abgebrochen') {
      const neuOption = st.fehler_art === 'ziel' && /früher gesichert/.test(st.meldung || '');
      return h('div', { class: 'note ' + (st.state === 'abgebrochen' ? '' : 'err') }, h('b', {}, art + (st.state === 'angehalten' ? tx('si.63') : st.state === 'abgebrochen' ? tx('si.64') : tx('si.65'))), ' ' + (st.state === 'abgebrochen' ? '' : st.meldung),
        st.fehler_art === 'bremse' ? h('div', { style: 'margin-top:6px' }, h('button', { class: 'btn small', onclick: () => starte('sichern', { erzwingen: true }) }, icon('save', 'sm c-bordeaux'), tx('si.66'))) : null,
        neuOption ? h('div', { style: 'margin-top:6px' }, h('button', { class: 'btn small', onclick: () => starte('sichern', { neu_anlegen: true }) }, icon('plus', 'sm c-green'), tx('si.67'))) : null);
    }
    if (!r) return null;
    if (st.art === 'sichern') {
      return h('div', { class: 'note ' + (r.fehler_anzahl || r.abgebrochen ? '' : 'ok') }, icon(r.fehler_anzahl ? 'warn' : 'check', 'sm'), ' ',
        h('b', {}, r.abgebrochen ? tx('si.68') : tx('si.69')),
        tx('si2.kopiert', { k: nfmt(r.kopiert), b: siBytes(r.kopiert_bytes), g: nfmt(r.gleich) }) + (r.entfernt ? tx('si2.entfernt', { n: nfmt(r.entfernt) }) : '') + tx('si2.dauer', { s: r.dauer }),
        r.gewechselt ? h('div', { class: 'hint' }, tx('si.73') + r.ziel) : null,
        r.waehrend_aenderung ? h('div', { class: 'hint' }, tx('si2.waehrend', { n: r.waehrend_aenderung })) : null,
        r.fehler_anzahl ? h('div', { style: 'margin-top:6px' }, h('b', {}, tx('si2.nicht_gesichert', { n: r.fehler_anzahl })),
          ...r.fehler.map(f => h('div', { class: 'hint' }, f.datei + ' – ' + f.fehler))) : null);
    }
    if (st.art === 'pruefen') {
      return h('div', { class: 'note ' + (r.gut ? 'ok' : 'err') }, icon(r.gut ? 'check' : 'warn', 'sm'), ' ',
        h('b', {}, r.gut ? tx('si.76') : tx('si.77')),
        tx('si2.geprueft', { ok: nfmt(r.ok), g: nfmt(r.geprueft), b: siBytes(r.bytes) }),
        r.nicht_gesichert ? h('div', { class: 'hint' }, tx('si2.noch_nicht', { n: nfmt(r.nicht_gesichert) })) : null,
        r.fehlend_anzahl ? h('div', { style: 'margin-top:6px' }, h('b', {}, tx('si2.fehlen', { n: r.fehlend_anzahl })), ...r.fehlend.map(f => h('div', { class: 'hint' }, f))) : null,
        r.defekt_anzahl ? h('div', { style: 'margin-top:6px' }, h('b', {}, tx('si2.defekt', { n: r.defekt_anzahl })), ...r.defekt.map(f => h('div', { class: 'hint' }, f.datei + ' – ' + f.grund))) : null,
        !r.gut ? h('div', { class: 'hint' }, tx('si.82')) : null);
    }
    if (st.art === 'wiederherstellen') {
      return h('div', { class: 'note ' + (r.gut ? 'ok' : 'err') }, icon(r.gut ? 'check' : 'warn', 'sm'), ' ',
        h('b', {}, r.gut ? tx('si.83') : tx('si.84')), tx('si2.zurueck', { ok: nfmt(r.ok), d: nfmt(r.dateien), o: r.ordner }),
        r.fehlend_anzahl ? h('div', { class: 'hint' }, tx('si2.fehlten', { n: r.fehlend_anzahl })) : null,
        r.defekt_anzahl ? h('div', { style: 'margin-top:6px' }, h('b', {}, tx('si2.defekt_nicht', { n: r.defekt_anzahl })), ...r.defekt.map(f => h('div', { class: 'hint' }, f.datei + ' – ' + f.grund))) : null,
        r.archiv_erkannt ? h('div', { style: 'margin-top:8px' }, h('button', { class: 'btn small primary', onclick: () => alsArchiv(r.ordner) }, icon('folder', 'sm'), tx('si.88'))) : null,
        h('div', { class: 'hint' }, whLetzte === 'rueck' ? tx('si.89')
          : tx('si.90')));
    }
    return null;
  };
  const alsArchiv = async (ordner) => {
    const ok = await confirmBox({ title: tx('si.91'), text: tx('si.92') + ordner + tx('si.93'), ok: tx('si.94'), icon: 'folder', color: 'orange' });
    if (!ok) return;
    const wechseln = async (aelterOk) => {
      await post('/api/settings', aelterOk ? { archiv_pfad: ordner, archiv_aelter_ok: true } : { archiv_pfad: ordner });
      await refreshState(); renderTools(); dlg.close(); clearFilters(); S.active = null; S.meta = null; renderDetail(); await reloadAll();
      toast(tx('si.95'), 'ok');
    };
    try { await wechseln(false); } catch (er) {
      if (!(await aelterBestaetigen(er))) { fail(er); return; }      // 0.14.5 (Review C2, F3)
      try { await wechseln(true); } catch (er2) { fail(er2); }
    }
  };

  const haupt = () => {
    const erklaer = h('div', { class: 'note', id: 'si-erklaerung' }, h('b', {}, tx('si.96')), tx('si.97'), h('b', {}, tx('si.98')), ' (' + ((S.info && S.info.archiv_pfad) || '–') + tx('si.99'), h('b', {}, tx('si.100')), tx('si.101'));
    const kids = [erklaer, ...kopf(), ergebnisBlock()];
    const zm = zielMeldung;
    kids.push(
      h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-orange'), tx('si.102')),
        h('div', { class: 'field' }, h('label', {}, tx('si.103')), fOrdner),
        h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;margin-top:8px' },
          h('button', { class: 'btn small', onclick: ziel }, icon('check', 'sm c-green'), tx('si.104')),
          h('button', { class: 'btn small', onclick: () => ordnerWaehlen('ziel', fOrdner.value.trim()) }, icon('folder', 'sm c-teal'), tx('si.105'))),
        zm ? h('div', { class: 'note ' + (zm.laeuft ? '' : zm.ok ? 'ok' : 'err'), style: 'margin-top:8px' }, icon(zm.ok ? 'check' : 'warn', 'sm'), ' ', zm.meldung,
          zm.warnung ? h('div', { class: 'hint' }, zm.warnung) : null, zm.ziel ? h('div', { class: 'hint' }, tx('si.106') + zm.ziel) : null) : null,
        h('div', { class: 'hint', style: 'margin-top:8px' }, tx('si.107')),
        h('div', { class: 'hint' }, bsp(tx('si.108'), tx('si.109'))),
        h('div', { class: 'hint' }, bsp(tx('si.110'), tx('si.110_lin')))),
      h('div', { class: 'sect' }, h('h3', {}, icon('refresh', 'c-teal'), tx('si.111')),
        h('div', { class: 'checks' }, ...wannEls),
        h('div', { class: 'hint' }, bsp(tx('si.112'), tx('si.112_lin'))),
        h('div', { class: 'field', style: 'margin-top:10px' }, h('label', { for: 'si-alt-tage' }, h('span', {}, tx('si.113'), h('b', { class: 'si-alt' }, '_alt'), tx('si.114'))),
          h('div', { style: 'display:flex;align-items:center;gap:8px' }, fAlt, h('span', { class: 'si-einheit' }, tx('si.115'))),
          h('div', { class: 'hint' }, h('b', {}, tx('si.116')), tx('si.117')),
          h('div', { class: 'hint' }, tx('si.118')),
          h('div', { class: 'hint' }, tx('si.119')))),
      h('div', { class: 'sect' }, h('h3', {}, icon('eye', 'c-blue'), tx('si.120')),
        h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap' },
          h('button', { class: 'btn small', disabled: !info.eingerichtet, onclick: () => starte('pruefen') }, icon('check', 'sm c-green'), tx('si.121')),
          h('button', { class: 'btn small', disabled: !info.eingerichtet, onclick: () => { ansicht = 'wiederherstellen'; whArt = ''; whCheck = null; whNr++; zeige(); } }, icon('restore', 'sm c-orange'), tx('si.122'))),
        h('div', { class: 'hint' }, h('b', {}, tx('si.123')), tx('si.124')),
        h('div', { class: 'hint' }, tx('si.125'))));
    content.replaceChildren(...kids.filter(Boolean));
    setFoot(closeBtn(), h('button', { class: 'btn', onclick: async () => { try { await speichern(false); await holen(); zeige(); } catch (er) { fail(er); } } }, icon('save'), tx('si.126')),
      h('button', { class: 'btn primary', onclick: () => starte('sichern') }, icon('cloud'), tx('si.127')));
  };

  /* 0.9.18: Wiederherstellen geführt – erst „Was ist passiert?“, dann Von/Nach mit Live-Prüfung und Zusammenfassung.
     Beide Wege schreiben in einen NEUEN oder leeren Ordner (das laufende Archiv wird nie überschrieben). */
  const whVorschlag = (art) => {
    const archiv = String((S.info && S.info.archiv_pfad) || '').replace(/[\\/]+$/, '');
    return archiv ? archiv + (art === 'rueck' ? '-neu' : '-wiederhergestellt') : '';
  };
  const whWaehlen = (art) => { whArt = art; whOrdner = whVorschlag(art); whCheck = null; zeige(); if (whOrdner) whPruefen(); };
  const whPruefen = async () => {
    const nr = ++whNr, o = String(whOrdner || '').trim();
    if (!o) { whCheck = { ok: false, meldung: tx('si.128') }; return zeige(); }
    whCheck = { ok: false, laeuft: true, meldung: tx('si.129') }; zeige();
    let r;
    try { r = await post('/api/sicherung/wh-ziel-pruefen', { ordner: o, quelle: fOrdner.value.trim() }); } catch (er) { r = { ok: false, meldung: er.message }; }
    if (nr !== whNr || ansicht !== 'wiederherstellen') return;
    whCheck = r; zeige();
  };
  const wiederherstellen = () => {
    if (!whArt) {
      const karte = (art, titel, text) => h('button', { class: 'orow', style: 'display:block;width:100%;text-align:left;padding:12px;margin-top:8px', onclick: () => whWaehlen(art) },
        h('b', {}, titel), h('div', { class: 'hint', style: 'white-space:normal' }, text));
      content.replaceChildren(
        h('div', { class: 'note' }, h('b', {}, tx('si.130')), tx('si.131')),
        h('div', { class: 'sect' }, h('h3', {}, icon('restore', 'c-orange'), tx('si.132')),
          karte('test', tx('si.133'),
            tx('si.134')),
          karte('rueck', tx('si.135'),
            tx('si.136'))));
      setFoot(h('button', { class: 'btn', onclick: () => { ansicht = 'haupt'; zeige(); } }, tx('si.137')), closeBtn());
      return;
    }
    const rueck = whArt === 'rueck';
    const fNeu = h('input', { class: 'input', value: whOrdner, placeholder: bsp(tx('si.138'), tx('si.139')), autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('si.140') });
    const c = whCheck;
    const start = h('button', { class: 'btn primary', disabled: !(c && c.ok && !c.laeuft), onclick: () => starte('wiederherstellen', { neuer_ordner: whOrdner.trim() }) }, icon('restore'), tx('si.141'));
    const status = h('div');
    const zeigeStatus = () => {
      status.replaceChildren(...[
        c ? h('div', { class: 'note ' + (c.laeuft ? '' : c.ok ? 'ok' : 'err'), style: 'margin-top:8px' }, icon(c.ok ? 'check' : 'warn', 'sm'), ' ', c.meldung) : h('div', { class: 'hint', style: 'margin-top:8px' }, tx('si.142')),
        c && c.ok && !c.laeuft ? h('div', { class: 'sect', style: 'margin-top:10px' }, h('h3', {}, icon('check', 'c-green'), tx('si.143')),
          h('div', {}, h('b', {}, tx('si.144')), c.quelle || ''),
          h('div', {}, h('b', {}, tx('si.145')), c.ziel || ''),
          h('div', {}, h('b', {}, tx('si.146')), tx('si2.umfang', { n: nfmt(c.dateien), b: siBytes(c.bytes), f: siBytes(c.frei) })),
          h('div', { class: 'hint' }, tx('si.148') + ((S.info && S.info.archiv_pfad) || '–') + tx('si.149')),
          h('div', { class: 'hint' }, rueck ? tx('si.150')
            : tx('si.151'))) : null].filter(Boolean));
    };
    fNeu.addEventListener('input', () => { whOrdner = fNeu.value; whCheck = null; whNr++; start.disabled = true; status.replaceChildren(h('div', { class: 'hint', style: 'margin-top:8px' }, tx('si.152'))); });
    fNeu.addEventListener('change', () => { whOrdner = fNeu.value; whPruefen(); });
    fNeu.addEventListener('keydown', e => { if (e.key === 'Enter') { whOrdner = fNeu.value; whPruefen(); } });
    zeigeStatus();
    content.replaceChildren(
      h('div', { class: 'note' }, h('b', {}, rueck ? tx('si.153') : tx('si.154')),
        rueck ? tx('si.155')
          : tx('si.156')),
      h('div', { class: 'sect' }, h('h3', {}, icon('cloud', 'c-blue'), tx('si.157')),
        h('div', {}, tx('si.158'), h('b', {}, woherText(c, fOrdner.value, info.ziel_effektiv)))),
      h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-orange'), tx('si.159')),
        h('div', { class: 'hint' }, tx('si.160')),
        h('div', { class: 'field', style: 'margin-top:6px' }, fNeu),
        h('div', { style: 'margin-top:6px' }, h('button', { class: 'btn primary small', onclick: () => { whOrdner = fNeu.value; ordnerWaehlen('wiederherstellen', whOrdner.trim()); } }, icon('folder', 'sm'), tx('si.161'))),
        status));
    setFoot(h('button', { class: 'btn', onclick: () => { whArt = ''; whCheck = null; whNr++; zeige(); } }, tx('si.162')), closeBtn(), start);
    setTimeout(() => { if (!whOrdner) fNeu.focus(); }, 50);
  };

  const laeuft = () => {
    const st = info.status;
    const pct = st.total ? Math.round(st.done / st.total * 100) : 0;
    const titel = { sichern: tx('si.163'), pruefen: tx('si.164'), wiederherstellen: tx('si.165') }[st.art] || tx('si.166');
    content.replaceChildren(h('div', { class: 'job' }, h('div', { class: 'jh' }, icon('cloud', 'c-green spin'), h('b', {}, titel)),
      h('div', { class: 'bar' }, h('i', { style: `width:${pct}%` })),
      h('div', { class: 'cur' }, (st.total ? tx('si2.von', { a: nfmt(st.done), b: nfmt(st.total) }) : '') + (st.aktuell ? (st.total ? ' · ' : '') + st.aktuell : ''))),
      h('div', { class: 'hint' }, tx('si.169')));
    setFoot(closeBtn(), h('button', { class: 'btn danger', onclick: async () => { try { await post('/api/sicherung/abbrechen'); } catch (er) { fail(er); } } }, icon('xcircle', 'sm'), tx('si.170')));
  };

  const zeige = () => {
    if (closed || !info) return;
    if (info.status.state === 'laeuft') return laeuft();
    if (ansicht === 'ordner' && ow) return ordnerAnsicht();
    if (ansicht === 'wiederherstellen') return wiederherstellen();
    haupt();
  };
  const poll = async () => {
    stopTimer();
    if (closed) return;
    try { await holen(); } catch (er) { return fail(er); }
    if (closed) return;
    const lief = info.status.state === 'laeuft';
    if (lief) { laeuft(); timer = setTimeout(poll, 700); }
    else { try { await refreshState(); } catch (er) { /* Anzeige bleibt */ } zeige(); }
  };
  poll();
}

/* ── Archiv aufräumen (Bilder) ─────────────────────────────────────────── */
let aufDlg = null;
function openAufraeumen() {
  if (!S.info || !S.info.konfiguriert) return;
  if (aufDlg) return;
  const content = h('div');
  const footer = h('div', { style: 'display:contents' });
  let timer = null, closed = false, first = true;
  const stopTimer = () => { if (timer) { clearTimeout(timer); timer = null; } };
  const dlg = openDialog({ title: tx('au.00'), icon: 'broom', color: 'orange', cls: 'wide', body: content, focus: false,
    footer: footer, onclose: () => { closed = true; stopTimer(); aufDlg = null; } });
  aufDlg = dlg;
  const setFoot = (...k) => footer.replaceChildren(...k);
  const closeBtn = () => h('button', { class: 'btn', onclick: () => dlg.close() }, tx('au.01'));

  const showIntro = () => {
    content.replaceChildren(
      h('div', { class: 'note ok' }, tx('au.02'),
        h('b', {}, tx('au.03')), tx('au.04')),
      h('div', { class: 'hint' }, tx('au.05') + (S.info.einstellungen.bilder_min_px ? S.info.einstellungen.bilder_min_px + tx('au.06') : tx('au2.aus')) + tx('au2.dauer_hinweis')));
    setFoot(closeBtn(), h('button', { class: 'btn primary', onclick: start }, icon('search'), tx('au.07')));
  };
  const start = async () => {
    try { await post('/api/aufraeumen/start'); } catch (e) { return fail(e); }
    first = false; await new Promise(r => setTimeout(r, 150)); poll();
  };
  const poll = async () => {
    stopTimer();
    if (closed) return;
    let c;
    try { c = await api('/api/aufraeumen'); } catch (e) { return fail(e); }
    if (closed) return;
    if (c.state === 'laeuft') {
      const pct = c.total ? Math.round(c.done / c.total * 100) : 0;
      content.replaceChildren(h('div', { class: 'job' }, h('div', { class: 'jh' }, icon('search', 'c-blue'), h('b', {}, tx('au.08'))),
        h('div', { class: 'bar' }, h('i', { style: `width:${pct}%` })), h('div', { class: 'cur' }, tx('au2.von', { a: c.done, b: c.total }) + (c.aktuell ? ' · ' + c.aktuell : ''))));
      setFoot(closeBtn());
      timer = setTimeout(poll, 700);
    } else if (c.state === 'fehler') {
      content.replaceChildren(h('div', { class: 'note err' }, tx('au.11') + c.meldung));
      setFoot(closeBtn(), h('button', { class: 'btn primary', onclick: start }, tx('au.12')));
    } else if (c.state === 'fertig' && c.ergebnis && !first) {
      showResult(c.ergebnis);
    } else showIntro();
    first = false;
  };

  const showResult = res => {
    if (!res.gruppen.length) {
      content.replaceChildren(h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', {}, tx('au2.nichts', { n: res.bilder }))));
      setFoot(h('button', { class: 'btn', onclick: start }, icon('refresh', 'sm c-teal'), tx('au.14')), h('button', { class: 'btn primary', onclick: () => dlg.close() }, tx('au.15')));
      return;
    }
    const boxes = [];   // {id, input}
    const counter = h('b', {}, '0');
    const upd = () => { const n = boxes.filter(b => b.input.checked).length; counter.textContent = n; btnGo.disabled = n === 0; btnGo.replaceChildren(icon('trash'), tx('au2.n_papierkorb', { n })); };
    const thumb = d => h('img', { class: 'athumb', src: `/doc/${d.id}/thumb`, loading: 'lazy', alt: '', title: d.name + ' · ' + d.w + '×' + d.h + ' px' });
    const row = (d, checked, sel) => {
      const inp = h('input', { type: 'checkbox', checked, onchange: upd });
      boxes.push({ id: d.id, input: inp, art: sel });
      return h('label', { class: 'arow' }, inp, thumb(d), h('span', { class: 'at' }, h('b', {}, d.titel), h('span', { class: 'hint' }, `${d.name} · ${d.w}×${d.h} px` + (d.datum ? ' · ' + d.datum : ''))));
    };
    const groups = res.gruppen.map(g => {
      const mine = [];
      const all = h('button', { class: 'btn small', onclick: () => { mine.forEach(i => i.checked = true); upd(); } }, tx('au.20'));
      const none = h('button', { class: 'btn small', onclick: () => { mine.forEach(i => i.checked = false); upd(); } }, tx('au.21'));
      const n = g.eintraege.reduce((a, c) => a + c.entfernen.length, 0);
      const items = g.eintraege.map(c => {
        const rows = c.entfernen.map(d => { const r = row(d, g.vorgewaehlt, g.art); mine.push(boxes[boxes.length - 1].input); return r; });
        return h('div', { class: 'acluster' },
          c.behalten ? h('div', { class: 'akeep' }, icon('check', 'sm c-green'), h('span', {}, tx('au.22')), thumb(c.behalten), h('b', {}, c.behalten.titel), h('span', { class: 'hint' }, tx('au2.behalten_px', { w: c.behalten.w, h: c.behalten.h }))) : null,
          ...rows);
      });
      return h('div', { class: 'sect' }, h('h3', {}, icon('broom', 'c-orange'), `${g.titel} (${n})`, h('span', { style: 'margin-left:auto;display:flex;gap:6px' }, all, none)),
        h('div', { class: 'hint', style: 'margin:-2px 0 6px' }, g.text), ...items);
    });
    const btnGo = h('button', { class: 'btn danger', onclick: async () => {
      const ids = boxes.filter(b => b.input.checked).map(b => b.id);
      if (!ids.length) return;
      const ok = await confirmBox({ title: tx('au.25'), text: tx('au2.confirm', { n: ids.length }), ok: tx('au.27'), danger: true, icon: 'trash', color: 'bordeaux' });
      if (!ok) return;
      try {
        const r = await post('/api/bulk', { ids, aktion: 'papierkorb' });
        toast(tx('au2.toast', { n: r.geaendert }), 'ok');
        S.active = S.active && ids.includes(S.active) ? null : S.active;
        await reloadAll();
        await start();
      } catch (e) { fail(e); }
    } });
    content.replaceChildren(
      h('div', { class: 'note' }, tx('au2.note', { b: res.bilder, k: res.kandidaten, w: txn('au2.kandidat', res.kandidaten) })),
      ...groups);
    setFoot(h('span', { class: 'hint', style: 'margin-right:auto' }, tx('au.30'), counter), closeBtn(), btnGo);
    upd();
  };
  poll();
}

/* ── Gelöschte Originale suchen (Funktion openQuellabgleich, bis 1.2.0 „Abgleich“ genannt) ───────── */
let quDlg = null;
async function openQuellabgleich() {
  if (!S.info || !S.info.konfiguriert) return;
  if (quDlg) return;
  try { await refreshState(); } catch (e) { /* gespeicherte Liste dann aus dem letzten Stand */ }
  if (quDlg) return;
  const content = h('div');
  const footer = h('div', { style: 'display:contents' });
  let timer = null, closed = false, first = true;
  const stopTimer = () => { if (timer) { clearTimeout(timer); timer = null; } };
  const dlg = openDialog({ title: tx('qa.00'), icon: 'folder', color: 'teal', cls: 'wide xwide', body: content, focus: false,
    footer: footer, onclose: () => { closed = true; stopTimer(); quDlg = null; } });
  quDlg = dlg;
  const setFoot = (...k) => footer.replaceChildren(...k);
  const closeBtn = () => h('button', { class: 'btn', onclick: () => dlg.close() }, tx('qa.02'));
  const ein = (S.info && S.info.einstellungen) || {};
  const pathInp = h('textarea', { class: 'input', rows: 4, placeholder: bsp(tx('qa.03'), tx('qa.04')), spellcheck: 'false', 'aria-label': tx('qa.05') }, ein.quellabgleich_ordner || '');
  const alleCb = h('input', { type: 'checkbox', checked: ein.quellabgleich_alle !== false });

  const showIntro = () => {
    content.replaceChildren(
      h('div', { class: 'note ok' }, tx('qa.06'),
        h('b', {}, tx('qa.07')), tx('qa.08')),
      h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-teal'), tx('qa.09')),
        h('div', { class: 'field' }, pathInp, h('div', { style: 'margin-top:6px' }, ordnerKnopf(pathInp, { viele: true, titel: tx('qa.10'), neu: false }))),
        h('div', { class: 'hint' }, tx('qa.11')),
        h('div', { class: 'checks', style: 'margin-top:6px' }, h('label', {}, alleCb, tx('qa.12'))),
        h('div', { class: 'hint', style: 'margin-top:6px' }, tx('qa.13')),
        h('div', { class: 'hint' }, tx('qa.14'))));
    setFoot(closeBtn(), h('button', { class: 'btn primary', onclick: start }, icon('search'), tx('qa.15')));
    setTimeout(() => pathInp.focus(), 50);
  };
  const start = async () => {
    try { await post('/api/quellabgleich/start', { ordner: pathInp.value, alle: alleCb.checked }); } catch (e) { return fail(e); }
    if (S.info && S.info.einstellungen) { S.info.einstellungen.quellabgleich_ordner = pathInp.value; S.info.einstellungen.quellabgleich_alle = alleCb.checked; }
    first = false; await new Promise(r => setTimeout(r, 150)); poll();
  };
  const poll = async () => {
    stopTimer();
    if (closed) return;
    let c;
    try { c = await api('/api/quellabgleich'); } catch (e) { return fail(e); }
    if (closed) return;
    if (c.state === 'laeuft') {
      const pct = c.total ? Math.round(c.done / c.total * 100) : 0;
      content.replaceChildren(h('div', { class: 'job' }, h('div', { class: 'jh' }, icon('search', 'c-blue'), h('b', {}, tx('qa.16'))),
        h('div', { class: 'bar' }, h('i', { style: `width:${pct}%` })), h('div', { class: 'cur' }, (c.total ? tx('au2.von', { a: c.done, b: c.total }) : '') + (c.aktuell ? (c.total ? ' · ' : '') + c.aktuell : ''))));
      setFoot(closeBtn());
      timer = setTimeout(poll, 600);
    } else if (c.state === 'fehler') {
      content.replaceChildren(h('div', { class: 'note err' }, c.meldung));
      setFoot(closeBtn(), h('button', { class: 'btn primary', onclick: () => { showIntro(); } }, tx('qa.19')));
    } else if (c.state === 'fertig' && c.ergebnis && !first) {
      showResult(c.ergebnis);
    } else showIntro();
    first = false;
  };

  const showResult = res => {
    const ord = (res.je_ordner || []).map(o => tx('qa2.ordner', { o: o.ordner, n: o.dateien })).join(' · ');
    const kopf = h('div', { class: 'hint', style: 'margin-bottom:8px' },
      tx('qa2.quelle', { o: ord, g: res.geprueft, ok: res.ok }) +
      (res.ohne_pfad ? tx('qa2.ohne_pfad', { n: res.ohne_pfad }) : '') +
      (res.andere_quelle ? tx('qa2.andere', { n: res.andere_quelle }) : '') +
      (res.nicht_pruefbar ? tx('qa2.mail', { n: res.nicht_pruefbar }) : ''));
    const warn = res.warnung ? h('div', { class: 'note err' }, icon('info', 'sm c-bordeaux'), ' ', res.warnung) : null;
    if (!res.gruppen.length) {
      content.replaceChildren(...[warn, kopf, h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', {}, tx('qa.25')))].filter(Boolean));
      setFoot(h('button', { class: 'btn', onclick: showIntro }, tx('qa.26')), h('button', { class: 'btn', onclick: start }, icon('refresh', 'sm c-teal'), tx('qa.27')), h('button', { class: 'btn primary', onclick: () => dlg.close() }, tx('qa.28')));
      return;
    }
    const boxes = [];
    const counter = h('b', {}, '0');
    const upd = () => { const n = boxes.filter(b => b.input.checked).length; counter.textContent = n; btnGo.disabled = n === 0; btnGo.replaceChildren(icon('trash'), tx('au2.n_papierkorb', { n })); };
    // Vorschau rechts
    const pvHead = h('div', { class: 'qa-pvhead' });
    const pvFrame = h('div', { class: 'qa-pvframe' }, h('div', { class: 'empty' }, icon('doc', 'big c-blue'), h('div', {}, tx('qa.30'))));
    const preview = h('div', { class: 'qa-preview', 'aria-label': tx('qa.31') }, pvHead, pvFrame);
    let current = null;
    const show = (d, rowEl) => {
      if (current) current.classList.remove('sel');
      current = rowEl; rowEl.classList.add('sel');
      pvHead.replaceChildren(h('b', {}, d.titel), h('span', { class: 'hint' }, (d.namen || []).join(', ') + (d.datum ? ' · ' + d.datum : '')),
        (d.pfade || []).length ? h('span', { class: 'hint' }, tx('qa.32') + d.pfade.join(' · ')) : h('span', { class: 'hint' }, tx('qa.33')));
      pvFrame.replaceChildren(h('iframe', { class: 'viewer', title: tx('qa.34'), src: `/doc/${d.id}/pdf#navpanes=0&view=FitH` }));
    };
    let firstEntry = null;
    const groups = res.gruppen.map(g => {
      const mine = [];
      const all = h('button', { class: 'btn small', onclick: () => { mine.forEach(i => i.checked = true); upd(); } }, tx('qa.36'));
      const none = h('button', { class: 'btn small', onclick: () => { mine.forEach(i => i.checked = false); upd(); } }, tx('qa.37'));
      const rows = g.eintraege.map(d => {
        const inp = h('input', { type: 'checkbox', onchange: upd, 'aria-label': tx('qa.38') + d.titel, onclick: ev => ev.stopPropagation() });
        boxes.push({ id: d.id, input: inp }); mine.push(inp);
        const nm = (d.namen || []).join(', ');
        const pf = (d.pfade || []).join(' · ');
        const row = h('div', { class: 'arow qa-row', tabindex: 0, title: tx('qa.39'),
          onkeydown: ev => { if (ev.key === 'Enter') show(d, row); else if (ev.key === ' ') { ev.preventDefault(); inp.checked = !inp.checked; upd(); } } },
          h('label', { class: 'qa-cb', onclick: ev => ev.stopPropagation() }, inp),
          h('img', { class: 'qthumb', src: `/doc/${d.id}/thumb`, loading: 'lazy', alt: '' }),
          h('span', { class: 'at' }, h('b', {}, d.titel), h('span', { class: 'hint' }, nm + (d.datum ? ' · ' + d.datum : '')), pf ? h('span', { class: 'hint', title: pf }, pf) : null));
        row.addEventListener('click', () => show(d, row));
        if (!firstEntry) firstEntry = [d, row];
        return row;
      });
      return h('div', { class: 'sect' }, h('h3', {}, icon('folder', 'c-teal'), `${g.titel} (${g.eintraege.length})`, h('span', { style: 'margin-left:auto;display:flex;gap:6px' }, all, none)),
        h('div', { class: 'hint', style: 'margin:-2px 0 6px' }, g.text), h('div', { class: 'acluster' }, ...rows));
    });
    const btnGo = h('button', { class: 'btn danger', onclick: async () => {
      const ids = boxes.filter(b => b.input.checked).map(b => b.id);
      if (!ids.length) return;
      const ok = await confirmBox({ title: tx('qa.42'), text: tx('au2.confirm', { n: ids.length }), ok: tx('qa.44'), danger: true, icon: 'trash', color: 'bordeaux' });
      if (!ok) return;
      try {
        const r = await post('/api/bulk', { ids, aktion: 'papierkorb' });
        toast(tx('au2.toast', { n: r.geaendert }), 'ok');
        S.active = S.active && ids.includes(S.active) ? null : S.active;
        await reloadAll();
        await start();
      } catch (e) { fail(e); }
    } });
    const liste = h('div', { class: 'qa-list' }, ...[warn, kopf,
      h('div', { class: 'note' }, tx('qa2.note', { k: res.kandidaten, w: txn('au2.kandidat', res.kandidaten) })),
      ...groups].filter(Boolean));
    content.replaceChildren(h('div', { class: 'qa-split' }, liste, preview));
    setFoot(h('span', { class: 'hint', style: 'margin-right:auto' }, tx('qa.47'), counter), h('button', { class: 'btn', onclick: showIntro }, tx('qa.48')), closeBtn(), btnGo);
    upd();
    if (firstEntry) show(...firstEntry);
  };
  poll();
}

/* ── Regeln ────────────────────────────────────────────────────────────── */
const rxKurz = () => tx('rg2.rx_kurz');
/* ── Archiv prüfen und reparieren (0.2.42) ─────────────────────────────── */
/* Bis 0.2.41 löschte eine Änderung nur der Groß-/Kleinschreibung (z. B. Korrespondent „Amazon“ → „AMAZON“) unter Windows
   die Metadaten-Datei eines Dokuments. Das Fenster findet solche Dokumente und stellt die Datei aus dem Suchindex wieder her. */
const REP_AUS = { get Suchindex() { return tx('rest.rep_index'); }, get PDF() { return tx('rest.rep_pdf'); } };
/* ── Belege prüfen (1.8.0): Prüfsummen der PDF und der Originale, nur lesend ───────────────────────────── */
function belegeAbschnitt() {
  const BEFUNDE = ['abweichend', 'fehlt', 'nicht_lesbar', 'original_abweichend', 'original_fehlt', 'json_unlesbar', 'ohne_summe'];
  const stand = h('div', { id: 'bel-stand', class: 'hint' });
  const erg = h('div', { id: 'bel-ergebnis' });
  const knopf = h('button', { class: 'btn', id: 'bel-start' }, icon('check'), tx('bel.knopf'));
  const nachtrag = h('button', { class: 'btn', id: 'bel-nachtrag', style: 'display:none' }, tx('bel.knopf_nachtrag'));
  const stopp = h('button', { class: 'btn', id: 'bel-stopp', style: 'display:none' }, tx('bel.abbrechen'));
  let timer = null;
  const zeige = (d) => {
    const lauf = d.state === 'laeuft';
    knopf.disabled = lauf; nachtrag.disabled = lauf; stopp.style.display = lauf ? '' : 'none';
    if (lauf) { stand.textContent = tx('bel.laeuft', { done: d.done, total: d.total }); return; }
    if (d.state === 'fehler') { stand.textContent = ''; erg.replaceChildren(h('div', { class: 'note err' }, d.meldung)); return; }
    if (d.state !== 'fertig' || !d.ergebnis) return;
    const r = d.ergebnis, z = r.anzahl;
    stand.textContent = r.abgebrochen ? tx('bel.abgebrochen', { geprueft: r.geprueft }) : tx('bel.fertig', { geprueft: r.geprueft, ok: r.ok });
    const teile = [];
    if (r.nachgetragen) teile.push(h('div', { class: 'note ok', id: 'bel-nachgetragen' }, tx('bel.nachgetragen', { n: r.nachgetragen })));
    const auffaellig = BEFUNDE.filter(k => z[k] > 0);
    if (!auffaellig.length && !r.abgebrochen) teile.push(h('div', { class: 'note ok', id: 'bel-ok' }, tx('bel.alles_ok')));
    for (const k of auffaellig) {
      const liste = r.listen[k] || [];
      teile.push(h('h3', {}, tx('bel.' + k, { n: z[k] })));
      if (k === 'abweichend') teile.push(h('div', { class: 'hint' }, tx('bel.hinweis_abw')));
      teile.push(h('div', { class: 'tqscroll' }, h('table', { class: 'imptab', id: 'bel-tab-' + k }, h('tbody', {},
        liste.map(x => h('tr', {}, h('td', {}, x.titel || x.id), h('td', { class: 'tqorig' }, k === 'abweichend' ? '' : (x.info || '')))),
        z[k] > liste.length ? h('tr', {}, h('td', { colspan: 2 }, tx('bel.mehr', { n: z[k] - liste.length }))) : null))));
    }
    nachtrag.style.display = z.ohne_summe > 0 ? '' : 'none';
    erg.replaceChildren(...teile);
  };
  const abfragen = async () => {
    try {
      const d = await api('/api/archiv/belege-pruefen');
      zeige(d);
      if (d.state === 'laeuft') timer = setTimeout(abfragen, 500); else timer = null;
    } catch (e) { timer = null; erg.replaceChildren(h('div', { class: 'note err' }, e.message)); }
  };
  const starten = async (nachtragen) => {
    try { await post('/api/archiv/belege-pruefen/start', { nachtragen: nachtragen === true }); } catch (e) { fail(e); return; }
    if (timer) clearTimeout(timer);
    abfragen();
  };
  knopf.onclick = () => starten(false);
  nachtrag.onclick = () => starten(true);
  stopp.onclick = async () => { try { await post('/api/archiv/belege-pruefen/abbrechen', {}); } catch (e) { fail(e); } };
  return h('div', { id: 'bel-abschnitt', style: 'margin-top:14px' }, h('h3', {}, tx('bel.titel')),
    h('div', { class: 'note ok' }, tx('bel.erkl')), h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;margin:8px 0' }, knopf, nachtrag, stopp), stand, erg);
}

async function openReparatur() {
  const body = h('div', {}, h('div', { class: 'hint' }, tx('rp.00')));
  const knopf = h('button', { class: 'btn primary', id: 'rep-start', disabled: true }, icon('check'), tx('rp.01'));
  const dlg = openDialog({ title: tx('rp.02'), icon: 'check', color: 'green', cls: 'wide', body, focus: false,
    footer: [h('a', { class: 'btn', href: '/handbuch#reparatur', target: '_blank', rel: 'noopener', style: 'margin-right:auto' }, icon('book', 'c-blue'), tx('rp.03')),
      h('button', { class: 'btn', onclick: () => dlg.close() }, tx('rp.04')), knopf] });
  const erkl = h('div', { class: 'note ok' }, tx('rp.05'), h('b', {}, tx('rp.06')), tx('rp.07'),
    tx('rp.08'),
    tx('rp.09'),
    tx('rp.10'));
  const zeigen = (liste, fertig) => {
    const tab = h('table', { class: 'imptab', id: 'rep-tab' }, h('thead', {}, h('tr', {}, h('th', {}, tx('rp.11')), h('th', {}, tx('rp.12')), h('th', {}, fertig ? tx('rp.13') : tx('rp.14')))),
      h('tbody', {}, liste.map(d => h('tr', {},
        h('td', {}, fertig && d.ok ? docLink(d) : (d.titel || d.id)),
        h('td', {}, REP_AUS[d.aus] || d.aus),
        h('td', { class: 'tqorig', title: fertig ? (d.fehler || '') : d.pdf }, fertig ? (d.ok ? tx('rp.15') : tx('rp.16') + (d.fehler || '')) : d.pdf)))));
    return h('div', { class: 'tqscroll' }, tab);
  };
  let r;
  try { r = await api('/api/archiv/pruefen'); } catch (e) { body.replaceChildren(h('div', { class: 'note err' }, e.message)); return; }
  const frueher = (r.wiederhergestellt || []).length ? h('div', { class: 'note', id: 'rep-frueher' }, h('b', {}, tx('rp2.frueher', { n: r.wiederhergestellt.length })),
    ' – ' + r.wiederhergestellt.map(d => d.titel || d.id).join(', ') + tx('rp2.frueher_bitte')) : null;
  // 0.2.43: Dateinamen, die nur in der Groß-/Kleinschreibung vom Korrespondenten/Typ abweichen (z. B. „…_AMAZON_…pdf“ bei „amazon“)
  const namenErkl = tx('rp.18');
  const zeigeNamen = (liste, fertig) => h('div', { class: 'tqscroll' }, h('table', { class: 'imptab', id: 'rep-namen' },
    h('thead', {}, h('tr', {}, h('th', {}, tx('rp.19')), h('th', {}, tx('rp.20')), h('th', {}, fertig ? tx('rp.21') : tx('rp.22')))),
    h('tbody', {}, liste.map(d => h('tr', {}, h('td', {}, d.titel || d.id), h('td', { class: 'tqorig' }, d.vorher.join(', ')),
      h('td', { class: 'tqorig' }, fertig ? (d.ok ? '✓ ' + d.nachher.join(', ') : tx('rp.23') + (d.fehler || '')) : d.nachher.join(', ')))))));
  const frueherNamen = (r.angeglichen || []).length ? h('div', { class: 'note', id: 'rep-angeglichen' }, h('b', {}, tx('rp2.angeglichen', { n: r.angeglichen.length })),
    ' – ' + r.angeglichen.map(d => d.titel || d.id).join(', ') + '. ' + namenErkl) : null;
  const namen = r.namen || [];
  if (!r.fehlend.length && !namen.length) {
    fill(body, erkl, frueher, frueherNamen, h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', { id: 'rep-ok' }, tx('rp.25'))), belegeAbschnitt());
    return;
  }
  fill(body, erkl, frueher, frueherNamen,
    r.fehlend.length ? [h('h3', {}, tx('rp2.fehlt', { n: r.fehlend.length })), zeigen(r.fehlend, false),
      h('div', { class: 'hint' }, tx('rp.27'))] : null,
    namen.length ? [h('h3', {}, tx('rp2.namen', { n: namen.length })), h('div', { class: 'hint' }, namenErkl), zeigeNamen(namen, false)] : null,
    belegeAbschnitt());
  knopf.disabled = false;
  knopf.lastChild.textContent = r.fehlend.length ? tx('rp2.knopf_wh', { n: r.fehlend.length }) + (namen.length ? tx('rp.30') : '') : tx('rp2.knopf_namen', { n: namen.length });
  knopf.onclick = async () => {
    knopf.disabled = true;
    try {
      const e = await post('/api/archiv/reparieren', {});
      const ok = e.ergebnis.filter(d => d.ok).length;
      const nOk = (e.namen || []).filter(d => d.ok).length;
      fill(body,
        e.ergebnis.length ? [h('div', { class: ok === e.ergebnis.length ? 'note ok' : 'note err', id: 'rep-ergebnis' }, tx('rp2.ergebnis', { ok, n: e.ergebnis.length })), zeigen(e.ergebnis, true)] : null,
        (e.namen || []).length ? [h('div', { class: nOk === e.namen.length ? 'note ok' : 'note err', id: 'rep-namen-ergebnis' }, tx('rp2.namen_erg', { ok: nOk, n: e.namen.length })), zeigeNamen(e.namen, true)] : null);
      toast(e.ergebnis.length ? tx('rp2.toast_wh', { ok }) + (nOk ? tx('rp2.toast_namen', { n: nOk }) : '') : tx('rp2.toast_nur', { n: nOk }),
        ok === e.ergebnis.length && nOk === (e.namen || []).length ? 'ok' : 'err');
      await reloadAll();
    } catch (er) { fail(er); knopf.disabled = false; }
  };
}

/* ── Korrespondent-Erkennung (0.2.43) ──────────────────────────────────── */
/* Kennzeichen je Korrespondent pflegen, Prüfung an den eigenen Dokumenten zeigen, bei Dokumenten ohne Korrespondent nachtragen. */
async function openKorrErkennung() {
  const body = h('div', {}, h('div', { class: 'hint' }, tx('ke.00')));
  const speichern = h('button', { class: 'btn primary', id: 'ke-speichern', disabled: true }, icon('save'), tx('ke.01'));
  const dlg = openDialog({ title: tx('ke.02'), icon: 'person', color: 'violet', cls: 'wide', body, focus: false,
    footer: [h('a', { class: 'btn', href: '/handbuch#korrespondent', target: '_blank', rel: 'noopener', style: 'margin-right:auto' }, icon('book', 'c-blue'), tx('ke.03')),
      h('button', { class: 'btn', onclick: () => dlg.close() }, tx('ke.04')), speichern] });
  let r;
  try { r = await api('/api/korr_erkennung'); } catch (e) { body.replaceChildren(h('div', { class: 'note err' }, e.message)); return; }
  const erkl = h('div', { class: 'note ok' }, tx('ke.05'), h('b', {}, tx('ke.06')), tx('ke.07'), h('b', {}, tx('ke.08')),
    tx('ke.09'),
    tx('ke.10'),
    r.aktiv ? null : h('div', { style: 'margin-top:6px' }, h('b', {}, tx('ke.11')), tx('ke.12')));
  const zeilen = r.korrespondenten.map(k => {
    const kz = h('input', { class: 'input', value: k.kennzeichen.join(', '), placeholder: k.platzhalter ? '' : tx('ke.13'), disabled: k.platzhalter,
      maxlength: 1300, autocomplete: 'off', spellcheck: 'false', 'aria-label': tx('ke.14') + k.name, dataset: { name: k.name } });
    const nie = h('input', { type: 'checkbox', checked: k.nie_automatisch, disabled: k.platzhalter, 'aria-label': tx('ke.15') + k.name });
    kz.addEventListener('input', () => { speichern.disabled = false; });
    nie.addEventListener('change', () => { speichern.disabled = false; });
    const pruef = k.platzhalter ? h('span', { class: 'chip gold', title: tx('ke.16') }, tx('ke.17'))
      : k.pruef_treffer ? h('span', { class: 'chip ' + (k.unsicher ? 'red' : 'green'), title: tx('ke2.gefunden_titel', { a: k.pruef_treffer, b: k.pruef_richtig }) + (k.unsicher ? tx('ke.19') : '') },
        tx('ke2.richtig', { r: k.pruef_richtig, t: k.pruef_treffer }) + (k.unsicher ? tx('ke.21') : ''))
        : h('span', { class: 'hint' }, tx('ke.22'));
    return { k, kz, nie, tr: h('tr', {}, h('td', {}, h('b', {}, k.name), k.kurz && !k.platzhalter ? h('div', { class: 'hint' }, tx('ke.23')) : null),
      h('td', { class: 'num' }, nfmt(k.dokumente)), h('td', {}, kz), h('td', { class: 'ctr' }, nie), h('td', {}, pruef)) };
  });
  speichern.onclick = async () => {
    speichern.disabled = true;
    const liste = zeilen.filter(z => !z.k.platzhalter).map(z => ({ name: z.k.name, kennzeichen: z.kz.value.split(/[,;\n]/).map(x => x.trim()).filter(Boolean), nie_automatisch: z.nie.checked }));
    try { await post('/api/korr_erkennung', { korrespondenten: liste }); toast(tx('ke.24'), 'ok', undoAction); dlg.close(); openKorrErkennung(); }
    catch (e) { fail(e); speichern.disabled = false; }
  };
  const tab = h('table', { class: 'imptab ketab', id: 'ke-tab' }, h('thead', {}, h('tr', {}, h('th', {}, tx('ke.25')), h('th', {}, tx('ke.26')),
    h('th', {}, tx('ke.27')), h('th', { title: tx('ke.28') }, tx('ke.29')), h('th', { title: tx('ke.30') }, tx('ke.31')))),
    h('tbody', {}, zeilen.map(z => z.tr)));
  const nachBox = h('div', { id: 'ke-nachtragen' });
  const nachKnopf = h('button', { class: 'btn', id: 'ke-vorschau' }, icon('search', 'c-violet'), tx('ke.32'));
  nachKnopf.onclick = async () => {
    nachKnopf.disabled = true;
    nachBox.replaceChildren(h('div', { class: 'hint' }, tx('ke.33')));
    try {
      const v = await api('/api/korr_nachtragen');
      if (!v.dokumente.length) { nachBox.replaceChildren(h('div', { class: 'note ok', id: 'ke-keine' }, tx('ke.34'))); return; }
      const chks = v.dokumente.map(d => h('input', { type: 'checkbox', checked: true, dataset: { id: d.id }, 'aria-label': tx('ke.35') + (d.titel || d.id) }));
      const ok = h('button', { class: 'btn primary', id: 'ke-uebernehmen' }, icon('check'), tx('ke2.n_eintragen', { n: chks.length }));
      const zaehlen = () => { const n = chks.filter(c => c.checked).length; ok.disabled = !n; ok.lastChild.textContent = tx('ke2.n_eintragen', { n }); };
      chks.forEach(c => c.addEventListener('change', zaehlen));
      ok.onclick = async () => {
        const zu = {};
        chks.forEach((c, i) => { if (c.checked) zu[v.dokumente[i].id] = v.dokumente[i].korrespondent; });
        ok.disabled = true;
        try {
          const e = await post('/api/korr_nachtragen', { zuordnung: zu });
          nachBox.replaceChildren(h('div', { class: e.fehler.length ? 'note err' : 'note ok', id: 'ke-ergebnis' }, tx('ke2.eingetragen', { n: e.geaendert }) + (e.fehler.length ? tx('ke.39') + e.fehler.join('; ') : '')));
          toast(tx('ke2.toast', { n: e.geaendert }), 'ok', undoAction);
          await reloadAll();
        } catch (er) { fail(er); ok.disabled = false; }
      };
      nachBox.replaceChildren(h('div', { class: 'hint' }, tx('ke2.liste', { n: v.dokumente.length })),
        h('div', { class: 'tqscroll' }, h('table', { class: 'tqtab', id: 'ke-nachtab' },
          h('thead', {}, h('tr', {}, h('th', {}, ''), h('th', {}, tx('ke.42')), h('th', {}, tx('ke.43')), h('th', {}, tx('ke.44')), h('th', {}, tx('ke.45')))),
          h('tbody', {}, v.dokumente.map((d, i) => h('tr', {}, h('td', {}, chks[i]),
            h('td', {}, docLink(d)),
            h('td', {}, fmtDate(d.datum)), h('td', {}, h('b', {}, d.korrespondent)), h('td', { class: 'tqorig' }, d.grund)))))),
        h('div', { class: 'actions' }, ok), h('div', { class: 'hint' }, tx('ke.46')));
      zaehlen();
    } catch (e) { nachBox.replaceChildren(h('div', { class: 'note err' }, e.message)); } finally { nachKnopf.disabled = false; }
  };
  fill(body, erkl,
    r.korrespondenten.length ? h('div', { class: 'tqscroll' }, tab) : h('div', { class: 'empty' }, icon('person', 'big c-violet'), h('div', {}, tx('ke.47'))),
    h('div', { class: 'hint' }, tx('ke2.pruefung', { min: r.pruef_min, ziel: Math.round(r.pruef_ziel * 100) })),
    h('div', { class: 'sect' }, h('h3', {}, icon('person', 'c-violet'), tx('ke.49')),
      h('div', { class: 'hint', style: 'margin:0 0 6px' }, tx('ke.50')),
      nachKnopf, nachBox));
}

/* ── Schlechte Texterkennung finden (0.2.41) ───────────────────────────── */
/* Manche Scanner (EPSON Scan, Canon IJ Scan Utility …) legen eine eigene Textebene in die PDF. Ist sie schlecht, lief
   Tesseract beim Import bis 0.2.40 trotzdem nicht. Diese Liste zeigt solche Dokumente und plant die Neu-Erkennung ein. */
const TQ_TXT = { get unbrauchbar() { return [tx('rest.tq_unbrauchbar'), 'red']; }, get maessig() { return [tx('rest.tq_maessig'), 'gold']; } };
async function openTextqualitaet() {
  const body = h('div', {}, h('div', { class: 'hint' }, tx('tq.00')));
  const knopf = h('button', { class: 'btn primary', id: 'tq-start', disabled: true }, icon('ocr'), tx('tq.01'));
  const dlg = openDialog({ title: tx('tq.02'), icon: 'ocr', color: 'blue', cls: 'wide', body, focus: false,
    footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('tq.03')), knopf] });
  let r;
  try { r = await api('/api/textqualitaet'); } catch (e) { body.replaceChildren(h('div', { class: 'note err' }, e.message)); return; }
  const docs = r.dokumente;
  const erkl = h('div', { class: 'note ok' }, tx('tq.04'), h('b', {}, nfmt(r.geprueft)), tx('tq.05'),
    tx('tq.06'), h('b', {}, tx('tq.07')), tx('tq.08'),
    h('b', {}, tx('tq.09')), tx('tq.10'),
    tx('tq.11'));
  if (!docs.length) { body.replaceChildren(erkl, h('div', { class: 'empty' }, icon('check', 'big c-green'), h('div', {}, tx('tq.12')))); return; }
  const chks = docs.map(d => h('input', { type: 'checkbox', checked: d.bewertung === 'unbrauchbar', dataset: { id: d.id }, 'aria-label': tx('tq.13') + (d.titel || d.id) }));
  const zaehlen = () => { const n = chks.filter(c => c.checked).length; knopf.disabled = !n || !r.tesseract; knopf.lastChild.textContent = n ? tx('tq2.n_neu', { n }) : tx('tq.15'); };
  chks.forEach(c => c.addEventListener('change', zaehlen));
  const alle = (bew, an) => { chks.forEach((c, i) => { if (!bew || docs[i].bewertung === bew) c.checked = an; }); zaehlen(); };
  const nU = docs.filter(d => d.bewertung === 'unbrauchbar').length, nM = docs.length - nU;
  const tab = h('table', { class: 'tqtab' },
    h('thead', {}, h('tr', {}, h('th', {}, ''), h('th', {}, tx('tq.16')), h('th', {}, tx('tq.17')), h('th', {}, tx('tq.18')), h('th', { title: tx('tq.19') }, tx('tq.20')), h('th', {}, tx('tq.21')), h('th', {}, tx('tq.22')))),
    h('tbody', {}, docs.map((d, i) => h('tr', {},
      h('td', {}, chks[i]),
      h('td', {}, docLink(d)),
      h('td', {}, fmtDate(d.datum)), h('td', {}, String(d.seiten || '')), h('td', {}, Math.round(d.qualitaet * 100) + ' %'),
      h('td', {}, h('span', { class: 'chip ' + TQ_TXT[d.bewertung][1] }, TQ_TXT[d.bewertung][0])),
      h('td', { class: 'tqorig', title: d.original }, d.original)))));
  knopf.onclick = async () => {
    const ids = chks.filter(c => c.checked).map(c => c.dataset.id);
    if (!ids.length) return;
    try { await post('/api/bulk', { ids, aktion: 'reocr' }); dlg.close(); toast(tx('tq2.eingeplant', { n: ids.length }), 'ok'); openJobs(); } catch (e) { fail(e); }
  };
  fill(body, erkl,
    r.tesseract ? null : h('div', { class: 'note err' }, tx('tq.24'),
      h('button', { class: 'btn small', onclick: () => { dlg.close(); openSystemcheck(); } }, icon('download', 'sm c-blue'), tx('tq.25'))),
    h('div', { class: 'tqkopf' }, h('b', {}, tx('tq2.kopf', { n: docs.length, u: nU, m: nM })),
      h('button', { class: 'btn small', onclick: () => alle('', true) }, tx('tq.27')), h('button', { class: 'btn small', onclick: () => alle('', false) }, tx('tq.28')),
      nM ? h('button', { class: 'btn small', onclick: () => alle('maessig', true) }, tx('tq.29')) : null),
    h('div', { class: 'tqscroll' }, tab),
    h('div', { class: 'hint' }, tx('tq.30')));
  zaehlen();
}

/* ── Einstellungen übertragen (0.2.41) ─────────────────────────────────── */
async function einstellungenExportieren() {
  try {
    const r = await fetch('/api/settings/export');
    if (!r.ok) throw new Error(tx('tq2.fehler', { s: r.status }));
    const name = decodeURIComponent(r.headers.get('X-BB-Dateiname') || 'Babierlos_Einstellungen.json');
    const text = await r.text();
    if (window.showSaveFilePicker) {                 // Chromium/Chrome/Edge: echtes „Speichern unter“
      let fh;
      try { fh = await window.showSaveFilePicker({ suggestedName: name, types: [{ description: 'Babierlos-BL-Einstellungen', accept: { 'application/json': ['.json'] } }] }); }
      catch (e) { if (e && e.name === 'AbortError') return; fh = null; }
      if (fh) { const w = await fh.createWritable(); await w.write(text); await w.close(); toast(tx('tq.35') + (fh.name || name), 'ok'); return; }
    }
    const a = h('a', { href: URL.createObjectURL(new Blob([text], { type: 'application/json' })), download: name });
    document.body.append(a); a.click(); a.remove();
    toast(tx('tq.36') + name + tx('tq.37'), 'ok', null, 8000);
  } catch (e) { fail(e); }
}
function einstellungenImportieren(nachher) {
  const inp = h('input', { type: 'file', accept: '.json,application/json', style: 'display:none' });
  inp.addEventListener('change', async () => {
    const f = inp.files && inp.files[0];
    inp.remove();
    if (!f) return;
    let daten;
    try { daten = JSON.parse(await f.text()); } catch (e) { fail(new Error(tx('tq.38'))); return; }
    einstellungenVorschau(daten, f.name, nachher);
  });
  document.body.append(inp);
  inp.click();
}
async function einstellungenVorschau(daten, dateiname, nachher) {
  const mitAnsicht = h('input', { type: 'checkbox', id: 'imp-ansicht' });
  const out = h('div', {}, h('div', { class: 'hint' }, tx('tq.39')));
  const ok = h('button', { class: 'btn primary', id: 'imp-ok', disabled: true }, icon('check'), tx('tq.40'));
  const dlg = openDialog({ title: tx('tq.41'), icon: 'gear', color: 'slate', cls: 'wide', focus: false,
    body: h('div', {},
      h('div', { class: 'note ok' }, tx('tq.42'),
        h('b', {}, tx('tq.43')), tx('tq.44'),
        tx('tq.45')),
      h('div', { class: 'checks' }, h('label', {}, mitAnsicht, tx('tq.46'))),
      out),
    footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('tq.47')), ok] });
  const zeile = (a, alt = true) => h('tr', {}, h('td', {}, a.name), alt ? h('td', { class: 'alt' }, a.alt) : null, h('td', {}, a.neu));
  const pruefen = async () => {
    try {
      const r = await post('/api/settings/import', { daten, mit_ansicht: mitAnsicht.checked, anwenden: false });
      const her = r.herkunft || {};
      ok.disabled = !r.aenderungen.length;
      fill(out,
        h('div', { class: 'hint' }, tx('imp2.datei', { d: dateiname }) + (her.rechner ? tx('imp2.exportiert_auf', { r: her.rechner }) : '') + (her.exportiert_am ? tx('imp2.am', { t: fmtDT(her.exportiert_am) }) : '') + (her.programm ? ` · ${her.programm}` : '')),
        r.aenderungen.length ? [h('h3', {}, tx('imp2.geaendert', { n: r.aenderungen.length })),
          h('table', { class: 'imptab', id: 'imp-aend' }, h('thead', {}, h('tr', {}, h('th', {}, tx('tq.53')), h('th', {}, 'bisher'), h('th', {}, 'neu'))), h('tbody', {}, r.aenderungen.map(a => zeile(a))))]
          : h('div', { class: 'note ok' }, icon('check', 'sm c-green'), tx('tq.54')),
        r.gleich ? h('div', { class: 'hint' }, tx('imp2.gleich', { n: r.gleich })) : null,
        r.ordner_fehlen.length ? h('div', { class: 'note', id: 'imp-ordner' }, h('b', {}, tx('tq.56')), r.ordner_fehlen.map(o => `${o.name}: ${o.pfad}`).join(' · '),
          tx('rest.ordner_schluss')) : null,
        r.nicht_uebernommen.length ? h('details', { class: 'impnicht' }, h('summary', {}, tx('imp2.nicht_uebernommen', { n: r.nicht_uebernommen.length }) + (mitAnsicht.checked ? '' : tx('tq.59'))),
          h('table', { class: 'imptab' }, h('tbody', {}, r.nicht_uebernommen.map(a => h('tr', {}, h('td', {}, a.name), h('td', {}, a.neu), h('td', { class: 'alt' }, a.art === 'geraet' ? tx('tq.60') : tx('tq.61'))))))) : null,
        r.uebersprungen.length ? h('div', { class: 'note err' }, h('b', {}, tx('tq.62')), r.uebersprungen.map(u => `${u.name} – ${u.grund}`).join(' · ')) : null);
    } catch (e) { ok.disabled = true; out.replaceChildren(h('div', { class: 'note err' }, e.message)); }
  };
  mitAnsicht.addEventListener('change', pruefen);
  ok.onclick = async () => {
    try {
      const r = await post('/api/settings/import', { daten, mit_ansicht: mitAnsicht.checked, anwenden: true });
      dlg.close();
      await refreshState(); applyTheme(S.info.einstellungen.theme); applyAnsicht(); renderTools();
      if (r.fehler && r.fehler.length) toast(tx('imp2.fehler_abgelehnt', { n: r.uebernommen }) + r.fehler.map(x => `${x.name} (${x.grund})`).join('; '), 'err', null, 12000);
      else toast(tx('imp2.uebernommen', { n: r.uebernommen }), 'ok');
      if (nachher) nachher();
      await reloadAll();
    } catch (e) { fail(e); }
  };
  pruefen();
}

const HERKUNFT_NAME = { get Scanner() { return tx('herk.scanner'); }, get Foto() { return tx('herk.foto'); }, get 'E-Mail'() { return tx('herk.email'); }, get Datei() { return tx('herk.datei'); }, get Ordner() { return tx('herk.ordner'); } };
/* 0.12.0: Herkunft einer Regel – Auswahlfeld statt Freitext (nur gültige Werte) */
function herkunftWahl(wert, erlaubt) {
  const liste = (erlaubt && erlaubt.length ? erlaubt : Object.keys(HERKUNFT_NAME));
  const sel = h('select', { class: 'input', style: 'width:auto', 'aria-label': tx('rg.00') },
    h('option', { value: '' }, tx('herk.alle')), ...liste.map(v => h('option', { value: v }, HERKUNFT_NAME[v] || v)));
  sel.value = liste.includes(wert) ? wert : '';
  return sel;
}
async function openRules() {
  if (!S.info.konfiguriert) return;
  let data;
  try { data = await api('/api/regeln'); } catch (e) { return fail(e); }
  const beispiele = data.beispiele || [];
  const tb = h('tbody');
  let aktiv = null;                                          // Zeile, die zuletzt bearbeitet wurde (Ziel für Beispiele und Test)
  const split = s => s.value.split(',').map(x => x.trim()).filter(Boolean);
  const tName = h('b', { id: 'rx-aktiv' }, '–');
  const tText = h('textarea', { id: 'rx-text', class: 'input', rows: 4, maxlength: 20000, spellcheck: 'false',
    placeholder: tx('rg.01'), 'aria-label': tx('rg.02') });
  const tStatus = h('div', { id: 'rx-status', class: 'rx-status', role: 'status' });
  const tVor = h('div', { id: 'rx-vorschau', class: 'rx-vorschau', hidden: true });
  const tArch = h('div', { id: 'rx-archiv', class: 'rx-status', role: 'status' });
  let seq = 0, timer = null;
  const rxWert = () => aktiv ? aktiv._cells.rx.value.trim() : '';
  const zeigeAktiv = () => {
    const n = aktiv ? [...tb.children].indexOf(aktiv) + 1 : 0;
    tName.textContent = aktiv ? (aktiv._cells.name.value.trim() || tx('rg2.regel_n', { n })) : tx('rg.04');
  };
  const testen = async () => {
    const my = ++seq;
    tVor.hidden = true; tVor.replaceChildren();
    const muster = rxWert();
    if (!aktiv) { tStatus.className = 'rx-status'; tStatus.textContent = tx('rg.05'); return; }
    if (!muster) { tStatus.className = 'rx-status'; tStatus.textContent = tx('rg.06'); return; }
    try {
      const r = await post('/api/regeln/test', { muster, text: tText.value });
      if (my !== seq) return;
      if (!r.ok) { tStatus.className = 'rx-status err'; tStatus.textContent = r.fehler; return; }
      if (!tText.value.trim()) { tStatus.className = 'rx-status ok'; tStatus.textContent = tx('rg.09'); return; }
      tStatus.className = 'rx-status ' + (r.anzahl ? 'ok' : 'warn');
      tStatus.textContent = r.anzahl ? tx('rg2.treffer', { n: r.anzahl, gek: r.gekuerzt ? tx('rg2.gekuerzt', { n: r.treffer.length }) : '' }) : tx('rg.12');
      const teile = []; let pos = 0; const s = tText.value;
      for (const m of r.treffer) { if (m.start < pos) continue; teile.push(s.slice(pos, m.start)); teile.push(h('mark', {}, s.slice(m.start, m.ende))); pos = m.ende; }
      teile.push(s.slice(pos));
      tVor.replaceChildren(...teile); tVor.hidden = false;
    } catch (e) { if (my === seq) { tStatus.className = 'rx-status err'; tStatus.textContent = e.message || String(e); } }
  };
  const spaeter = () => { clearTimeout(timer); timer = setTimeout(testen, 300); };
  const setAktiv = tr => { if (aktiv === tr) return; aktiv = tr; tb.querySelectorAll('tr.aktiv').forEach(x => x.classList.remove('aktiv')); if (tr) tr.classList.add('aktiv'); tArch.textContent = ''; zeigeAktiv(); spaeter(); };
  const addRow = (r = {}) => {
    const c = (v, ph, w) => h('input', { value: v || '', placeholder: ph || '', style: w ? `min-width:${w}px` : '' });
    const cells = { name: c(r.name, tx('rg.15'), 110), terms: c((r.suchbegriffe || []).join(', '), tx('rg.16'), 200), korr: c(r.korrespondent, tx('rg.17')),
      typ: c(r.typ, tx('rg.18')), tags: c((r.tags || []).join(', '), tx('rg.19')), quelle: herkunftWahl(r.quelle, data.quellen), rx: c(r.regex, tx('rg.20'), 230) };
    cells.rx.title = rxKurz(); cells.rx.setAttribute('aria-label', tx('rg.21') + rxKurz()); cells.rx.spellcheck = false;
    const tr = h('tr', { dataset: {} }, ...Object.values(cells).map(x => h('td', {}, x)),
      h('td', {}, h('button', { class: 'btn small', title: tx('rg.22'), 'aria-label': tx('rg.23'), onclick: () => { const war = aktiv === tr; tr.remove(); if (war) { aktiv = null; zeigeAktiv(); spaeter(); } } }, icon('trash', 'sm c-bordeaux'))));
    tr._cells = cells;
    tr.addEventListener('focusin', () => setAktiv(tr));
    cells.rx.addEventListener('input', () => { tArch.textContent = ''; spaeter(); });
    cells.name.addEventListener('input', zeigeAktiv);
    tb.append(tr);
    return tr;
  };
  (data.regeln || []).forEach(addRow);
  const nimmBeispiel = b => {
    const tr = aktiv || addRow({});
    tr._cells.rx.value = b.muster;
    if (!tText.value.trim()) tText.value = b.text;
    setAktiv(tr); tArch.textContent = ''; zeigeAktiv(); clearTimeout(timer); testen();
  };
  const bsp = h('div', { class: 'sugg rx-bsp', id: 'rx-beispiele' }, ...beispiele.map(b => h('button', { class: 'chip violet', type: 'button', dataset: { name: b.name },
    title: tx('rg2.bsp_titel', { info: b.info, muster: b.muster }), onclick: () => nimmBeispiel(b) }, b.name)));
  const btnArch = h('button', { class: 'btn small', id: 'rx-archiv-btn', type: 'button', title: tx('rg.25'), onclick: async () => {
    if (!aktiv) { tArch.className = 'rx-status warn'; tArch.textContent = tx('rg.27'); return; }
    const c = aktiv._cells;
    if (!split(c.terms).length && !c.rx.value.trim()) { tArch.className = 'rx-status warn'; tArch.textContent = tx('rg.29'); return; }
    btnArch.disabled = true; tArch.className = 'rx-status'; tArch.textContent = tx('rg.30');
    try {
      const r = await post('/api/regeln/treffer', { regel: { suchbegriffe: split(c.terms), regex: c.rx.value.trim(), quelle: c.quelle.value } });
      tArch.className = 'rx-status ' + (r.anzahl ? 'ok' : 'warn');
      tArch.replaceChildren(tx('rg2.trifft', { n: r.anzahl, gesamt: r.gesamt, abgebr: r.abgebrochen ? tx('rg2.zeitlimit') : '' }),
        r.beispiele.length ? tx('rg2.zb') + r.beispiele.map(x => x.titel).join(' · ') : '', tx('rg2.geprueft') + (c.quelle.value ? tx('rg2.nur_herkunft', { h: HERKUNFT_NAME[c.quelle.value] || c.quelle.value }) : '.'));
    } catch (e) { tArch.className = 'rx-status err'; tArch.textContent = e.message || String(e); }
    btnArch.disabled = false;
  } }, icon('search', 'sm c-blue'), tx('rg.35'));
  tText.addEventListener('input', spaeter);
  const save = async () => {
    const list = [...tb.children].map(tr => {
      const c = tr._cells;
      return { name: c.name.value.trim(), suchbegriffe: split(c.terms), korrespondent: c.korr.value.trim(), typ: c.typ.value.trim(), tags: split(c.tags), quelle: c.quelle.value, regex: c.rx.value.trim() };
    });
    try { await post('/api/regeln', { regeln: list }); toast(tx('rg.36'), 'ok'); dlg.close(); } catch (e) { fail(e); }
  };
  const body = h('div', {},
    h('div', { class: 'note ok' }, tx('rg.37')),
    h('div', { class: 'note', id: 'regel-augenkontrolle' }, h('b', {}, tx('rg.38')), tx('rg.39'),
      h('b', {}, tx('rg.40')), tx('rg.41')),
    h('div', { class: 'note', id: 'regel-typ-hinweis' }, h('b', {}, tx('rg.42')), tx('rg.43'),
      h('span', { id: 'regel-typ-status', class: 'hint' }, '')),
    h('table', { class: 'rt' }, h('thead', {}, h('tr', {}, ['Name', tx('rg.44'), tx('rg.45'), tx('rg.46'), tx('rg.47')].map(x => h('th', {}, x)), h('th', { title: tx('rg.48') }, tx('rg.49')),
      h('th', { title: rxKurz() }, tx('rg.50')), h('th', {}))), tb),
    h('button', { class: 'btn small', style: 'margin-top:10px', onclick: () => { const tr = addRow({}); tr._cells.name.focus(); } }, icon('plus', 'sm c-green'), tx('rg.51')),
    h('div', { class: 'rx-hint', id: 'rx-hinweis' }, h('b', {}, tx('rg.52')), rxKurz() + ' ',
      h('a', { href: '/handbuch#regex', target: '_blank', rel: 'noopener' }, tx('rg.53'))),
    h('details', { class: 'rx-hilfe', open: true }, h('summary', {}, tx('rg.54')),
      h('div', { class: 'rx-body' },
        h('div', { class: 'rx-zeile' }, tx('rg.55'), tName),
        h('div', { class: 'rx-zeile hint' }, tx('rg.56')), bsp,
        h('label', { class: 'rx-zeile', for: 'rx-text' }, tx('rg.57')), tText, tStatus, tVor,
        h('div', { class: 'rx-zeile' }, btnArch), tArch)));
  const dlg = openDialog({ title: tx('rg.58'), icon: 'funnel', color: 'violet', cls: 'wide', body, focus: false,
    footer: [h('button', { class: 'btn', onclick: () => dlg.close() }, tx('rg.59')), h('button', { class: 'btn primary', onclick: save }, icon('save'), tx('rg.60'))] });
  if (tb.firstChild) setAktiv(tb.firstChild); else zeigeAktiv();
  api('/api/typ_lernen').then(st => {
    const el = document.getElementById('regel-typ-status');
    if (!el) return;
    el.textContent = !st.aktiv ? tx('rg.61') : !st.bereit ? tx('rg.62')
      : st.auto ? tx('rg2.gelernt', { n: st.dokumente }) : tx('rg.64');
  }).catch(() => { /* nur Beiwerk */ });
}

/* ── Info / Systemprüfung / Einrichtung ────────────────────────────────── */
function openInfo() {
  const i = S.info;
  openDialog({ title: tx('in.00'), icon: 'info', color: 'blue', focus: false, cls: 'narrow',
    body: h('div', {}, h('div', { style: 'display:flex;gap:14px;align-items:center;margin-bottom:12px' }, h('img', { src: '/static/logo.png', width: 64, height: 64, alt: '' }),
      h('div', {}, h('b', { style: 'font-size:18px' }, 'Babierlos'), h('div', {}, tx('in.02') + verText(i)), h('div', { class: 'hint' }, tx('in.03')))),
      h('dl', { class: 'kv' }, h('dt', {}, tx('in.04')), h('dd', {}, i.autor), h('dt', {}, tx('in.05')), h('dd', {}, '© ' + i.copyright_jahr + ' Bernhard Lickert'), 
        h('dt', {}, tx('in.12')), h('dd', {}, i.lizenz + ' · ', h('a', { href: i.lizenz_url, target: '_blank', rel: 'noopener' }, tx('in.13')), ' · ', h('a', { href: '/fremdlizenzen', target: '_blank', rel: 'noopener' }, tx('in.14'))),
        h('dt', {}, tx('in.07')), h('dd', {}, h('a', { href: '/handbuch', target: '_blank', rel: 'noopener' }, tx('in.08')))),
      h('h3', { style: 'font-size:13px;margin:16px 0 6px;text-transform:uppercase;letter-spacing:.5px' }, tx('in.09')), h('p', { class: 'disc' }, i.selbstbeschreibung || ''),
      h('h3', { style: 'font-size:13px;margin:16px 0 6px;text-transform:uppercase;letter-spacing:.5px' }, tx('in.10')), h('p', { class: 'disc' }, i.haftung)),
    footer: [h('button', { class: 'btn primary', onclick: e => e.target.closest('.overlay').querySelector('.x').click() }, tx('in.11'))] });
}
const KOMP_ST = { ok: ['komp.st_ok', 'green'], fehlt: ['komp.st_fehlt', 'red'], veraltet: ['komp.st_veraltet', 'red'], optional: ['komp.st_optional', 'gold'] };   // 1.4.2: Textschlüssel (tx erst bei der Anzeige)
function installButton(k) {
  const btn = h('button', { class: 'btn small primary', title: tx('rest.pip_titel') }, icon('download', 'sm'), k.status === 'veraltet' ? tx('bp.99') : tx('bp.98'));
  btn.addEventListener('click', async () => {
    btn.disabled = true; btn.lastChild.textContent = 'Installiere … (kann einige Minuten dauern)';
    try {
      const r = await post('/api/install-package', { paket: k.id });
      if (r.ok) {
        btn.lastChild.textContent = r.neustart ? tx('inst.btn_neustart') : tx('inst.btn_sofort');
        toast(tx('inst.installiert', { p: r.paket }) + (r.neustart ? tx('inst.neustart') : ''), 'ok', null, 7000);
        try { await refreshState(); } catch (e) { /* */ }
      } else {
        btn.disabled = false; btn.lastChild.textContent = 'Erneut versuchen';
        const pre = h('pre', { class: 'hint', style: 'white-space:pre-wrap;max-height:160px;overflow:auto;margin-top:6px' }, r.ausgabe || '(keine Ausgabe)');
        btn.closest('.comp').append(h('div', { class: 'note err' }, 'Installation fehlgeschlagen (Internet? Berechtigung?). Ausgabe von pip:'), pre);
        toast('Installation fehlgeschlagen – Details im Fenster', 'err', null, 8000);
      }
    } catch (e) { btn.disabled = false; btn.lastChild.textContent = 'Jetzt installieren'; fail(e); }
  });
  return btn;
}
/* 1.3.0: Dunkel (Hauptknopf) ist nur, was eine Handlung verlangt: ein Download-Knopf bei „Fehlt“ oder „Veraltet“. Bei „Vorhanden“ und bei
   „Optional“ bleibt er zurückhaltend (nur das Symbol grün), damit ein dunkler Knopf immer „hier ist etwas zu tun“ heißt. */
function linkDunkel(k, l) {
  return !!l.direkt && (k.status === 'fehlt' || k.status === 'veraltet');
}
/* 1.3.0: „Optional“ (fehlt, ist aber kein Muss) bekommt einen mittleren Knopf – nicht dunkel (kein Handlungszwang), aber auffälliger als „Vorhanden“ */
function linkMittel(k, l) {
  return !!l.direkt && k.status === 'optional';
}
function komponentenListe(list, nurOffene) {
  const rows = list.filter(k => !nurOffene || k.status !== 'ok');
  if (!rows.length) return h('div', { class: 'note ok' }, tx('komp.00'));
  const copy = async txt => { try { await navigator.clipboard.writeText(txt); toast(tx('komp.01') + txt, 'ok', null, 2500); } catch (e) { toast(txt, ''); } };
  return h('div', { class: 'comps' }, rows.map(k => {
    const [lblKey, col] = KOMP_ST[k.status] || [null, 'slate'], lbl = lblKey ? tx(lblKey) : k.status;
    return h('div', { class: 'comp' },
      h('div', { class: 'ch' }, h('b', {}, k.name), h('span', { class: 'chip ' + col }, lbl), h('span', { class: 'hint' }, k.detail || '')),
      h('div', { class: 'hint' }, k.zweck),
      k.anleitung ? h('div', { class: 'hint' }, k.anleitung) : null,
      h('div', { class: 'cl' },
        ...k.links.map(l => { const dunkel = linkDunkel(k, l);
          return h('a', { class: 'btn small' + (dunkel ? ' primary' : linkMittel(k, l) ? ' mittel' : ''), href: l.url, target: '_blank', rel: 'noopener noreferrer', title: l.url },
            icon(l.direkt ? 'download' : 'external', 'sm' + (l.direkt && !dunkel ? ' c-green' : '')), l.text); }),
        k.installierbar && k.status !== 'ok' ? installButton(k) : null,
        k.installierbar_gs ? h('button', { class: 'btn small primary', title: tx('komp.03'), onclick: () => gsInstallFrage('') }, icon('download', 'sm'), k.status === 'veraltet' ? tx('komp.04') : tx('komp.05')) : null,
        k.befehl && k.status !== 'ok' ? h('button', { class: 'btn small', title: tx('komp.06'), onclick: () => copy(k.befehl) }, icon('info', 'sm c-blue'), k.befehl) : null,
        k.ordner ? h('button', { class: 'btn small', onclick: async () => { try { await post('/api/open-folder', { was: k.ordner }); } catch (e) { fail(e); } } }, icon('folder', 'sm c-orange'), tx('komp.07')) : null));
  }));
}
const fensterArt = m => m === 'app-fenster' ? tx('sy2.art_app') : m === 'fenster' ? tx('sy2.art_fenster') : tx('sy2.art_tab');
async function openSystemcheck(neu = false) {
  let c;
  try { c = await api(neu ? '/api/systemcheck?neu=1' : '/api/systemcheck'); } catch (e) { return fail(e); }
  const row = (k, v, ok) => [h('dt', {}, k), h('dd', {}, ok === undefined ? null : icon(ok ? 'check' : 'warn', 'sm ' + (ok ? 'c-green' : 'c-gold')), ' ', v)];
  const m = c.module;
  openDialog({ title: tx('sy.00'), icon: 'gear', color: 'slate', focus: false, cls: 'wide',
    body: h('div', {}, c.hinweise.length ? h('div', { class: 'note' }, h('b', {}, tx('sy.01')), h('ul', { style: 'margin:6px 0 0 18px;padding:0' }, c.hinweise.map(x => h('li', {}, x)))) : h('div', { class: 'note ok' }, tx('sy.02')),
      h('h3', { style: 'font-size:13px;margin:12px 0 6px;text-transform:uppercase;letter-spacing:.5px' }, tx('sy.03')),
      komponentenListe(c.komponenten, false),
      h('h3', { style: 'font-size:13px;margin:16px 0 6px;text-transform:uppercase;letter-spacing:.5px' }, tx('sy.04')),
      h('dl', { class: 'kv' },
        row('Python', c.python + (c.eingefroren ? ' (EXE)' : ''), true), row(tx('sy.07'), tx('sy2.fts', { v: c.sqlite, j: c.fts5 ? tx('sy2.ja') : tx('sy2.nein') }), c.fts5),
        ...['Pillow', 'pypdfium2', 'pypdf'].map(n => { const pk = (c.pakete || []).find(x => x.name === n), alt = !!(pk && pk.status === 'veraltet');
          return row(n, (m[n] || tx('sy2.fehlt')) + (alt ? tx('sy2.veraltet', { m: pk.mindest }) : ''), !!m[n] && !alt); }),
        row('pi-heif (optional)', m['pi-heif'] || tx('sy.11'), !!m['pi-heif']),
        row('Tesseract', c.ocr.exe ? `${c.ocr.version} – ${c.ocr.exe}` : tx('sy.14'), c.ocr.verfuegbar),
        row(tx('sy.15'), c.ocr.sprachen.join(', ') || '–', c.ocr.sprachen.includes('deu')),
        row(tx('sy.16'), BROWSER_HIER + (c.browser.letzter_start.kind ? tx('sy2.gestartet', { b: c.browser.namen[c.browser.letzter_start.kind] || c.browser.letzter_start.kind, m: fensterArt(c.browser.letzter_start.modus) }) : ''), !c.browser.letzter_start.hinweis),
        ...['chromium', 'chrome', 'edge', 'firefox'].flatMap(k => row(tx('sy.18') + c.browser.namen[k], c.browser.gefunden[k] || tx('sy.19'))),
        row(tx('sy.20'), c.archiv || '–'),
        ...(c.archiv ? [h('dt', {}, tx('sy.21')), h('dd', { id: 'sc-inhalt' }, inhaltKnopf('sc-inhalt-oeffnen'), h('div', { class: 'hint' }, INHALT_SATZ()))] : []),   // 0.15.1
        row(tx('sy.22'), c.frei_gb !== undefined ? gbText(c.frei_gb) : '–'),
        // 0.15.0: nicht übernommene Scans – der Ordner wird bei jeder Prüfung neu angesehen
        ...(sr => [h('dt', {}, tx('sy.24')), h('dd', { id: 'sc-scanreste' }, icon(sr && sr.da ? 'warn' : 'check', 'sm ' + (sr && sr.da ? 'c-gold' : 'c-green')), ' ',
          sr && sr.da ? `${sr.kurz} – ${sr.ordner} ` : tx('sy2.keine'),
          sr && sr.da ? h('button', { class: 'btn small', onclick: () => post('/api/open-folder', { was: 'scans' }).catch(fail) }, icon('folder', 'sm c-orange'), tx('sy.26')) : null)])(c.scan_reste),
        row(tx('sy.27'), c.datenordner), row(tx('sy.28'), c.protokoll))),
    footer: [h('a', { class: 'btn', style: 'margin-right:auto', href: '/handbuch#install', target: '_blank', rel: 'noopener' }, icon('info', 'c-blue'), tx('sy.29')),
      h('button', { class: 'btn', title: tx('sy.30'), onclick: async e => { e.target.closest('.overlay').querySelector('.x').click(); await openSystemcheck(true); try { await refreshState(); } catch (_e) { /* Anzeige folgt beim nächsten Abruf */ } } }, icon('refresh', 'c-teal'), tx('sy.31')),
      h('button', { class: 'btn primary', onclick: e => e.target.closest('.overlay').querySelector('.x').click() }, tx('sy.32'))] });
}
async function quitApp() {
  const ok = await confirmBox({ title: tx('rest.beenden_titel'), text: tx('rest.beenden_text'), ok: tx('rest.beenden_ok'), icon: 'power', color: 'bordeaux' });
  if (!ok) return;
  if (S.dirty) await saveMeta(true);
  try { await post('/api/quit'); } catch (e) { /* Server ist bereits weg */ }
  zeigeBeendet(tx('rest.beendet_hier'));
}
/* 0.15.0 (Fund D5 (3), 17.11.2026): Der Dokumentenordner fehlt, daneben liegt ein Ordner mit derselben Kennung – vermutlich
   umbenannt. Angebot statt Suchen lassen. Mehrere Treffer (z. B. eine zurückgespielte Kopie) stehen untereinander. */
function kandidatenKasten(i, waehlen) {
  const k = i.archiv_kandidaten || [];
  if (!k.length) return null;
  const zeile = x => h('div', { class: 'kandidat' }, h('div', {}, h('code', {}, x.pfad), h('div', { class: 'hint' }, txn('kand.dok', x.dokumente, { n: nfmt(x.dokumente) }) + (x.geaendert ? tx('kand.geaendert', { t: x.geaendert }) : ''))),
    h('button', { class: 'btn small primary', onclick: () => waehlen(x.pfad) }, icon('check', 'sm'), tx('kand.verwenden')));
  return h('div', { class: 'note info', id: 'setup-kandidaten' },
    h('b', {}, k.length === 1 ? tx('kand.heisst_anders') : tx('kand.mehrere')),
    k.length === 1 ? tx('kand.daneben', { n: k[0].pfad.split(/[\\/]/).pop() })
      : tx('kand.kopie'),
    ...k.map(zeile));
}
async function openSetup() {
  const i = S.info;
  let komp = null;
  try { komp = (await api('/api/systemcheck')).komponenten; } catch (e) { /* Einrichtung geht auch ohne */ }
  const inp = h('input', { class: 'input', value: i.archiv_pfad || i.standard_archiv, autocomplete: 'off' });
  const err = h('div', { class: 'note err', hidden: !i.archiv_fehler }, i.archiv_fehler);
  // Entwurf 1.4.0: Sprache des Dokumentenordners – gilt nur beim Anlegen eines NEUEN Ordners und danach dauerhaft
  const selOrdnerSprache = h('select', { class: 'input', id: 'setup-ordnersprache' },
    ...['de', 'en'].map(c => h('option', { value: c, ...(c === (i.sprache === 'en' ? 'en' : 'de') ? { selected: true } : {}) }, tx('sprache.name.' + c))));
  const go = async (aelterOk = false, nurVorhanden = false, neuOk = false) => {
    try {
      // 0.14.8: Steht noch der nicht gefundene Pfad im Feld, nur öffnen – nie still einen leeren Ordner an seiner Stelle anlegen.
      // 0.15.0: ein angebotener Ordner mit gleicher Kennung (nurVorhanden) wird ebenfalls nur geöffnet, nie angelegt.
      const nurOeffnen = nurVorhanden || (!!i.archiv_fehlt && inp.value.trim().replace(/^"+|"+$/g, '') === i.archiv_fehlt);
      await post('/api/setup', { archiv_pfad: inp.value, ordnersprache: selOrdnerSprache.value, ...(aelterOk === true ? { aelter_bestaetigt: true } : {}), ...(nurOeffnen ? { nur_oeffnen: true } : {}), ...(neuOk === true ? { neu_bestaetigt: true } : {}) });
      dlg.close(); await refreshState(); renderTools(); await reloadAll(); renderDetail();
      toast(tx('se.00'), 'ok');
    } catch (e) {
      if (neuOk !== true && neuAbgelehnt(e)) {    // 1.9.1: „Abbrechen“ zeigt keine Fehlerzeile
        if (await neuBestaetigen(e)) { await go(aelterOk, nurVorhanden, true); return; }
        err.hidden = true; err.textContent = ''; return;
      }
      err.hidden = false; err.textContent = e.message;
    }
  };
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
  const dlg = openDialog({ title: i.archiv_fehlt ? tx('se.01') : i.archiv_fehler ? tx('se.02') : tx('se.03'), icon: 'folder', color: 'orange', closable: false, cls: 'narrow',
    body: h('div', {}, h('p', {}, tx('se.04')),
      err, i.archiv_fehlt ? kandidatenKasten(i, async pfad => { inp.value = pfad; await go(false, true); }) : null,
      i.archiv_fehlt ? h('p', { class: 'hint' }, tx('se.05'), h('a', { href: '/handbuch#umziehen', target: '_blank', rel: 'noopener' }, tx('se.06'))) : null,
      h('div', { class: 'field' }, h('label', {}, bsp(tx('se.07'), tx('se.08'))), ordnerZeile(inp, { titel: tx('se.09') })),
      h('p', { class: 'hint' }, bsp(tx('se.10'), tx('se.11'))),
      h('div', { class: 'field' }, h('label', {}, tx('ordnersprache.name')), selOrdnerSprache,
        h('div', { class: 'hint' }, tx('ordnersprache.hinweis') + ' ' + tx('ordnersprache.warnung'))),
      komp ? h('div', {}, h('h3', { style: 'font-size:13px;margin:14px 0 6px;text-transform:uppercase;letter-spacing:.5px' }, tx('se.12')), komponentenListe(komp, true),
        h('p', { class: 'hint' }, tx('se.13'), h('a', { href: '/handbuch#install', target: '_blank', rel: 'noopener' }, tx('se.14')))) : null),
    footer: [i.archiv_aelter ? h('button', { class: 'btn danger', id: 'setup-aelter', title: tx('se.15'),
      onclick: async () => { if (await confirmBox({ title: tx('se.16'), text: i.archiv_fehler, ok: tx('se.17'), danger: true })) go(true); } }, icon('warn'), tx('se2.trotzdem_version', { v: i.version })) : null,
    h('button', { class: 'btn primary', onclick: () => go() }, icon('folder'), i.archiv_fehler ? tx('se.20') : tx('se.21'))] });
}

/* ── Ablegen ───────────────────────────────────────────────────────────── */
let veilCount = 0;
const hasFiles = e => e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files');
function hideVeil() { veilCount = 0; $('#dropveil').hidden = true; }
window.addEventListener('dragenter', e => { if (hasFiles(e)) { veilCount++; if (!importDlg) $('#dropveil').hidden = false; } });
window.addEventListener('dragleave', e => { if (hasFiles(e) && --veilCount <= 0) hideVeil(); });
window.addEventListener('dragover', e => { if (hasFiles(e)) e.preventDefault(); });
window.addEventListener('drop', async e => {
  if (!hasFiles(e)) return;
  e.preventDefault(); hideVeil();
  if (e.target.closest && e.target.closest('.drop')) return;
  const list = await filesFromDrop(e.dataTransfer);
  openImport(list);
});

/* ── Tastatur, Takt, Start ─────────────────────────────────────────────── */
document.addEventListener('keydown', e => {
  const inField = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName || ''));
  if (e.key === 'Escape') {
    const top = modalStack[modalStack.length - 1];
    if (top && top.closable) top.close();
    else if ($('#main').classList.contains('fokus')) toggleFokus();
    else if (document.activeElement === $('#q')) { $('#q').value = ''; setQuery(''); }
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); if (S.meta) saveMeta(false); }
  else if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z' && !inField && !modalStack.length) { e.preventDefault(); doUndo(); }
  else if (e.key === '/' && !inField && !modalStack.length) { e.preventDefault(); $('#q').focus(); }
  else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !inField && !modalStack.length && S.items.length) {
    e.preventDefault();
    const i = S.items.findIndex(x => x.id === S.active);
    const n = Math.max(0, Math.min(S.items.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)));
    selectDoc(S.items[n].id);
    const r = document.querySelector(`.row[data-id="${S.items[n].id}"]`);
    if (r) r.scrollIntoView({ block: 'nearest' });
  } else if (e.key === 'Delete' && !inField && !modalStack.length && S.meta && !S.meta.geloescht) trashDoc(true);
});
/* 1.3.0: „Alle Dokumente“ setzt auch die Suche zurück (Posteingang, Neu importiert, Fällig, Papierkorb, Ohne Text behalten sie) */
function alleSucheLeeren() {
  S.q = ''; $('#q').value = '';
  if (!S.sortUser) { S.sort = 'datum'; S.desc = true; }
  sucheMarkieren();
}
function sucheLeeren() { $('#q').value = ''; setQuery(''); }
function sucheMarkieren() {                                              // 1.3.0: aktive Suche hervorheben, Kreuz im Feld
  const aktiv = S.q.trim() !== '';
  const box = $('#q').parentElement;
  box.classList.toggle('aktiv', aktiv);
  $('#qleer').hidden = !aktiv;
  $('#qbereich').value = S.bereich;
}
function setQuery(v) {
  S.q = v;
  sucheMarkieren();
  if (!S.sortUser) { S.sort = v.trim() ? 'relevanz' : 'datum'; S.desc = true; }
  loadDocs(true);
}
const onQuery = debounce(v => setQuery(v), 220);

/* 0.9.16: Importe über den Eingangsordner bei OFFENEM Fenster. Die Windows-Meldung am Symbol kommt nur bei geschlossenem
   Fenster; ohne diesen Hinweis blieb ein Eingangsimport unbemerkt (die Liste wird still neu geladen). `gemeldet` ist eine
   Menge schon gemeldeter Auftrags-IDs; fertige Eingangsaufträge werden darin vermerkt. Rückgabe: Hinweis oder null. */
function eingangHinweis(jobs, gemeldet, quellen) {
  let imp = 0, dup = 0, feh = 0;
  const dets = [];                                                     // 0.12.2: Datei und vorhandenes Dokument bei Duplikaten
  for (const j of jobs || []) {
    if (j.art !== 'eingang' || gemeldet.has(j.id) || j.state === 'wartet' || j.state === 'laeuft') continue;
    gemeldet.add(j.id);
    const z = j.zaehler || {};
    imp += z.importiert || 0; dup += z.duplikat || 0; feh += z.fehler || 0;
    for (const d of j.duplikate || []) if (d && d.meldung && dets.length < 3) dets.push((d.name || '') + ' – ' + d.meldung);
  }
  if (!(imp || dup || feh)) return null;
  const teile = [];
  if (imp) teile.push(imp === 1 ? tx('br.01') : tx('ff5.importiert', { n: imp }));
  if (dup) teile.push((dup === 1 ? tx('br.03') : tx('ff5.dup', { n: dup })) + (dets.length ? ' (' + dets.join('; ') + ')' : ''));
  if (feh) teile.push(feh === 1 ? tx('br.05') : tx('ff5.fehler', { n: feh }));
  const scanner = String(quellen || '').split(',').map(x => x.trim()).includes('Scanner');
  return { text: teile.join('; '), kind: feh ? 'err' : 'ok', ziel: imp ? (scanner ? 'posteingang' : 'neu') : 'auftraege', label: imp ? tx('br.07') : tx('br.08'), ms: dets.length ? 20000 : 12000 };
}

async function pollState() {
  if (S.ende) return;
  try {
    const before = S.info ? S.info.jobs : [];
    const wasKonf = S.info && S.info.konfiguriert;
    const warLauf = S.idxLief;
    await refreshState();
    const zw = S.info.ziel_wunsch;                                   // 0.9.18: zweiter Start mit Ziel → dieses Fenster wechselt
    if (zw && zw.nr !== S.zielNr) { S.zielNr = zw.nr; oeffneZiel(zw.ziel); }
    if (S.eingangGemeldet) {
      const hin = eingangHinweis(S.info.jobs, S.eingangGemeldet, (S.info.einstellungen || {}).posteingang_quellen);
      if (hin && (S.info.einstellungen || {}).eingang_melden !== false) toast(hin.text, hin.kind, { label: hin.label, fn: () => oeffneZiel(hin.ziel) }, hin.ms || 12000);
    }
    if (!wasKonf && S.info.konfiguriert) await reloadAll();
    S.idxLief = !!S.info.indexiert_gerade;
    if (warLauf && !S.idxLief && S.info.konfiguriert) { await refreshFacets(); await loadDocs(true); }
    else if (!S.idxLief && S.info.konfiguriert && S.idxFertigGeladen != null && S.info.index_fertig !== S.idxFertigGeladen) {
      await refreshFacets(); await loadDocs(true);                    // 0.14.9: ein Lauf endete unbemerkt (z. B. zwischen Öffnen und erstem Abfragen)
    }
    updateIndexBanner();
    const sig = S.info.jobs.map(j => `${j.id}:${j.done}:${j.state}`).join('|');
    if (sig !== S.jobsSig) {
      const first = S.jobsSig === null;      // erst ab dem ersten Abgleich nach dem Start (0.2.35: „keine Aufträge“ zählte fälschlich als „noch nie abgeglichen“ – der erste Import der Sitzung aktualisierte die Liste nicht)
      S.jobsSig = sig;
      const grew = S.info.jobs.some(j => { const o = before.find(b => b.id === j.id); return !o || o.done !== j.done || o.state !== j.state; });
      if (!first && grew) { await refreshFacets(); if (!S.dirty || true) await loadDocs(true); }
      renderJobsBody();
    }
    if (S.info.eingang && S.info.eingang.aktiv !== !!document.querySelector('.pill')) renderTools();
    if ((S.info.scans || []).some(s => s.status !== 'laeuft')) scanOeffnen('hintergrundPruefen', S.info.scans);   // 0.14.8: Scan im Hintergrund fertig
  } catch (e) {
    S.lost++; renderStatus();
    if (netzFehler(e) && await pruefeEnde()) return;           // 0.6.1: Programm beendet → nicht weiter abfragen
  }
  const busy = S.info && (S.info.indexiert_gerade || (S.info.sicherung && S.info.sicherung.laeuft) || S.info.jobs.some(j => j.state === 'wartet' || j.state === 'laeuft')
    || (S.info.scans || []).some(s => s.status === 'laeuft'));
  const autoRep = S.info ? (S.info.wiederhergestellt || []).filter(d => d.automatisch) : [];
  if (autoRep.length > (S.repGemeldet || 0)) {     // 0.2.42: nur automatisch (beim Start) wiederhergestellte melden
    const n = autoRep.length;
    S.repGemeldet = n;
    toast(tx('ff5.wiederhergestellt', { n }), 'ok', { label: tx('br.11'), fn: () => openReparatur() }, 15000);
  }
  setTimeout(pollState, busy ? 1500 : 5000);
}

/* 0.7.0: Klick auf eine Meldung am Symbol öffnet das Fenster mit Ziel (/?t=…&ziel=… → /#ziel) */
function oeffneZiel(ziel) {
  if (!S.info || !S.info.konfiguriert) return;
  if (ziel === 'posteingang' || ziel === 'neu') {
    clearFilters();
    if (ziel === 'posteingang') S.f.pruefen = true;
    else { S.f.neu = true; S.sortAlt = { sort: S.sort, desc: S.desc, user: S.sortUser }; S.sort = 'importiert'; S.desc = true; S.sortUser = true; }
    S.active = null; S.meta = null; renderDetail(); loadDocs(true);
  } else if (ziel === 'sicherung') openSicherung();
  else if (ziel === 'auftraege') openJobs();
}
/* 0.10.3: Dokument-Link in Listen innerhalb von Fenstern: Klick öffnet das Dokument in einem neuen Tab (Fenster bleibt offen),
   „In neuem Tab öffnen“ (rechte Maustaste) landet über #doc=… beim selben Dokument. */
function docLink(d) {
  const href = location.pathname + location.search + '#doc=' + encodeURIComponent(d.id);
  return h('a', { href, target: '_blank', rel: 'noopener', title: tx('br.12'), onclick: ev => {
    if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button) return;          // Browser macht es selbst
    ev.preventDefault();
    window.open(href, '_blank', 'noopener');
  } }, d.titel || d.id);
}
function dokumentAusAdresse() {
  const m = /^#doc=(.+)$/.exec(location.hash || '');
  if (!m) return '';
  try { history.replaceState(null, '', location.pathname + location.search); } catch (e) { /* */ }
  try { return decodeURIComponent(m[1]); } catch (e) { return ''; }
}
function zielAusAdresse() {
  const ziel = (location.hash || '').replace(/^#/, '');
  if (!['posteingang', 'neu', 'sicherung', 'auftraege'].includes(ziel)) return '';
  try { history.replaceState(null, '', location.pathname); } catch (e) { /* */ }
  return ziel;
}

async function boot() {
  try {
    await refreshState();
    applyLayout();
    applyAnsicht();
    makeSplitter('split', '', 'layout_seite', $('#sp1'));
    makeSplitter('split', '', 'layout_detail', $('#sp2'));
    renderTools();
    renderDetail();
    if (S.info.browser_start && S.info.browser_start.hinweis) toast(S.info.browser_start.hinweis, 'err', null, 15000);
    if (!S.info.konfiguriert) { openSetup(); } else { await reloadAll(); refreshUndo(); }
    const dokId = dokumentAusAdresse();
    const ziel = zielAusAdresse();
    if (ziel) oeffneZiel(ziel);
    if (dokId && S.info.konfiguriert) selectDoc(dokId);
    S.zielNr = (S.info.ziel_wunsch || {}).nr || 0;                   // 0.9.18: ältere Wünsche nicht erneut ausführen
    S.jobsSig = S.info.jobs.map(j => `${j.id}:${j.done}:${j.state}`).join('|');
    S.eingangGemeldet = new Set(S.info.jobs.filter(j => j.art === 'eingang' && j.state !== 'wartet' && j.state !== 'laeuft').map(j => j.id));   // 0.9.16: schon Fertiges nicht erneut melden
  } catch (e) { document.body.prepend(h('div', { class: 'note err' }, tx('br.14') + e.message)); }
  $('#q').addEventListener('input', e => onQuery(e.target.value));
  $('#qbereich').addEventListener('change', e => { S.bereich = e.target.value; if (S.q.trim()) loadDocs(true); else sucheMarkieren(); });
  $('#qleer').addEventListener('click', () => { sucheLeeren(); $('#q').focus(); });
  $('#q').addEventListener('keydown', e => { if (e.key === 'Enter') { setQuery(e.target.value); } });
  setInterval(() => { if (!S.ende) post('/api/ping').catch(e => { if (netzFehler(e)) pruefeEnde(); }); }, 10000);
  post('/api/ping').catch(() => {});
  setTimeout(pollState, 1500);
}
window.addEventListener('pagehide', () => { try { navigator.sendBeacon('/api/bye', new Blob(['{}'], { type: 'application/json' })); } catch (e) { /* */ } });
window.addEventListener('beforeunload', e => { if (S.dirty) { e.preventDefault(); e.returnValue = ''; } });
boot();
})();
