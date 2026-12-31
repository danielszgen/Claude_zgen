// Convierte un SVG en PNG con fondo transparente:  node rasterizar.js entrada.svg salida.png ancho alto escala
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [svg, png, w, h, s] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: +s });
  await page.setContent('<html><body style="margin:0;background:transparent">' + fs.readFileSync(svg, 'utf8') + '</body></html>');
  await page.screenshot({ path: png, omitBackground: true, clip: { x: 0, y: 0, width: +w, height: +h } });
  await browser.close();
})();
