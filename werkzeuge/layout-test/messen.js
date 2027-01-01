const { chromium } = require('playwright');
const fs = require('fs');
// Babierlos – misst, ob die Spalte „Angaben“ in der Vier-Spalten-Ansicht bei verschiedenen Fensterbreiten im Bild bleibt.
// Aufruf: node messen.js <pfad/zur/app.css>   (Node.js und Playwright nötig; nur für die Entwicklung, nicht für den Betrieb)
const css = require('path').resolve(process.argv[2]);
const html = (inline) => `<!doctype html><html><head><meta charset=utf-8><link rel=stylesheet href="file://${css}"></head><body>
<header class="top" id="top"></header>
<div class="main" id="main" data-ansicht="vier" style="${inline}">
<aside id="side" class="side">Filter</aside><div id="sp1" class="split"></div><section id="list" class="list">Liste</section><div id="sp2" class="split"></div>
<section id="detail" class="detail"><div id="dhead">Kopf</div><div id="dframe"><div class="viewer">Vorschau</div><div class="vsplit"></div></div><div class="dsplit"></div><div id="dbody"><div>Angaben</div></div></section></div>
<footer class="status" id="status">x</footer></body></html>`;
(async () => {
  const b = await chromium.launch(); const out = [];
  for (const inline of ['', '--w-detail:900px', '--w-detail:700px;--w-vorschau:520px', '--w-vorschau:700px']) {
    for (const w of [1500, 1300, 1200, 1100, 1010, 950, 900]) {
      const p = await b.newPage({ viewport: { width: w, height: 800 } });
      const sp = require('path').join(require('os').tmpdir(), 'bb_seite.html'); fs.writeFileSync(sp, html(inline)); await p.goto('file://' + sp); await p.waitForTimeout(50);
      const r = await p.evaluate(() => { const q = s => document.querySelector(s).getBoundingClientRect(); const d = q('#dbody'); return { right: Math.round(d.right), left: Math.round(d.left), w: Math.round(d.width), list: Math.round(q('#list').width), vis: getComputedStyle(document.querySelector('#dbody')).display, scrollW: document.documentElement.scrollWidth }; });
      out.push(`${inline || 'Standard'} | Fenster ${w}: Angaben x ${r.left}-${r.right} (Breite ${r.w}), Liste ${r.list}, Seitenbreite ${r.scrollW} ${r.right > w || r.scrollW > w ? '  <-- ABGESCHNITTEN' : ''}`);
      await p.close();
    }
  }
  console.log(out.join('\n')); await b.close();
})();
