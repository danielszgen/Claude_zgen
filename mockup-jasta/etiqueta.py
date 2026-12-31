#!/usr/bin/env python3
"""Etiqueta interior del CD "JASTA": aros blancos muy finos y la palabra curvada, sobre la textura.

    python3 etiqueta.py cd.png portada.jpg cd_etiqueta.png

- La textura de arena no se desenfoca ni se tapa: solo se anade blanco y un velo neutro (un
  oscurecido uniforme) dentro de la banda de la etiqueta, para que se lea como una superficie.
- La palabra es la rotulacion real de la portada: cada letra se segmenta por separado, se
  reconstruye como silueta solida, se vectoriza y se curva sobre el arco, centrada a las 12
  (la misma orientacion que el aviso legal del borde).
- Fuera de la etiqueta no cambia ni un pixel del arte (se comprueba al final).
"""
import sys
import numpy as np
import cv2
import potrace
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.segmentation import watershed

# ---------------------------------------------------------------- geometria (en milimetros)
R_DISCO_PX = 691.0                 # radio del disco en el arte = 60 mm
MM = R_DISCO_PX / 60.0             # px por milimetro (11,52)
CENTRO = (826.5, 826.5)            # centro del disco en el arte (indices de pixel)

GROSOR = 0.24                      # grosor de los aros (imprimible: >= 0,2 mm), blanco al 100 %
R_ARO_INT = 12.50                  # aro interior: 25 mm de diametro, libre del limite del buje
R_ARO_PAR = 24.00                  # aro gemelo, por dentro del exterior
R_ARO_EXT = 24.75                  # aro exterior: borde de la etiqueta
ALTO_LETRA = 6.50                  # altura de las letras
R_BASE = (R_ARO_INT + R_ARO_PAR - ALTO_LETRA) / 2.0   # linea base: mismo margen a ambos aros
ABANICO = 0.75                     # parte del abanico polar que se aplica al ancho de cada letra
#                                    (1 = polar puro; menos = los pies no se estrechan tanto)
HUECO_MIN = 0.30                   # separacion minima entre letras vecinas, imprimible
VELO = 0.28                        # oscurecido neutro de la banda entre el aro interior y el gemelo

SS = 6                             # sobremuestreo del dibujo
ZONA = R_ARO_EXT + GROSOR / 2.0    # radio maximo que se modifica

# ---------------------------------------------------------------- titulo en la portada (1200x1200)
TITULO = (70, 105, 1170, 495)      # recorte que contiene la palabra
K = 4                              # ampliacion del recorte antes de segmentar
ALISADO = 1.0                      # suavizado de cada silueta antes de vectorizar (px de portada)
SUAVE = 6.0                        # alisado del contorno ya vectorizado, a lo largo de la curva (px)
PASO = 0.25                        # paso de muestreo de los contornos (px de portada)


def siluetas(portada):
    """Mascara solida de cada letra, de izquierda a derecha (recorte ampliado K veces)."""
    c = Image.open(portada).convert('RGB').crop(TITULO)
    c = c.resize((c.width * K, c.height * K), Image.BICUBIC)
    a = np.asarray(c).astype(np.float32)
    mx, mn = a.max(-1), a.min(-1)
    # las letras son blancas (sin saturacion) y el cielo azul: la saturacion las separa incluso
    # donde la parte baja de la letra se funde con el cielo
    sat = cv2.GaussianBlur((mx - mn) / np.maximum(mx, 1), (0, 0), K * 0.6)
    grad = np.hypot(cv2.Sobel(sat, cv2.CV_32F, 1, 0, ksize=5), cv2.Sobel(sat, cv2.CV_32F, 0, 1, ksize=5))
    # semillas seguras de letra y de cielo; la cuenca pone el borde donde el salto es mayor
    marcas = np.zeros(sat.shape, np.int32)
    marcas[ndi.binary_erosion(sat > 0.40, iterations=K * 2)] = 1
    marcas[ndi.binary_erosion(sat < 0.06, iterations=K * 2)] = 2
    marcas[0, :] = marcas[-1, :] = marcas[:, 0] = marcas[:, -1] = 1
    m = watershed(grad, marcas) == 2
    etiq, n = ndi.label(m)
    area = ndi.sum(m, etiq, range(1, n + 1))
    letras = [etiq == i + 1 for i in np.flatnonzero(area > 0.05 * area.max())]
    letras.sort(key=lambda le: np.flatnonzero(le.any(0)).mean())
    assert len(letras) == 5, 'se esperaban 5 letras y hay %d' % len(letras)
    # alisado letra a letra (asi la S y la T, casi pegadas, no se sueldan)
    return [cv2.GaussianBlur(le.astype(np.float32), (0, 0), ALISADO * K) > 0.5 for le in letras]


def alisar(p):
    """Quita la ondulacion de ~1 px que deja el fundido de la portada: remuestrea el contorno
    cerrado a paso fijo y lo filtra a lo largo de la curva. El filtro 2G - GG no encoge las
    curvas amplias de las letras (solo elimina el temblor de onda corta)."""
    q = np.vstack([p, p[:1]])
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    n = int(round(s[-1] / PASO))
    t = np.arange(n) * s[-1] / n
    q = np.stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])], 1)
    g = lambda z: ndi.gaussian_filter1d(z, SUAVE / (s[-1] / n), axis=0, mode='wrap')
    return 2.0 * g(q) - g(g(q))


def contornos(mascara):
    """Vectoriza una silueta con potrace: polilineas densas (x, y) en px de portada."""
    bm = potrace.Bitmap(~mascara)                      # potracer traza lo oscuro: se invierte
    caminos = bm.trace(turdsize=200, alphamax=1.3, opticurve=True, opttolerance=0.4)
    t = np.linspace(0, 1, 32, endpoint=False)[1:, None]
    P = lambda q: np.array([q.x, q.y], np.float64)
    polis = []
    for curva in caminos:
        p0 = P(curva.start_point)
        pts = [p0[None]]
        for s in curva.segments:
            fin = P(s.end_point)
            if s.is_corner:
                esq = P(s.c)
                pts += [p0 + (esq - p0) * t, esq[None], esq + (fin - esq) * t, fin[None]]
            else:
                c1, c2 = P(s.c1), P(s.c2)
                pts += [(1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t ** 2 * c2 + t ** 3 * fin,
                        fin[None]]
            p0 = fin
        polis.append(alisar(np.vstack(pts) / K))
    return polis


def curvar(polis, giro):
    """Deformacion polar de una letra, en mm respecto al centro del disco.
    polis: contornos (u, v) en mm; u = posicion a lo largo de la palabra, v = altura sobre la base.
    La altura pasa a radio y la posicion a angulo (0 = las 12, horario). El ancho de la letra
    crece con el radio como (r / r_medio) ** ABANICO alrededor de su propio eje radial."""
    r_medio = R_BASE + ALTO_LETRA / 2.0
    todo = np.vstack(polis)
    eje = (todo[:, 0].min() + todo[:, 0].max()) / 2.0   # eje de la letra
    fuera = []
    for p in polis:
        r = R_BASE + p[:, 1]
        ang = (eje + (p[:, 0] - eje) * (r / r_medio) ** (ABANICO - 1.0)) / r_medio + giro
        fuera.append(np.stack([r * np.sin(ang), -r * np.cos(ang)], 1))
    return fuera


def palabra(portada):
    """Las cinco letras curvadas (mm, centro del disco), el hueco minimo y el arco que ocupan."""
    letras = [contornos(m) for m in siluetas(portada)]
    todo = np.vstack([p for le in letras for p in le])
    (x0, y0), (x1, y1) = todo.min(0), todo.max(0)
    esc = ALTO_LETRA / (y1 - y0)                        # px de portada -> mm, sin cambiar proporciones
    letras = [[np.stack([(p[:, 0] - (x0 + x1) / 2.0) * esc, (y1 - p[:, 1]) * esc], 1) for p in le]
              for le in letras]

    def hueco(izq, der):                                # distancia minima entre dos letras curvadas
        return cKDTree(np.vstack(izq)).query(np.vstack(der))[0].min()

    # cada letra conserva su forma y su sitio; solo se gira sobre el arco lo imprescindible
    # para que ningun hueco quede por debajo de HUECO_MIN
    r_medio = R_BASE + ALTO_LETRA / 2.0
    giros, curvas = [0.0], [curvar(letras[0], 0.0)]
    for le in letras[1:]:
        lo, hi = giros[-1], giros[-1] + 1.5 / r_medio
        if hueco(curvas[-1], curvar(le, lo)) >= HUECO_MIN:
            hi = lo
        else:
            for _ in range(40):                         # biseccion del giro minimo necesario
                mid = (lo + hi) / 2.0
                lo, hi = (lo, mid) if hueco(curvas[-1], curvar(le, mid)) >= HUECO_MIN else (mid, hi)
        giros.append(hi)
        curvas.append(curvar(le, hi))
    # centrado exacto a las 12 del conjunto
    ang = [np.arctan2(p[:, 0], -p[:, 1]) for c in curvas for p in c]
    a0, a1 = min(a.min() for a in ang), max(a.max() for a in ang)
    centro = (a0 + a1) / 2.0
    curvas = [curvar(le, g - centro) for le, g in zip(letras, giros)]
    huecos = [hueco(a, b) for a, b in zip(curvas[:-1], curvas[1:])]
    extra = [(g - giros[0]) * r_medio for g in giros]   # desplazamiento acumulado de cada letra (mm)
    return curvas, huecos, np.degrees(a1 - a0), extra


def main(ruta_cd, ruta_portada, salida):
    cd = Image.open(ruta_cd)
    orig = np.asarray(cd.convert('RGBA'))
    assert orig.shape == (1654, 1654, 4), 'el arte debe medir 1654x1654 px'
    res = orig.copy()

    # ventana cuadrada alrededor del centro que contiene toda la etiqueta
    medio = int(np.ceil(ZONA * MM)) + 3
    cx0, cy0 = int(np.floor(CENTRO[0])) - medio, int(np.floor(CENTRO[1])) - medio
    lado = 2 * medio + 2
    n = lado * SS
    # centro de cada subpixel respecto al centro del disco, en px del arte
    eje = (np.arange(n, dtype=np.float64) + 0.5) / SS
    xx, yy = np.meshgrid(cx0 + eje - 0.5 - CENTRO[0], cy0 + eje - 0.5 - CENTRO[1])
    r = np.hypot(xx, yy) / MM                           # radio en mm

    def aro(radio):                                     # aro fino, borde suavizado a 1 subpixel
        return np.clip((GROSOR / 2.0 - np.abs(r - radio)) * MM * SS + 0.5, 0, 1)

    def corona(r_in, r_out):
        return np.clip((r - r_in) * MM * SS + 0.5, 0, 1) * np.clip((r_out - r) * MM * SS + 0.5, 0, 1)

    def bajar(c):                                       # promedio exacto de cada bloque SS x SS
        return c.reshape(lado, SS, lado, SS).mean((1, 3))

    # palabra: cada letra se rellena por separado (par-impar: respeta los ojos de las A)
    curvas, huecos, arco, extra = palabra(ruta_portada)
    letras = np.zeros((n, n), np.uint8)
    origen = np.array([CENTRO[0] - cx0 + 0.5, CENTRO[1] - cy0 + 0.5])
    for c in curvas:
        capa = np.zeros((n, n), np.uint8)
        pts = [np.round(((p * MM + origen) * SS - 0.5) * 16).astype(np.int32) for p in c]
        cv2.fillPoly(capa, pts, 255, lineType=cv2.LINE_8, shift=4)
        letras = np.maximum(letras, capa)

    aros = np.maximum.reduce([aro(R_ARO_INT), aro(R_ARO_PAR), aro(R_ARO_EXT)])
    blanco = bajar(np.maximum(letras / 255.0, aros))
    velo = bajar(corona(R_ARO_INT, R_ARO_PAR)) * VELO   # sus bordes quedan bajo los aros
    dentro = bajar((r <= ZONA).astype(np.float64)) > 0  # nunca se sale de la etiqueta
    blanco *= dentro
    velo *= dentro

    # composicion: velo (multiplica) y blanco encima; el alfa no se toca
    zona = res[cy0:cy0 + lado, cx0:cx0 + lado]
    rgb = zona[..., :3].astype(np.float64) * (1.0 - velo[..., None])
    rgb += (255.0 - rgb) * blanco[..., None]
    cambia = ((blanco > 0) | (velo > 0)) & (zona[..., 3] == 255)
    zona[..., :3][cambia] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)[cambia]

    # comprobaciones: nada cambia fuera de la etiqueta ni en el agujero, y el alfa es identico
    Y, X = np.mgrid[0:orig.shape[0], 0:orig.shape[1]]
    R = np.hypot(X - CENTRO[0], Y - CENTRO[1]) / MM
    distinto = (res != orig).any(-1)
    assert not distinto[R > ZONA + 1.0 / MM].any(), 'cambios fuera de la etiqueta'
    assert not distinto[R < R_ARO_INT - GROSOR / 2.0 - 1.0 / MM].any(), 'cambios junto al agujero'
    assert (res[..., 3] == orig[..., 3]).all(), 'el alfa ha cambiado'
    assert min(huecos) >= HUECO_MIN - 1e-6, 'letras demasiado juntas'

    meta = {k: cd.info[k] for k in ('dpi', 'icc_profile') if k in cd.info}   # mismos metadatos
    Image.fromarray(res, 'RGBA').save(salida, **meta)

    print('%s: %dx%d px' % (salida, res.shape[1], res.shape[0]))
    print('etiqueta: %.1f mm de diametro exterior | aros en r = %.2f, %.2f y %.2f mm, grosor %.2f mm (%.1f px)'
          % (2 * ZONA, R_ARO_INT, R_ARO_PAR, R_ARO_EXT, GROSOR, GROSOR * MM))
    print('palabra: letras de %.2f mm entre r = %.2f y %.2f mm, arco de %.1f grados centrado a las 12'
          % (ALTO_LETRA, R_BASE, R_BASE + ALTO_LETRA, arco))
    print('huecos entre letras (mm): %s | desplazamiento acumulado (mm): %s'
          % (' '.join('%.2f' % h for h in huecos), ' '.join('%.2f' % e for e in extra)))
    print('velo: %d %% entre r = %.2f y %.2f mm | pixeles cambiados: %d, radio maximo %.2f mm'
          % (round(VELO * 100), R_ARO_INT, R_ARO_PAR, int(distinto.sum()), R[distinto].max()))


if __name__ == '__main__':
    main(*sys.argv[1:4])
