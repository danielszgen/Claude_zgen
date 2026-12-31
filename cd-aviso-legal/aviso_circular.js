// Texto curvado siguiendo el borde de un CD, en PNG transparente al tamano real del disco.
//   node aviso_circular.js "texto" salida.png [color] [ppp]
// El lienzo mide exactamente el diametro del CD (120 mm) y el texto queda centrado arriba, con
// la base de las letras hacia el centro, asi que basta con centrar la capa sobre el disco y
// girarla hasta donde se quiera.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const DIAMETRO_MM = 120;   // diametro del CD
const RADIO_MM = 56.6;     // radio de la linea base del texto (letras de ~1,4 mm, a ~1,9 mm del borde)
const CUERPO_PT = 5.5;     // cuerpo de letra
const TRACKING = 0.02;     // espaciado entre letras, en em

(async () => {
  const [texto, salida, color = '#ffffff', ppp = '300'] = process.argv.slice(2);
  const px = mm => mm / 25.4 * +ppp;
  const lado = Math.round(px(DIAMETRO_MM)), c = lado / 2, r = px(RADIO_MM);
  const cuerpo = CUERPO_PT / 72 * +ppp;
  const fuente = fs.readFileSync(path.join(__dirname, 'SourceSans3-Regular.ttf')).toString('base64');
  const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  // circunferencia completa recorrida en sentido horario empezando abajo: su punto medio es arriba
  const d = `M ${c} ${c + r} A ${r} ${r} 0 1 1 ${c} ${c - r} A ${r} ${r} 0 1 1 ${c} ${c + r}`;
  const html = `<html><head><style>
    @font-face { font-family: Aviso; src: url(data:font/ttf;base64,${fuente}); }
    body { margin: 0; background: transparent; }
    text { font-family: Aviso; font-size: ${cuerpo}px; letter-spacing: ${TRACKING}em; fill: ${color}; }
  </style></head><body>
  <svg xmlns="http://www.w3.org/2000/svg" width="${lado}" height="${lado}" viewBox="0 0 ${lado} ${lado}">
    <path id="borde" d="${d}" fill="none"/>
    <text text-anchor="middle"><textPath href="#borde" startOffset="50%">${esc(texto)}</textPath></text>
  </svg></body></html>`;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: lado, height: lado }, deviceScaleFactor: 1 });
  await page.setContent(html);
  await page.evaluate(() => document.fonts.ready);
  const info = await page.evaluate(() => {
    const t = document.querySelector('text');
    return { largo: t.getComputedTextLength(), fuente: document.fonts.check('10px Aviso') };
  });
  await page.screenshot({ path: salida, omitBackground: true, clip: { x: 0, y: 0, width: lado, height: lado } });
  await browser.close();
  const arco = info.largo / r * 180 / Math.PI;
  console.log(`${salida}: ${lado}x${lado} px a ${ppp} ppp; texto de ${(info.largo / +ppp * 25.4).toFixed(1)} mm, ${arco.toFixed(0)} grados de arco; fuente cargada: ${info.fuente}`);
})();
