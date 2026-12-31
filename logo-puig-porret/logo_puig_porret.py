#!/usr/bin/env python3
"""Reconstruye el logo Institució Puig-Porret en vectorial, sin fondo y con los textos en blanco.

    python3 logo_puig_porret.py logo.jpg carpeta_salida

El original son tres tintas planas (morado, naranja claro y el blanco del papel) en un JPEG de
1369 px con bastante ruido de compresion. Pasos:
  1. cada pixel se descompone en la mezcla de las tres tintas (cobertura por tinta);
  2. las coberturas se suavizan y se umbralizan en mascaras limpias, zona por zona;
  3. cada mascara se vectoriza con potrace (rectas y curvas de Bezier), lo que elimina el
     ondulado del JPEG y deja un contorno independiente de la resolucion;
  4. se escribe un SVG por version y se pasa a PNG transparente a 300 ppp.
El papel es transparente. El emblema conserva sus colores (sus zonas blancas son huecos) y en
los textos y filetes el morado pasa a blanco puro.
Versiones: texto-blanco (sin la sombra naranja de las letras), texto-blanco-con-sombra y
color-original (para comprobar la fidelidad con el JPEG).
"""
import os
import subprocess
import sys
import numpy as np
import potrace
from PIL import Image
from scipy import ndimage as ndi

ESCALA_PNG = 4      # ampliacion del PNG respecto al original
BORDE = 0.8         # la capa inferior se retira esto (px del original) bajo los bordes libres
MARCO = 6           # pixeles repetidos alrededor para que lo que toca el borde salga recto
BLANCO = '#ffffff'
# (ampliacion a la que se vectoriza, suavizado previo en px del original) por zona. A tamano
# original potrace endereza mejor el ruido del JPEG; la linea pequena necesita mas detalle.
AJUSTE = {'emblema': (1, 0.6), 'titulo': (1, 0.6), 'subtitulo': (2, 0.8)}

def tintas(a):
    mn = a.min(-1)
    morado = np.median(a[(a[..., 1] < 40) & (a[..., 0] > 90)], axis=0)
    naranja = np.median(a[(a[..., 0] > 235) & (a[..., 2] < 150) & (a[..., 1] > 160)], axis=0)
    papel = np.median(a[mn > 240], axis=0)
    return morado, naranja, papel

def desmezcla(a, morado, naranja, papel):
    M = np.stack([morado - papel, naranja - papel], 1)
    w = np.clip((a - papel) @ np.linalg.pinv(M).T, 0, 1)
    return w / np.maximum(w.sum(-1, keepdims=True), 1.0)

def ampliar(m, k, sigma):
    m = np.pad(m, MARCO, mode='edge').astype(np.float32)
    im = Image.fromarray(m).resize((m.shape[1] * k, m.shape[0] * k), Image.BICUBIC)
    return ndi.gaussian_filter(np.asarray(im), sigma * k)

def trazar(mask, k, dy):
    """Mascara booleana (ampliada k veces y con marco) -> trozo de atributo d de un <path> SVG
    en coordenadas del original; dy es la fila del original donde empieza la zona."""
    if not mask.any():
        return ''
    # la biblioteca traza lo oscuro (False), asi que se le pasa la mascara invertida
    curvas = potrace.Bitmap(~mask).trace(turdsize=3 * k * k, alphamax=1.0, opttolerance=0.4)
    f = lambda p: '%.2f,%.2f' % (p.x / k - MARCO, p.y / k - MARCO + dy)
    d = []
    for c in curvas:
        d.append('M' + f(c.start_point))
        for s in c.segments:
            if s.is_corner:
                d.append('L%s L%s' % (f(s.c), f(s.end_point)))
            else:
                d.append('C%s %s %s' % (f(s.c1), f(s.c2), f(s.end_point)))
        d.append('Z')
    return ' '.join(d)

def zona(pesos, y0, y1, k, sigma):
    """Vectoriza las filas y0..y1: devuelve (capa inferior, morado)."""
    wm, wn = ampliar(pesos[y0:y1, :, 0], k, sigma), ampliar(pesos[y0:y1, :, 1], k, sigma)
    tinta = (wm + wn) > 0.5                       # cualquier tinta (no papel)
    es_m = tinta & (wm >= wn)                     # morado
    # capa inferior: el naranja mas el morado que no esta en un borde libre; asi el color de
    # debajo nunca asoma como un filo alrededor de lo que se pinta encima
    debajo = tinta & ~(es_m & (ndi.distance_transform_edt(tinta) < BORDE * k))
    return trazar(debajo, k, y0), trazar(es_m, k, y0)

def fila_en_blanco(pesos, a, b):
    filas = np.flatnonzero(~(pesos.sum(-1) > 0.5).any(1)[a:b]) + a
    return int(filas[len(filas) // 2])

def svg(w, h, capas):
    cuerpo = '\n'.join('  <path fill="%s" fill-rule="evenodd" d="%s"/>' % (col, d) for d, col in capas if d)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">\n%s\n</svg>\n'
            % (w, h, w, h, cuerpo))

def main(src, outdir):
    a = np.asarray(Image.open(src).convert('RGB')).astype(np.float32)
    h, w = a.shape[:2]
    morado, naranja, papel = tintas(a)
    print('tintas: morado', morado, 'naranja', naranja, 'papel', papel)
    pesos = desmezcla(a, morado, naranja, papel)
    c1 = fila_en_blanco(pesos, 200, 330)          # entre el emblema y el titulo
    c2 = fila_en_blanco(pesos, 395, 440)          # entre el titulo y la linea pequena
    print('zonas del original: emblema 0-%d, titulo %d-%d, subtitulo %d-%d' % (c1, c1, c2, c2, h))
    emb = zona(pesos, 0, c1, *AJUSTE['emblema'])
    tit = zona(pesos, c1, c2, *AJUSTE['titulo'])
    sub = zona(pesos, c2, h, *AJUSTE['subtitulo'])
    d = {'emb_debajo': emb[0], 'emb_morado': emb[1],
         'txt_debajo': tit[0] + ' ' + sub[0], 'txt_morado': tit[1] + ' ' + sub[1]}
    col_m = '#%02x%02x%02x' % tuple(int(round(v)) for v in morado)
    col_n = '#%02x%02x%02x' % tuple(int(round(v)) for v in naranja)
    emblema = [(d['emb_debajo'], col_n), (d['emb_morado'], col_m)]
    versiones = {
        'texto-blanco': emblema + [(d['txt_morado'], BLANCO)],
        'texto-blanco-con-sombra': emblema + [(d['txt_debajo'], col_n), (d['txt_morado'], BLANCO)],
        'color-original': emblema + [(d['txt_debajo'], col_n), (d['txt_morado'], col_m)],
    }
    os.makedirs(outdir, exist_ok=True)
    aqui = os.path.dirname(os.path.abspath(__file__))
    for nombre, capas in versiones.items():
        base = os.path.join(outdir, 'institucio-puig-porret-%s' % nombre)
        with open(base + '.svg', 'w') as f:
            f.write(svg(w, h, capas))
        subprocess.run(['node', os.path.join(aqui, 'rasterizar.js'), base + '.svg', base + '.png',
                        str(w), str(h), str(ESCALA_PNG)], check=True)
        im = Image.open(base + '.png').convert('RGBA')
        im.save(base + '.png', dpi=(300, 300), optimize=True)
        print('%s.png: %dx%d px, %.1f x %.1f cm a 300 ppp' % (base, im.width, im.height,
              im.width / 300 * 2.54, im.height / 300 * 2.54))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
