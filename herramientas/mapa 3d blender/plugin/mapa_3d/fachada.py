# SPDX-License-Identifier: GPL-3.0-or-later
"""Fachadas: color real sacado de la foto del Catastro y huecos según las plantas (material procedural)."""
import json
import os
import zlib

import bpy
import numpy as np

# cales y enfoscados neutros (lineal) para cuando no hay ninguna foto cerca
NEUTROS = np.array([(0.66, 0.62, 0.55), (0.60, 0.53, 0.43), (0.70, 0.68, 0.64), (0.52, 0.46, 0.39), (0.63, 0.57, 0.46)])


def semilla(ref):
    return zlib.crc32(str(ref).encode()) % 64


def _lineal(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def color_dominante(px):
    """Color del paño en una foto (filas x columnas x 3, valores sRGB 0-1, fila 0 = abajo). None si no es fiable."""
    h, w = px.shape[:2]
    p = px[int(h * 0.30):int(h * 0.72), int(w * 0.22):int(w * 0.78)].reshape(-1, 3)
    mx, mn = p.max(1), p.min(1)
    lum = p @ (0.2126, 0.7152, 0.0722)
    azul = (p[:, 2] > p[:, 0] + 0.04)                # cielo y vidrio
    verde = (p[:, 1] > p[:, 0] + 0.02) & (p[:, 1] > p[:, 2] + 0.06)   # vegetación
    p = p[(lum > 0.22) & (mn < 0.96) & ~azul & ~verde & (mx > 0.25)]
    if len(p) < 400:
        return None
    k = np.minimum((p * 10).astype(int), 9)
    idx = k[:, 0] * 100 + k[:, 1] * 10 + k[:, 2]
    # pico suavizado: el cubo con más píxeles manda, y se promedia con lo que se le parece
    c = p[idx == np.bincount(idx, minlength=1000).argmax()].mean(0)
    c = _lineal(p[np.abs(p - c).max(1) < 0.10].mean(0))
    lum = float(c @ (0.2126, 0.7152, 0.0722))
    if lum < 0.09:                          # sombra, reja o vidrio: no es el paño
        return None
    return c * max(1.0, 0.30 / lum)         # foto en sombra: se conserva el tono y se aclara


def leer_fotos(d):
    """Convierte las fotos bajadas en colores. Guarda solo el color y borra la foto."""
    col = dict(d.get("colores") or {})
    for ref, ruta in (d.get("fotos") or {}).items():
        try:
            im = bpy.data.images.load(ruta, check_existing=False)
            im.scale(256, 192)
            a = np.empty(256 * 192 * 4, np.float32)
            im.pixels.foreach_get(a)
            bpy.data.images.remove(im)
            c = color_dominante(a.reshape(192, 256, 4)[..., :3].astype(np.float64))
        except RuntimeError:
            c = None
        col[ref] = None if c is None else [round(float(x), 4) for x in c]
        try:
            os.remove(ruta)
        except OSError:
            pass
    if d.get("fotos") and d.get("cache_color"):
        with open(d["cache_color"], "w", encoding="utf8") as f:
            json.dump(col, f)
    return col


def _equilibra(c):
    """Quita el azul de las fotos hechas en sombra y frena los tonos demasiado saturados."""
    c = np.array(c, dtype=np.float64)
    c[2] = min(c[2], c[0] * 0.97)
    c[1] = min(c[1], max(c[0], c[2]) * 1.02)
    g = float(c @ (0.2126, 0.7152, 0.0722))
    sat = (c.max() - c.min()) / max(c.max(), 1e-6)
    return g + (c - g) * min(1.0, 0.68 / sat if sat > 0.68 else 1.0)


def paleta(d):
    """Color por edificio: el de su foto o, si no la tiene, el de una parcela cercana con foto."""
    col = {r: c and _equilibra(c).tolist() for r, c in leer_fotos(d).items()}
    ed = d["edificios"]
    if not ed:
        return np.zeros((0, 3)), 0
    cen = np.array([b["anillos"][0].mean(0) for b in ed])
    con = [i for i, b in enumerate(ed) if col.get(b.get("ref"))]
    vistos = {ed[i]["ref"]: cen[i] for i in con}
    refs = list(vistos)
    pos = np.array([vistos[r] for r in refs]).reshape(-1, 2)
    out = np.empty((len(ed), 3))
    for i, b in enumerate(ed):
        r = b.get("ref") or i
        s = semilla(r)
        if col.get(r):
            c = np.array(col[r])
        elif refs:
            cerca = np.argsort(((pos - cen[i]) ** 2).sum(1))[:6]
            c = np.array(col[refs[cerca[s % len(cerca)]]]) * (0.92 + 0.16 * ((s * 7) % 64) / 64)
        else:
            c = NEUTROS[s % len(NEUTROS)] * (0.92 + 0.16 * ((s * 7) % 64) / 64)
        out[i] = np.clip(c, 0.03, 0.82)
    return out, len(refs)


def plano_parcelas(d, dentro):
    """Cuadrícula con el número de parcela en cada celda, para reconocer medianeras."""
    L = d["lado"] + 40
    c = max(0.5, L / 2400)
    n = int(L / c) + 1
    g = np.full((n, n), -1, np.int32)
    x0, y0 = d["e"] - L / 2, d["n"] - L / 2
    nums = {}
    for i, b in enumerate(d["edificios"]):
        k = nums.setdefault(b.get("ref") or i, len(nums))
        b["num"] = k
        if b.get("sin_volumen"):
            continue
        a = b["anillos"][0]
        i0, j0 = np.clip(((a.min(0) - (x0, y0)) / c).astype(int), 0, n - 1)
        i1, j1 = np.clip(((a.max(0) - (x0, y0)) / c).astype(int) + 1, 0, n - 1)
        X, Y = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + 0.5) * c, y0 + (np.arange(j0, j1 + 1) + 0.5) * c)
        g[j0:j1 + 1, i0:i1 + 1][dentro(X, Y, b["anillos"])] = k

    def parcela(x, y):
        i, j = int((x - x0) / c), int((y - y0) / c)
        return int(g[j, i]) if 0 <= i < n and 0 <= j < n else -1
    return parcela, c


def plantas(pl, h):
    """Número de filas de huecos; 0 = paño ciego (monumentos, naves, porches)."""
    if pl <= 0 or h / pl > 6.5:
        return 0
    return pl if h / pl > 2.2 else max(1, int(round(h / 3.2)))


def material():
    """Fachada procedural. UV «Fachada»: u = vano + 64·semilla, v = planta. Color «FachadaColor»: rgb = paño, alfa = con huecos."""
    mat = bpy.data.materials.new("Mapa 3D · Fachada")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

    def M(op, *v):
        n = nodes.new("ShaderNodeMath")
        n.operation = op
        for k, x in enumerate(v):
            if hasattr(x, "is_output"):
                links.new(x, n.inputs[k])
            else:
                n.inputs[k].default_value = x
        return n.outputs[0]

    def mezcla(f, a, b):
        n = nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        links.new(f, n.inputs[0])
        for k, x in ((6, a), (7, b)):
            if hasattr(x, "is_output"):
                links.new(x, n.inputs[k])
            else:
                n.inputs[k].default_value = (*x, 1)
        return n.outputs[2]

    def ruido(a, b):
        c = nodes.new("ShaderNodeCombineXYZ")
        links.new(a, c.inputs[0])
        links.new(b, c.inputs[1])
        n = nodes.new("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = "3D"
        links.new(c.outputs[0], n.inputs["Vector"])
        return n.outputs["Value"]

    def y_(*v):
        r = v[0]
        for x in v[1:]:
            r = M("MULTIPLY", r, x)
        return r

    def menor(a, b):
        return M("LESS_THAN", a, b)

    def mayor(a, b):
        return M("GREATER_THAN", a, b)

    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "Fachada"
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(uv.outputs[0], sep.inputs[0])
    x, y = sep.outputs[0], sep.outputs[1]
    at = nodes.new("ShaderNodeAttribute")
    at.attribute_name = "FachadaColor"
    pano, hueco = at.outputs["Color"], at.outputs["Alpha"]

    sem = M("FRACT", M("MULTIPLY", M("FLOOR", M("DIVIDE", x, 64.0)), 0.618))
    fx, fy, vano, piso = M("FRACT", x), M("FRACT", y), M("FLOOR", x), M("FLOOR", y)
    r1 = ruido(vano, piso)
    baja = menor(y, 1.0)
    alta = M("SUBTRACT", 1.0, baja)
    balcon = mayor(sem, 0.45)
    cx = M("ABSOLUTE", M("SUBTRACT", fx, 0.5))
    ancho = M("ADD", M("ADD", 0.14, M("MULTIPLY", sem, 0.07)), M("MULTIPLY", baja, 0.07))
    pie = M("MULTIPLY", M("SUBTRACT", 1.0, M("MAXIMUM", M("MULTIPLY", balcon, 0.86), baja)), 0.32)
    pie = M("ADD", pie, 0.03)
    dentro = y_(hueco, mayor(y, 0.0), menor(cx, ancho), mayor(fy, pie), menor(fy, 0.80))
    grande = y_(hueco, mayor(y, 0.0), menor(cx, M("ADD", ancho, 0.035)), mayor(fy, M("SUBTRACT", pie, 0.03)), menor(fy, 0.84))
    marco = M("SUBTRACT", grande, dentro)
    persiana = y_(dentro, alta, mayor(fy, M("SUBTRACT", 0.80, M("MULTIPLY", M("MAXIMUM", M("SUBTRACT", r1, 0.35), 0.0), 0.85))))
    portal = y_(dentro, baja, mayor(r1, 0.4))
    vidrio = M("MAXIMUM", M("SUBTRACT", M("SUBTRACT", dentro, persiana), portal), 0.0)
    reja = y_(hueco, balcon, alta, menor(cx, M("ADD", ancho, 0.06)), menor(fy, 0.32),
              M("MAXIMUM", M("MAXIMUM", menor(M("FRACT", M("MULTIPLY", fx, 30.0)), 0.28), mayor(fy, 0.30)), menor(fy, 0.04)))
    zocalo = y_(hueco, menor(y, 0.26))
    imposta = y_(hueco, alta, menor(fy, 0.035))

    # suciedad suave para que el paño no sea plano
    geo_n = nodes.new("ShaderNodeNewGeometry")
    nz = nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.35
    nz.inputs["Detail"].default_value = 5.0
    links.new(geo_n.outputs["Position"], nz.inputs["Vector"])
    sucio = M("MULTIPLY", nz.outputs[0], 0.35)
    c = mezcla(sucio, pano, (0.30, 0.27, 0.23))
    c = mezcla(M("MULTIPLY", zocalo, 0.45), c, (0.12, 0.11, 0.10))
    c = mezcla(M("MULTIPLY", imposta, 0.35), c, (0.75, 0.72, 0.66))
    c = mezcla(M("MULTIPLY", marco, 0.55), c, (0.75, 0.72, 0.66))
    c = mezcla(vidrio, c, (0.022, 0.028, 0.034))
    c = mezcla(persiana, c, (0.42, 0.39, 0.34))
    c = mezcla(portal, c, (0.085, 0.06, 0.045))
    c = mezcla(reja, c, (0.02, 0.02, 0.02))
    links.new(c, bsdf.inputs["Base Color"])
    links.new(M("SUBTRACT", 0.9, M("MULTIPLY", vidrio, 0.8)), bsdf.inputs["Roughness"])
    if "Specular IOR Level" in bsdf.inputs:
        links.new(M("ADD", 0.15, M("MULTIPLY", vidrio, 0.4)), bsdf.inputs["Specular IOR Level"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.7
    bump.inputs["Distance"].default_value = 0.15
    links.new(M("SUBTRACT", M("ADD", M("MULTIPLY", marco, 0.3), 1.0), dentro), bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    mat.diffuse_color = (0.6, 0.56, 0.5, 1)
    for i, n in enumerate(nodes):           # orden mínimo en el editor
        if n is not bsdf and n.type != "OUTPUT_MATERIAL":
            n.location = (-400 - 180 * (i % 8), 600 - 160 * (i // 8))
    return mat
