#!/usr/bin/env python3
"""Reconstruye el rotulo PÖNGA (claro sobre fondo oscuro, muy pequeno) como PNG blanco con
transparencia a gran tamano.

    python3 logo_blanco_ponga.py recorte.png salida.png

El original mide unos 350 px de ancho, asi que no basta con ampliarlo: se amplia la luminancia,
se suaviza y se umbraliza para obtener un contorno limpio (las formas son redondeadas, por lo
que el contorno reconstruido sigue al original), y despues se reduce a la mitad para que el
borde quede suavizado. Blanco puro, recortado al contenido y marcado a 300 ppp.
"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ESCALA = 12         # ampliacion final respecto al original
SUPER = 2           # sobremuestreo para el suavizado del borde
SIGMA = 0.55        # suavizado del contorno, en pixeles del original
MARGEN = 60         # pixeles transparentes alrededor del rotulo (ya ampliado)

def main(src, out):
    im = Image.open(src).convert('RGB')
    lum = np.asarray(im.convert('L')).astype(np.float32)
    fondo, tinta = np.percentile(lum, 50), np.median(lum[lum > 200])
    cob = np.clip((lum - fondo) / (tinta - fondo), 0, 1)          # cobertura 0..1
    k = ESCALA * SUPER
    big = Image.fromarray(cob).resize((im.width * k, im.height * k), Image.BICUBIC)
    big = ndi.gaussian_filter(np.asarray(big), SIGMA * k)
    forma = big > 0.5
    # quita motas del fondo y rellena los puntos de la dieresis (en el original son anillos)
    etiquetas, n = ndi.label(forma)
    area = ndi.sum(forma, etiquetas, np.arange(1, n + 1))
    forma &= ~np.isin(etiquetas, 1 + np.flatnonzero(area < (3 * k) ** 2))
    etiquetas, n = ndi.label(forma)
    area = ndi.sum(forma, etiquetas, np.arange(1, n + 1))
    for i in np.flatnonzero(area < (12 * k) ** 2):                # componentes pequenas: puntos
        comp = etiquetas == i + 1
        forma |= ndi.binary_fill_holes(comp)
    h, w = forma.shape
    alfa = forma.reshape(h // SUPER, SUPER, w // SUPER, SUPER).mean((1, 3))
    alfa = ndi.gaussian_filter(alfa, 0.6)                          # borde suavizado de ~1 px
    alfa[alfa < 0.004] = 0
    ys, xs = np.nonzero(alfa > 0)
    y0, y1 = max(ys.min() - MARGEN, 0), min(ys.max() + 1 + MARGEN, alfa.shape[0])
    x0, x1 = max(xs.min() - MARGEN, 0), min(xs.max() + 1 + MARGEN, alfa.shape[1])
    alfa = alfa[y0:y1, x0:x1]
    rgba = np.full(alfa.shape + (4,), 255, np.uint8)
    rgba[..., 3] = np.rint(np.clip(alfa, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgba, 'RGBA').save(out, dpi=(300, 300), optimize=True)
    print('%s: %dx%d px, %.1f x %.1f cm a 300 ppp' % (out, rgba.shape[1], rgba.shape[0],
          rgba.shape[1] / 300 * 2.54, rgba.shape[0] / 300 * 2.54))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
