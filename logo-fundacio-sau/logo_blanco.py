#!/usr/bin/env python3
"""Convierte el logo (tinta magenta y gris sobre blanco) en un PNG blanco con transparencia.

    python3 logo_blanco.py logo.jpg salida.png

Cada pixel pasa a blanco puro y su opacidad es la cobertura de tinta del original, de modo que
los bordes conservan el suavizado. Se amplia x2, se recorta al contenido y se marca a 300 ppp.
"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ESCALA = 2          # ampliacion respecto al original
MARGEN = 40         # pixeles transparentes alrededor del logo (ya ampliado)

def main(src, out):
    im = Image.open(src).convert('RGB')
    im = im.resize((im.width * ESCALA, im.height * ESCALA), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    mn, mx = a.min(-1), a.max(-1)
    # tinta magenta (canal minimo ~0) o gris (canal minimo ~85): se decide por vecindad
    magenta = ndi.binary_dilation((mx - mn > 90) & (mn < 120), iterations=12 * ESCALA)
    gris_min = float(np.median(mn[(mx - mn < 25) & (mn < 110)]))
    tinta_min = np.where(magenta, 0.0, gris_min)
    alfa = np.clip((255.0 - mn) / (255.0 - tinta_min), 0, 1)
    # limpia el ruido JPEG del fondo y satura el interior de los trazos
    alfa = np.clip((alfa - 0.06) / (0.94 - 0.06), 0, 1)
    alfa = alfa * alfa * (3 - 2 * alfa)
    # elimina motas sueltas que no pertenecen al logo
    etiquetas, n = ndi.label(alfa > 0.02)
    if n:
        peso = ndi.sum(alfa, etiquetas, np.arange(1, n + 1))
        alfa[np.isin(etiquetas, 1 + np.flatnonzero(peso < 30 * ESCALA * ESCALA))] = 0
    ys, xs = np.nonzero(alfa > 0)
    y0, y1 = max(ys.min() - MARGEN, 0), min(ys.max() + 1 + MARGEN, alfa.shape[0])
    x0, x1 = max(xs.min() - MARGEN, 0), min(xs.max() + 1 + MARGEN, alfa.shape[1])
    alfa = alfa[y0:y1, x0:x1]
    rgba = np.full(alfa.shape + (4,), 255, np.uint8)
    rgba[..., 3] = np.rint(alfa * 255).astype(np.uint8)
    Image.fromarray(rgba, 'RGBA').save(out, dpi=(300, 300), optimize=True)
    print('%s: %dx%d px, %.1f x %.1f cm a 300 ppp' % (out, rgba.shape[1], rgba.shape[0],
          rgba.shape[1] / 300 * 2.54, rgba.shape[0] / 300 * 2.54))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
