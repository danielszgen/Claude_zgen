#!/usr/bin/env python3
"""Reconstruye la imagen "pixel stretch" de Montserrat con un cielo limpio y sin casas.

    python3 recrear.py                      # usa montana-original.png y cielo_referencia.json
    python3 recrear.py --ref foto.png       # reajusta el cielo a otra foto y guarda el json

Todo se calcula por codigo a partir de la imagen original y del azul del cielo de la foto de
referencia (determinista, semilla fija). cielo_referencia.json guarda los coeficientes del
ajuste de ese cielo, para no tener que versionar la foto:
  1. horizonte : verosimilitud tierra/cielo por pixel (modelo local de color kNN en Lab) ->
                 camino optimo por programacion dinamica (una fila por columna).
  2. mate      : en la franja de 1 px a cada lado del borde se estima alfa por desmezcla de
                 dos colores (roca cercana / cielo antiguo, limpio o con halo), con hipotesis
                 extra de "roca pura" y "cielo puro"; el halo de enfoque pasa a ser cielo y el
                 color de roca se descontamina del cielo antiguo.
  3. cielo     : polinomio 2-D ajustado de forma robusta al cielo despejado de la referencia,
                 con un grano finisimo (+-1 nivel) para que no haya bandas.
  4. casas     : mascaras sembradas a mano -> relleno por parches (Criminisi) con textura real
                 de la vegetacion vecina.
Los pixeles de tierra fuera de la franja del borde y de las mascaras de casas se copian bit a
bit de la fuente. Salidas junto a --out: la imagen, alpha.png (255 = tierra), inpaint_mask.png.
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage import color

SEED = 20240607
OUT_W = 624                      # las columnas 624/625 de la fuente son un borde blanco de captura
Y0, Y1 = 236, 352                # ventana de filas que contiene seguro todo el horizonte
LUM = np.array([0.299, 0.587, 0.114], np.float32)
CROSS = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
K3 = np.ones((3, 3), np.uint8)

# --- referencia: lo que NO es cielo despejado (x0, y0, x1, y1) -------------------------------
REF_SKY_BOTTOM = 800             # filas de la referencia que pueden contener cielo
REF_HORIZON = 790                # fila de la referencia que cae sobre nuestro horizonte mas bajo
REF_EXCLUDE = [
    (555, 500, 835, 730),        # rollos de papel y su sombra suave
    (0, 635, 200, 735),          # nubes finas, izquierda
    (225, 590, 305, 650),        # nube pequena
    (10, 335, 190, 475),         # velo alto y tenue, izquierda
    (0, 560, 70, 600),           # velo en el borde izquierdo
    (690, 745, 941, 800),        # nubes bajas, derecha
    (240, 735, 460, 800),        # mano levantada
    (440, 725, 800, 800),        # sombrero
]
REF_CONTRAIL = ((150, 745), (540, 632), 26)   # estela: inicio, fin, semigrosor
SKY_DEG = (3, 4, 5)              # grado maximo en u (ancho), en v (alto) y total

# --- casas: semillas puestas a mano (x0, x1, y0, y1) -----------------------------------------
FARM_BOX = (34, 132, 378, 401)   # granja: tejado rojo, edificio blanco, cobertizos, era
FARM_WINDOW = (0, 232, 364, 412) # de donde se copia la textura
SMALL_RECTS = [
    (0, 20, 414, 424),           # casita clara del borde inferior izquierdo
    (19, 35, 416, 420),          # su muro / camino gris
    (51, 60, 411, 415),          # puntito claro entre los arboles
]
SMALL_WINDOW = (0, 150, 398, 424)

# --- parametros del mate ----------------------------------------------------------------------
MATTE = dict(
    R=4, sS=1.5,                 # ventana y peso espacial de las muestras de roca
    sC=3.0, sF=10.0, sB=5.0,     # ruido de camara, tolerancia de roca, tolerancia de cielo
    lo=-0.4, hi=1.4,             # el enfoque empuja el alfa aparente fuera de [0, 1]
    pen_h=0.5,                   # coste de suponer que el pixel se mezclo con halo y no con cielo limpio
    eps=60.0, cond=900.0,        # regularizacion cuando roca y cielo se parecen
    depth=18, sT=8.0, pi=0.08,   # hipotesis de color puro: muestras globales, tolerancia, prior
    gam=2.0, q0=0.02, sFB=30.0,  # nitidez de la eleccion entre hipotesis; respaldo
    g_max=4.0, c_lo=60.0, c_hi=150.0,   # endurecimiento del borde segun el contraste antiguo
    f_tol=40.0,                  # desviacion maxima del color descontaminado respecto a la referencia
    snap_land=0.94, snap_sky=0.15, passes=12,
)


# =============================================================================================
# 1. HORIZONTE (camino optimo)
# =============================================================================================
def dp_path(cost, lam, cap):
    """Minimiza sum_x cost[y(x), x] + sum_x min(lam*|y(x)-y(x-1)|, cap). La penalizacion de
    salto truncada deja limpios los tramos llanos y permite los saltos bruscos de las agujas."""
    H, W = cost.shape
    ys = np.arange(H)
    pen = np.minimum(lam * np.abs(ys[:, None] - ys[None, :]), cap)
    acc = cost[:, 0].copy()
    back = np.zeros((H, W), np.int32)
    for x in range(1, W):
        t = acc[None, :] + pen
        back[:, x] = t.argmin(1)
        acc = t.min(1) + cost[:, x]
    y = np.zeros(W, int)
    y[-1] = acc.argmin()
    for x in range(W - 1, 0, -1):
        y[x - 1] = back[y[x], x]
    return y


def boundary_cost(llr, edge, w_edge):
    """llr > 0 = parece tierra. Coste de poner la primera fila de tierra en y."""
    c = np.cumsum(llr, 0)
    above = np.vstack([np.zeros((1, llr.shape[1])), c[:-1]])
    return above - (c[-1][None, :] - above) - w_edge * edge


def local_llr(lab, H, half_x=7, sky_rows=(3, 13), land_rows=(2, 12), sigma=6.0, clip=4.0):
    """Razon de verosimilitud tierra/cielo con un modelo local no parametrico: distancia (Lab)
    al 3er vecino entre muestras de cielo justo encima del camino y de tierra justo debajo."""
    Hh, W, _ = lab.shape
    llr = np.zeros((Hh, W))
    for x in range(W):
        S, L = [], []
        for xx in range(max(0, x - half_x), min(W, x + half_x + 1)):
            h = H[xx]
            S.append(lab[max(0, h - sky_rows[1]):max(0, h - sky_rows[0] + 1), xx])
            L.append(lab[min(Hh, h + land_rows[0]):min(Hh, h + land_rows[1] + 1), xx])
        S = np.concatenate(S)
        L = np.concatenate(L)
        col = lab[:, x]
        dS = np.sort(((col[:, None, :] - S[None]) ** 2).sum(-1), 1)[:, min(2, len(S) - 1)]
        dL = np.sort(((col[:, None, :] - L[None]) ** 2).sum(-1), 1)[:, min(2, len(L) - 1)]
        llr[:, x] = np.clip((dS - dL) / (2 * sigma ** 2), -clip, clip)
    return llr


def find_skyline(rgb):
    """Primera fila de tierra de cada columna (aproximacion de partida para el mate)."""
    win = rgb[Y0:Y1].astype(float)
    lab = color.rgb2lab(win / 255.0)
    g, b = win[..., 1], win[..., 2]
    lum = 0.299 * win[..., 0] + 0.587 * g + 0.114 * b
    # arranque generico: la tierra es oscura o naranja saturado; el cielo es palido
    llr0 = 0.5 * (np.clip((150 - g) / 25.0, -1, 1) + np.clip((125 - b) / 25.0, -1, 1))
    drop = np.zeros_like(lum)
    drop[1:] = np.clip(lum[:-1] - lum[1:], 0, None) / 255.0
    dE = np.zeros_like(lum)
    dE[1:] = np.sqrt(((lab[:-1] - lab[1:]) ** 2).sum(-1))
    H = dp_path(boundary_cost(llr0, drop, 2.0), lam=0.6, cap=14.0)
    for _ in range(4):                                   # refinamiento tipo GrabCut
        llr = local_llr(lab, H)
        Hn = dp_path(boundary_cost(llr, dE / 30.0, 1.0), lam=0.35, cap=10.0)
        same = np.array_equal(Hn, H)
        H = Hn
        if same:
            break
    return H + Y0


# =============================================================================================
# 2. MATE (alfa sub-pixel + color de roca descontaminado)
# =============================================================================================
def gauss_fill(img, valid, sigma, ksize):
    """Convolucion gaussiana normalizada: media local de img sobre los pixeles validos."""
    w = valid.astype(np.float32)
    num = cv2.GaussianBlur(img * w[..., None], (ksize, ksize), sigma, borderType=cv2.BORDER_REPLICATE)
    den = cv2.GaussianBlur(w, (ksize, ksize), sigma, borderType=cv2.BORDER_REPLICATE)
    return num / np.maximum(den[..., None], 1e-6), den


def nearest_fill(img, valid):
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    return img[idx[0], idx[1]]


def dilate(mask, kernel):
    return cv2.dilate(mask.astype(np.uint8), kernel).astype(bool)


def clean_land(land):
    """Cielo = lo conectado al borde superior; tierra = lo conectado al borde inferior."""
    lab, _ = ndi.label(~land)
    land = ~np.isin(lab, np.unique(lab[0][lab[0] > 0]))
    lab, _ = ndi.label(land, structure=np.ones((3, 3)))
    return np.isin(lab, np.unique(lab[-1][lab[-1] > 0]))


def old_sky_colour(srcf, land):
    """Color del cielo antiguo junto a la cresta: B, limpio, muestreado MAS ALLA del halo
    (>= 4 px), y la mascara de pixeles de halo: cielo pegado al borde, mas claro que B y no
    menos azul (asi no se cuelan cantos de roca iluminada mal etiquetados)."""
    core = (~land) & ~dilate(land, np.ones((7, 7), np.uint8))
    core[:Y0 - 20] = False
    Bm, Bd = gauss_fill(srcf, core, 2.5, 17)
    B = np.where(Bd[..., None] > 1e-3, Bm, nearest_fill(srcf, core))
    halo = (~land) & dilate(land, np.ones((5, 5), np.uint8)) & (srcf @ LUM > B @ LUM + 3) & (srcf[..., 2] >= B[..., 2] - 6)
    return B, halo, core


def unmix_band(srcf, land, pure, H, P):
    """Alfa y color de roca para los pixeles a 1 px del borde (por ambos lados).

    Tres explicaciones compiten para cada pixel p:
      mezcla : p = a*F + (1-a)*S, con F una muestra de roca pura cercana y S el cielo antiguo:
               el limpio (B) o un pixel de halo vecino. El enfoque de la fuente desplaza p a lo
               largo de la recta F-S, asi que se admite un alfa aparente fuera de [0,1] y luego
               se recorta: el halo (mas alla de S) sale con alfa 0 y el sub-impulso con alfa 1.
      roca   : p es un color tipico de roca pura (p. ej. un canto iluminado mas brillante que
               sus vecinas, que ninguna mezcla local explica) -> alfa 1.
      cielo  : p es un color tipico del cielo antiguo -> alfa 0.
    Si nada lo explica, alfa = probabilidad de roca segun la distancia de color.
    Devuelve alfa, el color de roca descontaminado y la ganancia de endurecimiento del borde."""
    Hh = land.shape[0]
    ring_l = land & dilate(~land, CROSS)                 # primera capa de tierra
    ring_s = (~land) & dilate(land, CROSS)               # ultima capa de cielo
    B, halo, core = old_sky_colour(srcf, land)
    pts = np.argwhere(ring_l | ring_s)
    py, px = pts[:, 0], pts[:, 1]
    p, b = srcf[py, px], B[py, px]

    # --- mezcla con muestras de roca pura de la ventana (2R+1)^2
    R = P['R']
    offs = [(dy, dx) for dy in range(-R, R + 1) for dx in range(-R, R + 1) if (dy or dx)]
    sp = np.pad(srcf, ((R, R), (R, R), (0, 0)))
    pp = np.pad(pure, R)
    Fc = np.stack([sp[py + R + dy, px + R + dx] for dy, dx in offs], 1)       # N, J, 3
    ok = np.stack([pp[py + R + dy, px + R + dx] for dy, dx in offs], 1)       # N, J
    ws = np.array([np.exp(-(dy * dy + dx * dx) / (2 * P['sS'] ** 2)) for dy, dx in offs], np.float32)
    # cielo antiguo con el que se mezclo el pixel: el limpio (B) o un pixel de halo vecino
    # (la intensidad del halo cambia de pixel a pixel, por eso se prueban todos los de 5x5)
    hp = np.pad(halo, 2)
    s_cands = [(b, np.ones(len(pts), np.float32))]
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dy or dx:
                wgt = hp[py + 2 + dy, px + 2 + dx] * np.exp(-0.5 * (P['pen_h'] + (dy * dy + dx * dx) / (2 * P['sS'] ** 2)))
                if wgt.any():
                    s_cands.append((sp[py + R + dy, px + R + dx], wgt.astype(np.float32)))
    w_mix = np.zeros(len(pts), np.float32)
    s_w = np.zeros(len(pts), np.float32)
    s_wa = np.zeros(len(pts), np.float32)
    s_wf = np.zeros(len(pts), np.float32)
    s_wfF = np.zeros((len(pts), 3), np.float32)
    s_wS = np.zeros((len(pts), 3), np.float32)
    for s_old, s_wgt in s_cands:
        c = p - s_old
        f = Fc - s_old[:, None, :]
        ff = (f * f).sum(-1)
        ap = np.clip((f * c[:, None, :]).sum(-1) / (ff + P['eps']), P['lo'], P['hi'])   # alfa aparente
        r2 = ((c[:, None, :] - ap[..., None] * f) ** 2).sum(-1)               # distancia a la recta
        ac = np.clip(ap, 0, 1)
        var = P['sC'] ** 2 + ac ** 2 * P['sF'] ** 2 + (1 - ac) ** 2 * P['sB'] ** 2
        w = np.exp(-0.5 * r2 / var) * ws[None, :] * ok * (ff / (ff + P['cond'])) * s_wgt[:, None]
        w_mix = np.maximum(w_mix, w.max(1))
        s_w += w.sum(1)
        s_wa += (w * ac).sum(1)
        s_wS += w.sum(1)[:, None] * s_old
        wf = w * np.maximum(ac, 0.05)
        s_wf += wf.sum(1)
        s_wfF += (wf[..., None] * Fc).sum(1)
    a_mix = s_wa / np.maximum(s_w, 1e-20)
    F_mix = s_wfF / np.maximum(s_wf, 1e-20)[:, None]

    # --- color puro: distancia al 3er vecino entre muestras seguras de toda la cresta
    yy = np.arange(Hh)[:, None]
    pool_l = srcf[land & ~ring_l & (yy < H[None, :] + P['depth'])]
    pool_s = srcf[core & (yy >= H[None, :] - P['depth'])]
    tree_l = cKDTree(pool_l)
    d_l = tree_l.query(p, k=3)[0][:, 2]
    d_s = cKDTree(pool_s).query(p, k=3)[0][:, 2]
    w_rock = P['pi'] * np.exp(-0.5 * (d_l / P['sT']) ** 2)
    w_sky = P['pi'] * np.exp(-0.5 * (d_s / P['sT']) ** 2)

    # --- combinacion (la mejor explicacion domina) y respaldo
    g = P['gam']
    m, r, s = w_mix ** g, w_rock ** g, w_sky ** g
    tot = np.maximum(m + r + s, 1e-30)
    fb_l, fb_s = np.exp(-0.5 * (d_l / P['sFB']) ** 2), np.exp(-0.5 * (d_s / P['sFB']) ** 2)
    fb = fb_l / np.maximum(fb_l + fb_s, 1e-20)
    q = np.clip(np.maximum(w_mix, np.maximum(w_rock, w_sky)) / P['q0'], 0, 1)
    a = q * (m * a_mix + r) / tot + (1 - q) * fb
    # color de roca: el propio pixel descontaminado, F = (p - (1-a)*S_antiguo)/a, para conservar su
    # textura; se limita su distancia a una referencia segura (muestras vecinas / roca tipica)
    F_near = pool_l[tree_l.query(p, k=1)[1]]
    k_mix, k_other = q * m * a_mix / tot, q * r / tot + (1 - q) * fb
    k_sum = np.maximum(k_mix + k_other, 1e-20)[:, None]
    F_ref = (k_mix[:, None] * F_mix + k_other[:, None] * F_near) / k_sum
    F_ref = np.where(k_sum > 1e-12, F_ref, F_near)
    S_old = np.where((s_w > 1e-12)[:, None], s_wS / np.maximum(s_w, 1e-20)[:, None], b)
    # contraste antiguo roca/cielo: donde era bajo (canto iluminado sobre nube naranja) la
    # cobertura sub-pixel no es fiable; skyline_matte endurece ahi el borde
    contrast = np.linalg.norm(F_ref - b, axis=1)
    gain = np.clip(P['g_max'] - (P['g_max'] - 1) * (contrast - P['c_lo']) / (P['c_hi'] - P['c_lo']), 1, P['g_max'])
    dF = (p - (1 - a)[:, None] * S_old) / np.maximum(a, 0.1)[:, None] - F_ref
    F = F_ref + dF * np.minimum(1.0, P['f_tol'] / np.maximum(np.linalg.norm(dF, axis=1), 1e-6))[:, None]

    alpha = land.astype(np.float32)
    alpha[py, px] = a
    Fimg = srcf.copy()
    Fimg[py, px] = F
    gimg = np.ones(land.shape, np.float32)
    gimg[py, px] = gain
    return alpha, Fimg, gimg


def skyline_matte(src, H, P=MATTE):
    """Itera desmezcla -> umbral 0.5 -> nueva franja, para que el borde duro se asiente donde
    dicen los colores (el camino inicial deja fuera algun canto iluminado sobre nube naranja)."""
    srcf = src.astype(np.float32)
    land = np.arange(src.shape[0])[:, None] >= H[None, :]
    pure = land & ~(land & dilate(~land, CROSS))
    for it in range(P['passes']):
        alpha, F, gain = unmix_band(srcf, land, pure & land, H, P)
        new = clean_land(alpha >= 0.5)
        changed = int((new ^ land).sum())
        if changed == 0 or it == P['passes'] - 1:
            break
        # roca pura para la pasada siguiente: interior + pixeles de borde ya resueltos como roca
        pure = (new & ~dilate(~new, CROSS)) | (new & (alpha >= 0.97))
        land = new
    # tierra casi opaca: intacta, bit a bit
    keep = land & (alpha > P['snap_land'])
    # borde de bajo contraste antiguo: mas duro (un alfa medio de roca naranja sobre el azul nuevo
    # daria un pixel gris palido). El color F ya esta descontaminado con el alfa estimado, asi
    # que un pixel que sube a opaco no arrastra halo; se marca con 254 porque no es copia exacta.
    hard = np.clip(0.5 + (alpha - 0.5) * gain, 0.0, 254.0 / 255.0)
    alpha = np.where(keep, 1.0, hard)
    alpha = np.where(~keep & (alpha < P['snap_sky']), 0.0, alpha)      # cobertura minima -> cielo
    return alpha.astype(np.float32), F, land, it + 1, changed


# =============================================================================================
# 3. CIELO (ajustado a la referencia)
# =============================================================================================
def poly_terms(u, v):
    du, dv, tot = SKY_DEG
    return np.stack([u ** i * v ** j for i in range(du + 1) for j in range(dv + 1) if i + j <= tot], -1)


def reference_sky_mask(ref):
    h, w = ref.shape[:2]
    ok = np.zeros((h, w), bool)
    ok[:REF_SKY_BOTTOM] = True
    for x0, y0, x1, y1 in REF_EXCLUDE:
        ok[y0:y1, x0:x1] = False
    (xa, ya), (xb, yb), half = REF_CONTRAIL
    yy, xx = np.mgrid[0:h, 0:w]
    yc = ya + (xx - xa) * (yb - ya) / float(xb - xa)
    ok &= ~((xx > xa - 30) & (xx < xb + 20) & (np.abs(yy - yc) < half))
    return ok


def fit_reference_sky(ref, by=20, bx=47):
    """Campo de color suave c(u, v) del cielo despejado de la referencia: medianas por bloques
    (robustas al ruido y a los velos) y polinomio 2-D por minimos cuadrados reponderados; los
    bloques mas claros que el ajuste (nube fina) pesan menos."""
    h, w = ref.shape[:2]
    ok = reference_sky_mask(ref)
    reff = ref.astype(np.float64)
    us, vs, cols = [], [], []
    for y0 in range(0, REF_SKY_BOTTOM, by):
        for x0 in range(0, w - bx + 1, bx):
            m = ok[y0:y0 + by, x0:x0 + bx]
            if m.mean() < 0.6:
                continue
            cols.append(np.median(reff[y0:y0 + by, x0:x0 + bx][m], axis=0))
            us.append((x0 + (bx - 1) / 2.0) / (w - 1.0))
            vs.append((y0 + (by - 1) / 2.0) / float(REF_HORIZON))
    A, Y = poly_terms(np.array(us), np.array(vs)), np.array(cols)
    wgt = np.ones(len(Y))
    for _ in range(10):
        coef = np.linalg.lstsq(A * wgt[:, None], Y * wgt[:, None], rcond=None)[0]
        res = Y - A @ coef
        dev = np.abs(res).max(1)
        wgt = 1.0 / np.maximum(1.0, np.where(res @ LUM.astype(float) > 0, dev / 2.0, dev / 4.0))
    res = Y - A @ coef
    return coef, dict(bloques=len(Y), rms=round(float(np.sqrt((res ** 2).mean())), 2))


def render_sky(coef, h, w, y_horizon, lateral=False):
    """Todo el ancho de la referencia sobre todo el ancho de salida; filas 0..REF_HORIZON de la
    referencia sobre las filas 0..y_horizon (el punto mas bajo de nuestro horizonte).
    Por defecto el cielo es uniforme de lado a lado: cada fila toma el azul medio de la
    referencia a esa altura. Con lateral=True se conserva su degradado izquierda-derecha."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    sky = poly_terms(xx / (w - 1.0), np.minimum(yy / float(y_horizon), 1.0)) @ coef
    if not lateral:
        sky = np.broadcast_to(sky.mean(axis=1, keepdims=True), sky.shape).copy()
    return sky


# =============================================================================================
# 4. CASAS (relleno por parches)
# =============================================================================================
def grown_mask(rgb, box, grow):
    """Mascara ajustada a partir de una caja semilla: pixeles claros o rojizos (no vegetacion),
    cerrados, sin huecos y dilatados para tragarse el borde mezclado y la sombra."""
    f = rgb.astype(int)
    mx = f.max(-1)
    manmade = (mx > 100) | ((f[..., 0] - f[..., 1] > 22) & (mx > 70))
    x0, x1, y0, y1 = box
    sub = np.zeros(rgb.shape[:2], bool)
    sub[y0:y1, x0:x1] = manmade[y0:y1, x0:x1]
    lab, n = ndi.label(sub, structure=np.ones((3, 3)))
    if n:
        sizes = ndi.sum(sub, lab, range(1, n + 1))
        sub = np.isin(lab, 1 + np.nonzero(sizes >= 4)[0])
    k = cv2.morphologyEx(sub.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 9), np.uint8)).astype(bool)
    k = ndi.binary_fill_holes(k)
    return dilate(k, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow, grow)))


def exemplar_inpaint(img, mask, src_ok, window, half=3, reuse=0.5, reuse_floor=30.0):
    """Relleno por ejemplares (Criminisi): el hueco se llena parche a parche, primero donde hay
    mas contexto y mas estructura, copiando cada vez el parche valido mas parecido de `window`.
    Se copia textura real: el grano coincide con el entorno y nada queda borroso."""
    H, W = mask.shape
    x0, x1, y0, y1 = window
    work = img.astype(np.float32).copy()
    fill = mask.copy()
    conf = (~mask).astype(np.float32)
    src_ok = src_ok & ~mask
    ksz = 2 * half + 1
    used = np.zeros((y1 - y0, x1 - x0), np.float32)       # veces que se ha copiado de cada sitio
    while fill.any():
        front = fill & dilate(~fill, K3)
        pre = cv2.inpaint(np.clip(work, 0, 255).astype(np.uint8), fill.astype(np.uint8), 3, cv2.INPAINT_TELEA)
        gray = cv2.cvtColor(pre, cv2.COLOR_RGB2GRAY).astype(np.float32)      # solo para gradientes
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3) / 8.0
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3) / 8.0
        mf = fill.astype(np.float32)
        nx = cv2.Sobel(mf, cv2.CV_32F, 1, 0, ksize=3)
        ny = cv2.Sobel(mf, cv2.CV_32F, 0, 1, ksize=3)
        nn = np.sqrt(nx * nx + ny * ny) + 1e-6
        D = np.abs((-gy) * (nx / nn) + gx * (ny / nn)) / 255.0 + 0.002
        C = cv2.boxFilter(conf * (~fill), -1, (ksz, ksz), normalize=True, borderType=cv2.BORDER_CONSTANT)
        py, px = np.unravel_index(np.argmax(np.where(front, C * D, -1.0)), fill.shape)
        ty0, ty1 = max(0, py - half), min(H, py + half + 1)
        tx0, tx1 = max(0, px - half), min(W, px + half + 1)
        tpl = work[ty0:ty1, tx0:tx1]
        known = ~fill[ty0:ty1, tx0:tx1]
        th, tw = known.shape
        km = np.repeat(known[..., None], 3, 2).astype(np.float32)
        ssd = cv2.matchTemplate(work[y0:y1, x0:x1], np.ascontiguousarray(tpl * km), cv2.TM_SQDIFF, mask=km)
        full = cv2.matchTemplate(src_ok[y0:y1, x0:x1].astype(np.float32), np.ones((th, tw), np.float32), cv2.TM_CCORR)
        ssd = np.where((full > th * tw - 0.5) & np.isfinite(ssd), ssd, np.inf)
        # penaliza volver a copiar del mismo sitio: evita el aspecto de sello repetido
        ssd = (ssd + reuse_floor * known.sum()) * (1.0 + reuse * used[:ssd.shape[0], :ssd.shape[1]])
        j, i = np.unravel_index(np.argmin(ssd), ssd.shape)
        used[max(0, j - 2):j + 3, max(0, i - 2):i + 3] += 1.0
        unk = ~known
        tpl[unk] = work[y0 + j:y0 + j + th, x0 + i:x0 + i + tw][unk]
        conf[ty0:ty1, tx0:tx1][unk] = C[py, px]
        fill[ty0:ty1, tx0:tx1] = False
    out = img.copy()
    out[mask] = np.clip(np.rint(work[mask]), 0, 255).astype(np.uint8)
    return out


def remove_houses(img):
    f = img.astype(int)
    farm = grown_mask(img, FARM_BOX, 7)
    small = np.zeros(img.shape[:2], bool)
    for x0, x1, y0, y1 in SMALL_RECTS:
        small[y0:y1, x0:x1] = True
    allm = farm | small
    near = dilate(allm, K3)
    # fuente de textura: solo vegetacion verde (sin tierra naranja, sin claros, sin tonos azulados)
    green = ((f[..., 0] - f[..., 1]) < 14) & (f.max(-1) < 100) & (f[..., 2] <= f[..., 1] + 2) & (f[..., 2] <= f[..., 0] + 3)
    out = exemplar_inpaint(img, farm, green & ~near, FARM_WINDOW)
    out = exemplar_inpaint(out, small, green & ~near, SMALL_WINDOW)
    return out, allm


# =============================================================================================
# principal
# =============================================================================================
def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument('--src', default=os.path.join(here, 'montana-original.png'))
    ap.add_argument('--ref', default=None,
                    help='foto de referencia del cielo; si se da, se reajusta y se guarda --cielo')
    ap.add_argument('--cielo', default=os.path.join(here, 'cielo_referencia.json'),
                    help='coeficientes del cielo de referencia (se leen si no hay --ref)')
    ap.add_argument('--cielo-lateral', action='store_true',
                    help='conserva el degradado izquierda-derecha del cielo de referencia')
    ap.add_argument('--out', default=os.path.join(here, 'montserrat-cielo-limpio.png'))
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    cv2.setRNGSeed(SEED)
    cv2.setNumThreads(1)

    src = np.ascontiguousarray(np.array(Image.open(args.src).convert('RGB'))[:, :OUT_W])
    h, w = src.shape[:2]

    # 1-2. horizonte y mate
    H = find_skyline(src)
    alpha, F, land, npass, left = skyline_matte(src, H)
    first_land = np.argmax(alpha > 0, axis=0)
    print('horizonte: fila mas alta %d, mas baja %d; pasadas del mate %d (cambios pendientes %d)'
          % (first_land.min(), first_land.max(), npass, left))
    print('pixeles con alfa fraccionaria: %d' % int(((alpha > 0) & (alpha < 1)).sum()))

    # 3. cielo de la referencia + grano fino (TPDF, +-1 nivel, igual en los tres canales)
    if args.ref:
        coef, st = fit_reference_sky(np.array(Image.open(args.ref).convert('RGB')))
        print('ajuste del cielo de referencia:', st)
        with open(args.cielo, 'w') as f:
            json.dump({'coef': np.asarray(coef).tolist()}, f)
    else:
        with open(args.cielo) as f:
            coef = np.array(json.load(f)['coef'], dtype=np.float64)
    sky = render_sky(coef, h, w, int(first_land.max()), lateral=args.cielo_lateral)
    grain = rng.random((h, w, 1)) - rng.random((h, w, 1))

    # composicion: alfa*roca_descontaminada + (1-alfa)*cielo_nuevo; tierra opaca = fuente
    a3 = alpha[..., None]
    comp = a3 * F + (1.0 - a3) * (sky + grain)
    out = np.where(alpha[..., None] >= 1.0, src, np.clip(np.rint(comp), 0, 255).astype(np.uint8))

    # 4. casas
    out, hmask = remove_houses(out)

    outdir = os.path.dirname(os.path.abspath(args.out))
    a8 = np.clip(np.rint(alpha * 255), 0, 255).astype(np.uint8)
    Image.fromarray(out).save(args.out)
    Image.fromarray(a8).save(os.path.join(outdir, 'alpha.png'))
    Image.fromarray((hmask * 255).astype(np.uint8)).save(os.path.join(outdir, 'inpaint_mask.png'))

    # autocomprobacion: la tierra opaca fuera de las mascaras de casas es identica a la fuente
    keep = (a8 == 255) & ~hmask
    print('salida %dx%d; tierra intacta: %d px, de ellos distintos de la fuente: %d; casas: %d px'
          % (w, h, int(keep.sum()), int((out[keep] != src[keep]).any(-1).sum()), int(hmask.sum())))


if __name__ == '__main__':
    main()
