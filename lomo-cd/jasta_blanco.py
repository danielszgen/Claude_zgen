#!/usr/bin/env python3
"""Rotulo "JASTA" de la portada, en blanco sobre transparente (recto, sin curvar).

    python3 jasta_blanco.py portada.jpg jasta-blanco.png

Reutiliza la segmentacion y el vectorizado de ../mockup-jasta/etiqueta.py: cada letra se
reconstruye como silueta solida y se rellena a partir de su contorno vectorial.
"""
import os
import sys
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mockup-jasta'))
from etiqueta import siluetas, contornos

ESCALA = 3      # px de salida por px de portada
SS = 4          # sobremuestreo
MARGEN = 12     # px de portada alrededor del rotulo

def main(portada, salida):
    letras = [contornos(m) for m in siluetas(portada)]
    todo = np.vstack([p for le in letras for p in le])
    (x0, y0), (x1, y1) = todo.min(0) - MARGEN, todo.max(0) + MARGEN
    w, h = int(np.ceil((x1 - x0) * ESCALA)), int(np.ceil((y1 - y0) * ESCALA))
    capa = np.zeros((h * SS, w * SS), np.uint8)
    for le in letras:                                   # par-impar: respeta los ojos de las A
        una = np.zeros_like(capa)
        pts = [np.round((p - (x0, y0)) * ESCALA * SS * 16).astype(np.int32) for p in le]
        cv2.fillPoly(una, pts, 255, lineType=cv2.LINE_8, shift=4)
        capa = np.maximum(capa, una)
    alfa = capa.reshape(h, SS, w, SS).mean((1, 3)).round().astype(np.uint8)
    rgba = np.dstack([np.full((h, w, 3), 255, np.uint8), alfa])
    Image.fromarray(rgba, 'RGBA').save(salida, dpi=(300, 300))
    print('%s: %dx%d px' % (salida, w, h))

if __name__ == '__main__':
    main(*sys.argv[1:3])
