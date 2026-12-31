#!/usr/bin/env python3
"""Lomo de CD: fondo negro, PONGA y JASTA en blanco y la referencia en Montserrat.

    python3 lomo.py ANCHO_MM LARGO_MM salida [referencia] [ppp]

Escribe salida-horizontal.png (para leerlo) y salida-vertical.png (girado 90 grados en
sentido horario: se lee de arriba abajo, que es como va montado el lomo de un CD).
El PNG mide exactamente el lomo, sin sangre: en la maqueta el negro debe seguir hacia fuera.
"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

AQUI = os.path.dirname(os.path.abspath(__file__))
PONGA = os.path.join(AQUI, '..', 'logo-ponga', 'ponga-blanco-300ppp.png')
JASTA = os.path.join(AQUI, 'jasta-blanco.png')
FUENTE = os.path.join(AQUI, 'Montserrat-MediumItalic.ttf')

ALTO_ROTULO = 0.46      # altura de las letras de PONGA y JASTA, como fraccion del ancho del lomo
ALTO_NUMERO = 0.60      # altura de mayuscula de la referencia, como fraccion de la de los rotulos
EXTREMOS_MM = 6.0       # margen en cada punta del lomo
TRACKING = 0.06         # espaciado extra de la referencia, en em
SS = 8                  # sobremuestreo

def alfa(ruta):
    a = np.asarray(Image.open(ruta).convert('RGBA'))[..., 3]
    ys, xs = np.nonzero(a > 8)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

def cuerpo(a):
    """Filas (arriba, abajo) de las letras, sin contar la dieresis de la O."""
    etiq, n = ndi.label(a > 127)
    cajas = ndi.find_objects(etiq)
    area = ndi.sum(a > 127, etiq, range(1, n + 1))
    letras = [c for c, ar in zip(cajas, area) if ar > 0.2 * np.median(area)]
    return min(c[0].start for c in letras), max(c[0].stop for c in letras)

def escalar(a, factor):
    im = Image.fromarray(a)
    return np.asarray(im.resize((max(1, round(im.width * factor)), max(1, round(im.height * factor))), Image.LANCZOS))

def texto(cadena, alto_mayus_px):
    """Texto en Montserrat con la altura de mayuscula pedida; devuelve su alfa recortado a la caja de mayusculas."""
    f = ImageFont.truetype(FUENTE, 1000)
    caja = f.getbbox('H')
    f = ImageFont.truetype(FUENTE, 1000.0 * alto_mayus_px / (caja[3] - caja[1]))
    extra = TRACKING * f.size
    ancho = sum(f.getlength(c) for c in cadena) + extra * (len(cadena) - 1)
    caja = f.getbbox('H')
    im = Image.new('L', (int(ancho + f.size), int(f.size * 2)), 0)
    d, x = ImageDraw.Draw(im), f.size * 0.4
    for c in cadena:
        d.text((x, f.size * 0.4), c, font=f, fill=255)
        x += f.getlength(c) + extra
    a = np.asarray(im)
    xs = np.flatnonzero(a.any(0))
    y0 = int(round(f.size * 0.4 + caja[1]))
    return a[y0:y0 + int(round(alto_mayus_px)), xs.min():xs.max() + 1]

def main(ancho_mm, largo_mm, salida, referencia='CDA007926', ppp=300):
    ancho_mm, largo_mm, ppp = float(ancho_mm), float(largo_mm), int(ppp)
    w, h = round(largo_mm / 25.4 * ppp), round(ancho_mm / 25.4 * ppp)     # en horizontal
    W, H, mm = w * SS, h * SS, ppp / 25.4 * SS
    lienzo = np.zeros((H, W), np.float32)
    alto = ALTO_ROTULO * ancho_mm * mm
    y_base = (H + alto) / 2.0                                              # pie de las letras

    def pegar(a, x, y):
        x, y = int(round(x)), int(round(y))
        lienzo[y:y + a.shape[0], x:x + a.shape[1]] = np.maximum(lienzo[y:y + a.shape[0], x:x + a.shape[1]], a)

    # PONGA: al principio del lomo; la altura se mide sobre las letras (la dieresis sobresale)
    p = alfa(PONGA)
    arriba, abajo = cuerpo(p)
    k = alto / (abajo - arriba)
    pegar(escalar(p, k), EXTREMOS_MM * mm, y_base - abajo * k)
    # JASTA: centrado
    j = alfa(JASTA)
    j = escalar(j, alto / j.shape[0])
    pegar(j, (W - j.shape[1]) / 2.0, y_base - j.shape[0])
    # referencia: al final, centrada en altura
    t = texto(referencia, ALTO_NUMERO * alto)
    pegar(t, W - EXTREMOS_MM * mm - t.shape[1], (H - t.shape[0]) / 2.0)

    gris = lienzo.reshape(h, SS, w, SS).mean((1, 3)).round().astype(np.uint8)
    horizontal = Image.fromarray(gris).convert('RGB')
    horizontal.save(salida + '-horizontal.png', dpi=(ppp, ppp))
    horizontal.rotate(-90, expand=True).save(salida + '-vertical.png', dpi=(ppp, ppp))
    print('%s: lomo de %.1f x %.1f mm -> %dx%d px a %d ppp | rotulos %.2f mm de alto, referencia %.2f mm (%.1f pt)'
          % (salida, ancho_mm, largo_mm, h, w, ppp, ALTO_ROTULO * ancho_mm,
             ALTO_NUMERO * ALTO_ROTULO * ancho_mm, ALTO_NUMERO * ALTO_ROTULO * ancho_mm / 0.7 / 25.4 * 72))

if __name__ == '__main__':
    main(*sys.argv[1:6])
