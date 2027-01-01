/* Babierlos – Handy-Übergabe (seit 1.11.0, Oberfläche zum optionalen Modul).
   Wird nur geladen, wenn „Vom Handy“ gedrückt wird (siehe handyOeffnen in app.js).
   Benutzt die Bausteine aus app.js: h, icon, openDialog, confirmBox, api, post, fail, refreshState, tx, txn. */
'use strict';
(() => {
const { h, icon, openDialog, confirmBox, api, post, fail, refreshState, tx, txn } = window.BB;   // Bausteine aus app.js

const zeitText = s => Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');

/* Das QR-Bild kommt als SVG-Text vom Programm; als Bild-Adresse eingesetzt, nie als Seitenteil (kein Skript möglich). */
const qrBild = svg => h('img', { class: 'handy-qr', alt: tx('handy.qr_alt'), src: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg) });

/* Vorab nicht möglich: kurzer Dialog mit der Meldung des Programms */
function vorabDialog(v) {
  const aus = v.grund === 'off';
  const dlg = openDialog({
    title: tx('handy.titel'), icon: 'cloud', color: 'blue', cls: 'narrow',
    body: h('div', {}, h('div', { class: aus ? 'note info' : 'note err' }, v.meldung)),
    footer: [
      aus ? h('button', { class: 'btn primary', onclick: async () => {
        try {
          await post('/api/settings', { handy_aktiv: true });
          await refreshState();
          dlg.close();
          await openHandy();
        } catch (er) { fail(er); }
      } }, icon('check', 'sm'), tx('handy.vorab_einschalten')) : null,
      h('button', { class: 'btn', onclick: () => dlg.close() }, tx('dlg.schliessen')),
    ],
  });
}

/* Hilfetext „Es klappt nicht?“ (eingeklappt) */
const hilfe = () => h('details', { class: 'scan-mehr' }, h('summary', {}, tx('handy.hilfe_titel')),
  h('p', { class: 'hint' }, tx('handy.hilfe_netz')), h('p', { class: 'hint' }, tx('handy.hilfe_firewall')), h('p', { class: 'hint' }, tx('handy.hilfe_vpn')));

/* Schritt für Schritt am PC: Schritte und Erklärung der Warnseite */
const anleitung = () => h('div', { class: 'handy-schritte' },
  h('ol', {}, [tx('handy.schritt1'), tx('handy.schritt2'), tx('handy.schritt_ausweg'), tx('handy.schritt3'), tx('handy.schritt4')].map(t => h('li', {}, t))),
  h('div', { class: 'note info' }, h('b', {}, tx('handy.warn_titel')), h('p', {}, tx('handy.warn_erklaerung')),
    h('ul', {}, h('li', {}, tx('handy.warn_android')), h('li', {}, tx('handy.warn_iphone'))),
    h('p', { class: 'hint' }, tx('handy.warn_abweichung'))));

async function openHandy() {
  // 21.12.2026: Das Fenster erscheint sofort mit „wird vorbereitet …“; Vorprüfung und Start (Netzadressen, Zertifikat)
  // können unter Windows einige Sekunden dauern.
  let timer = null;
  let beendet = false;
  let vorbereitung = true;
  let geschlossen = false;               // Fenster während der Vorbereitung geschlossen: dann nichts mehr starten
  const bitteWarten = () => h('p', { class: 'handy-warten' }, icon('refresh', 'c-blue spin'), ' ', tx('handy.vorbereiten'));
  const inhalt = h('div', {}, bitteWarten());
  const fuss = h('div', { style: 'display:contents' });
  const dlg = openDialog({
    title: tx('handy.titel'), icon: 'cloud', color: 'blue', cls: 'narrow', klickDaneben: false,
    onclose: () => { geschlossen = true; clearInterval(timer); if (!beendet && !vorbereitung) post('/api/handy/stop').catch(() => {}); },
    body: inhalt, footer: fuss,
  });
  let v;
  try { v = await api('/api/handy/vorab'); } catch (er) { beendet = true; dlg.close(); fail(er); return; }
  if (geschlossen) return;
  if (!v.bereit) { beendet = true; dlg.close(); vorabDialog(v); return; }
  vorbereitung = false;
  let adresse = v.adressen[0];

  // replaceChildren(null) schreibt das Wort „null“ ins Fenster: leere Stellen vorher aussortieren
  const ersetze = (el, ...kinder) => el.replaceChildren(...kinder.filter(k => k !== null && k !== undefined && k !== false));

  const zeigeEnde = st => {
    clearInterval(timer);
    beendet = true;
    const n = st.dateien || 0;
    const text = st.grund === 'fertig' ? (n > 0 ? txn('handy.ende_fertig', n) : tx('handy.ende_fertig_leer'))
      : st.grund === 'abgelaufen' ? tx('handy.ende_abgelaufen')
      : st.grund === 'gesperrt' ? tx('handy.ende_gesperrt') : tx('handy.ende_beendet');
    const gut = st.grund === 'fertig' && n > 0;
    ersetze(inhalt, h('div', { class: gut ? 'note ok' : 'note' }, text));
    ersetze(fuss,
      st.grund === 'fertig' ? null : h('button', { class: 'btn', onclick: () => { beendet = false; starten(); } }, icon('refresh', 'sm'), tx('handy.neu_starten')),
      h('button', { class: 'btn primary', onclick: () => dlg.close() }, tx('dlg.schliessen')));
  };

  const beenden = async () => {
    let st = {};
    try { st = await api('/api/handy/status'); } catch (_e) { /* Dienst weg: nichts zu fragen */ }
    if (st.aktiv && st.zaehler > 0) {
      const ok = await confirmBox({ title: tx('handy.beenden_frage_titel'), text: tx('handy.beenden_frage', { n: st.zaehler }),
        ok: tx('handy.beenden_ok'), cancel: tx('handy.weitermachen') });
      if (!ok) return;
    }
    try { await post('/api/handy/stop'); } catch (er) { fail(er); }
    dlg.close();
  };

  const zeichne = start => {
    const zaehler = h('div', { class: 'handy-zaehler' }, txn('handy.empfangen', 0));
    const rest = h('div', { class: 'hint' }, '');
    const abbr = h('div', { class: 'hint' }, '');
    const wahl = v.adressen.length > 1 ? h('div', { class: 'handy-wahl' }, h('p', { class: 'hint' }, tx('handy.adresse_waehlen')),
      h('select', { class: 'input', 'aria-label': tx('handy.adresse_waehlen'), onchange: async e => { adresse = e.target.value; await neuStart(); } },
        v.adressen.map(a => h('option', { value: a, selected: a === adresse }, a)))) : null;
    ersetze(inhalt,
      h('div', { class: 'handy-kopf' }, qrBild(start.qr_svg),
        h('div', {}, zaehler, rest, h('p', { class: 'hint' }, tx('handy.link_text')), h('code', { class: 'handy-url' }, start.url))),
      wahl,
      h('div', { class: 'note info handy-dateiarten' }, h('p', {}, h('b', {}, tx('handy.dateiarten_titel')), ' ', tx('handy.dateiarten'))),
      h('div', { class: 'note info handy-vorwarnung' }, h('p', {}, tx('handy.vorwarnung'))),
      anleitung(), hilfe(),
      h('details', { class: 'scan-mehr' }, h('summary', {}, tx('handy.fortgeschritten')),
        h('p', { class: 'hint' }, tx('handy.fingerabdruck')), h('code', { class: 'handy-fp' }, start.fingerabdruck || ''), abbr));
    ersetze(fuss, h('button', { class: 'btn', onclick: beenden }, icon('x', 'sm'), tx('handy.beenden')));
    clearInterval(timer);
    const abfrage = async () => {
      let st;
      try { st = await api('/api/handy/status'); } catch (_e) { return; }
      if (!st.aktiv) { zeigeEnde(st); return; }
      zaehler.textContent = txn('handy.empfangen', st.zaehler || 0);
      rest.textContent = tx('handy.rest', { zeit: zeitText(st.verbleibend || 0) });
      abbr.textContent = st.tls_abbrueche ? tx('handy.abgebrochen_n', { n: st.tls_abbrueche }) : '';
    };
    timer = setInterval(abfrage, 1500);
    abfrage();
  };

  const starten = async () => {
    try {
      const start = await post('/api/handy/start', { adresse });
      if (geschlossen) { post('/api/handy/stop').catch(() => {}); return; }   // während des Starts geschlossen
      zeichne(start);
    } catch (er) { dlg.close(); fail(er); }
  };
  const neuStart = async () => {
    clearInterval(timer);
    ersetze(inhalt, bitteWarten());                       // Adresswechsel: neuer Start dauert wieder einen Moment
    try { await post('/api/handy/stop'); } catch (_e) { /* schon beendet */ }
    await starten();
  };
  await starten();
}

window.BBHandy = { openHandy };
})();
