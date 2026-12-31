#!/usr/bin/env python3
"""Mockup de estudio del disco: portada con el CD asomando y contraportada, sobre fondo caqui.

    python3 mockup.py portada.jpg cd.png contraportada.png salida.png

Los tres entregables se colocan tal cual (sin redibujarlos): solo se anaden el fondo continuo,
las sombras, el canto plateado y el buje del CD, y una luz muy suave sobre cada pieza.
"""
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 4000, 2250          # lienzo
S = 1200                   # lado de la funda (tamano nativo de las cubiertas)
DCD = 1128                 # diametro del CD (120 mm frente a 127,5 mm de funda)
SUELO = 1660               # linea donde el fondo pasa de pared a suelo
X_PORTADA, X_CONTRA = 370, 2430
Y_FUNDA = SUELO - S - 6
ASOMA = 0.62               # fraccion del CD que sale de la funda
GIRO_CD = 60               # grados que se gira el CD en sentido horario, para que el aviso legal quede a la vista
SS = 2                     # sobremuestreo de las piezas redondas

def fondo():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.clip(yy / SUELO, 0, 1)[..., None]
    pared = (1 - t) * np.array([148, 143, 117], np.float32) + t * np.array([176, 171, 148], np.float32)
    u = np.clip((yy - SUELO) / (H - SUELO), 0, 1)[..., None]
    suelo = (1 - u) * np.array([201, 195, 176], np.float32) + u * np.array([172, 167, 145], np.float32)
    mezcla = np.clip((yy - SUELO + 14) / 28, 0, 1)[..., None]       # union suave pared-suelo
    img = pared * (1 - mezcla) + suelo * mezcla
    # foco de luz amplio en el centro y vineta en los lados
    foco = np.exp(-(((xx - W / 2) / (W * 0.42)) ** 2 + ((yy - H * 0.52) / (H * 0.55)) ** 2))[..., None]
    img = img * (0.93 + 0.13 * foco)
    rng = np.random.default_rng(7)
    img += rng.normal(0, 1.2, (H, W, 1)).astype(np.float32)          # grano fino, evita bandas
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')

def luz(tam, fuerza=0.07):
    """Degradado de luz: claro arriba a la izquierda, oscuro abajo a la derecha."""
    w, h = tam
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g = (xx / w + yy / h) / 2
    capa = np.zeros((h, w, 4), np.uint8)
    capa[..., :3] = np.where(g[..., None] < 0.5, 255, 0)
    capa[..., 3] = np.clip(np.abs(g - 0.5) * 2 * fuerza * 255, 0, 255)
    return Image.fromarray(capa, 'RGBA')

def funda(arte):
    im = arte.convert('RGB').resize((S, S), Image.LANCZOS).convert('RGBA')
    im.alpha_composite(luz((S, S)))
    d = ImageDraw.Draw(im, 'RGBA')                                   # canto del carton
    d.line([(0, 0), (S - 1, 0)], fill=(255, 255, 255, 45), width=1)
    d.line([(0, 0), (0, S - 1)], fill=(255, 255, 255, 30), width=1)
    d.line([(S - 1, 0), (S - 1, S - 1)], fill=(0, 0, 0, 70), width=2)
    d.line([(0, S - 1), (S - 1, S - 1)], fill=(0, 0, 0, 80), width=2)
    return im

def recortar_alfa(im):
    return im.crop(im.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox())

def recortar_mesa(im):
    """Se queda con el bloque opaco principal (descarta restos sueltos fuera de la cubierta)."""
    a = np.asarray(im.getchannel('A'), np.float32) / 255
    xs, ys = np.flatnonzero(a.mean(0) > 0.5), np.flatnonzero(a.mean(1) > 0.5)
    return im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

def disco(arte):
    """CD: canto plateado irisado + arte + aro transparente del buje + agujero."""
    n = DCD * SS
    arte = recortar_alfa(arte.convert('RGBA')).rotate(-GIRO_CD, Image.BICUBIC)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.hypot(xx - n / 2 + 0.5, yy - n / 2 + 0.5) / (n / 2)       # 0 centro, 1 borde
    ang = np.arctan2(yy - n / 2, xx - n / 2)
    # canto: plata con un reflejo irisado tenue que gira con el angulo
    iris = np.stack([np.sin(ang * 2 + f) for f in (0.0, 2.1, 4.2)], -1)
    brillo = 0.5 + 0.5 * np.cos(ang * 2 - 1.0)
    canto = 205 + 28 * brillo[..., None] + 14 * iris
    base = np.dstack([np.clip(canto, 0, 255), np.full((n, n), 255.0)]).astype(np.uint8)
    cd = Image.fromarray(base, 'RGBA')
    interior = int(round(n * 0.982))                                 # el arte deja ~1 mm de canto
    a = arte.resize((interior, interior), Image.LANCZOS)
    off = (n - interior) // 2
    cd.alpha_composite(a, (off, off))
    px = np.asarray(cd).astype(np.float32)
    alfa_arte = np.zeros((n, n), np.float32)
    alfa_arte[off:off + interior, off:off + interior] = np.asarray(a.getchannel('A'), np.float32) / 255
    # buje: aro de plastico transparente entre el agujero (15 mm) y donde empieza el arte
    r_agujero = 15.0 / 120.0
    buje = (r > r_agujero) & (r < 0.5) & (alfa_arte < 0.5)
    plast = 222 + 22 * np.cos(ang - 2.2)
    px[buje, :3] = plast[buje][:, None]
    px[buje, 3] = 150
    aro = buje & (np.abs(r - r_agujero) < 0.006)                     # borde interior marcado
    px[aro, :3] = 245
    px[aro, 3] = 220
    px[r <= r_agujero, 3] = 0
    px[r > 1.0, 3] = 0
    # suavizado del borde exterior y del agujero
    borde = np.clip((1.0 - r) * (n / 2), 0, 1) * np.where(r <= r_agujero, 0, 1)
    px[..., 3] = np.minimum(px[..., 3], 255 * np.where(r > 0.9, borde, 1))
    cd = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8), 'RGBA')
    brillo_capa = luz((n, n), 0.05)
    brillo_capa.putalpha(ImageChops.multiply(brillo_capa.getchannel('A'), cd.getchannel('A')))
    cd.alpha_composite(brillo_capa)
    return cd.resize((DCD, DCD), Image.LANCZOS)

def sombra(silueta, dx, dy, desenfoque, opacidad):
    s = Image.new('L', (W, H), 0)
    s.paste(silueta, (dx, dy))
    s = s.filter(ImageFilter.GaussianBlur(desenfoque)).point(lambda v: int(v * opacidad))
    capa = Image.new('RGBA', (W, H), (38, 34, 24, 0))
    capa.putalpha(s)
    return capa

def main(portada, cd, contra, salida):
    lienzo = fondo()
    f1 = funda(Image.open(portada))
    c = recortar_mesa(Image.open(contra).convert('RGBA'))            # quita el margen vacio
    f2 = funda(c)
    d = disco(Image.open(cd))
    x_cd = X_PORTADA + S + int(ASOMA * DCD) - DCD
    y_cd = Y_FUNDA + (S - DCD) // 2
    piezas = [(d, x_cd, y_cd), (f1, X_PORTADA, Y_FUNDA), (f2, X_CONTRA, Y_FUNDA)]
    # silueta de todo, para las sombras sobre el fondo
    sil = Image.new('L', (W, H), 0)
    for im, x, y in piezas:
        sil.paste(255, (x, y), im.getchannel('A'))
    lienzo.alpha_composite(sombra(sil, -34, 16, 46, 0.34))           # sombra general, hacia la izquierda
    lienzo.alpha_composite(sombra(sil, -10, 8, 10, 0.30))            # sombra de contacto
    # sombra corta sobre el suelo, bajo las piezas
    pie = sil.crop((0, SUELO - 90, W, SUELO)).resize((W, 60)).transpose(Image.FLIP_TOP_BOTTOM)
    base = Image.new('L', (W, H), 0)
    base.paste(pie, (-18, SUELO - 4))
    base = base.filter(ImageFilter.GaussianBlur(20)).point(lambda v: int(v * 0.5))
    capa = Image.new('RGBA', (W, H), (38, 34, 24, 0))
    capa.putalpha(base)
    lienzo.alpha_composite(capa)
    # CD, y sobre el la sombra que proyecta el canto de la funda
    lienzo.alpha_composite(d, (x_cd, y_cd))
    ancho = 70
    grad = np.linspace(0.5, 0, ancho, dtype=np.float32) ** 1.6
    alfa_cd = np.asarray(d.getchannel('A'), np.float32) / 255
    x0 = X_PORTADA + S - x_cd                                        # canto de la funda en coords del CD
    tira = np.zeros((DCD, DCD), np.float32)
    tira[:, x0:x0 + ancho] = grad[None, :] * 0.9
    s_cd = Image.new('RGBA', (DCD, DCD), (20, 16, 10, 0))
    s_cd.putalpha(Image.fromarray(np.clip(tira * alfa_cd * 255, 0, 255).astype(np.uint8)))
    lienzo.alpha_composite(s_cd, (x_cd, y_cd))
    lienzo.alpha_composite(f1, (X_PORTADA, Y_FUNDA))
    lienzo.alpha_composite(f2, (X_CONTRA, Y_FUNDA))
    lienzo.convert('RGB').save(salida, dpi=(300, 300), optimize=True)
    print('%s: %dx%d px' % (salida, W, H))

if __name__ == '__main__':
    main(*sys.argv[1:5])
