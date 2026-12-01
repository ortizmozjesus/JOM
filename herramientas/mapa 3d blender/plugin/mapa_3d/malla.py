# SPDX-License-Identifier: GPL-3.0-or-later
"""Convierte los datos descargados en objetos de Blender. Hilo principal."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

from . import cubierta, fachada
from .fuentes import Malla
from .geo import mercator


def _terrarium(d):
    """Teselas terrarium -> ráster en la proyección local."""
    t = d["terrarium"]
    v = np.zeros((t["fils"] * 256, t["cols"] * 256))
    for c, f, ruta in t["teselas"]:
        im = bpy.data.images.load(ruta, check_existing=False)
        im.colorspace_settings.name = "Non-Color"
        p = np.empty(256 * 256 * 4, np.float32)
        im.pixels.foreach_get(p)
        bpy.data.images.remove(im)
        p = np.round(p.reshape(256, 256, 4)[::-1] * 255).astype(np.float64)
        v[f * 256:f * 256 + 256, c * 256:c * 256 + 256] = p[..., 0] * 256 + p[..., 1] + p[..., 2] / 256 - 32768
    m = Malla(v, t["x0"], t["y1"] - t["fils"] * t["tile"], t["tile"] / 256)
    paso, marg = d["paso"], d["lado"] / 2 + 20
    k = int(math.ceil(2 * marg / paso))
    xs = d["e"] - marg + (np.arange(k) + 0.5) * paso
    ys = d["n"] - marg + k * paso - (np.arange(k) + 0.5) * paso
    X, Y = np.meshgrid(xs, ys)
    mx, my = mercator(*d["tm"].inversa(X, Y))
    return Malla(m.muestra(mx, my), d["e"] - marg, d["n"] - marg, paso)


def _uv(d, x, y):
    """Coordenadas UV de la imagen para puntos en metros de la proyección."""
    if d.get("uv"):
        mx, my = mercator(*d["tm"].inversa(x, y))
        a, b, c, e = d["uv"]
        return np.stack([(mx - a) / (c - a), (my - b) / (e - b)], -1)
    m = d["lado"] / 2
    return np.stack([(x - d["e"] + m) / d["lado"], (y - d["n"] + m) / d["lado"]], -1)


def _mat(nombre, img=None, color=(0.8, 0.8, 0.8), rug=0.95):
    mat = bpy.data.materials.new(nombre)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rug
    b.inputs["Base Color"].default_value = (*color, 1)
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.15
    if img:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image, t.location, t.extension = img, (-320, 200), "EXTEND"
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    mat.diffuse_color = (*color, 1)
    return mat


def _objeto(me, col):
    ob = bpy.data.objects.new(me.name, me)
    col.objects.link(ob)
    return ob


def _poner_uv(me, d):
    """UV en planta desde las posiciones de los vértices."""
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    uv = _uv(d, co[:, 0] + d["e"], co[:, 1] + d["n"])[li]
    me.uv_layers.new(name="Orto").data.foreach_set("uv", uv.astype(np.float32).ravel())


def _rejilla(nombre, X, Y, Z):
    n = X.shape[0]
    v = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange(n * n, dtype=np.int32).reshape(n, n)
    c = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(nombre)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(c.size)
    me.loops.foreach_set("vertex_index", c.ravel())
    me.polygons.add(len(c))
    me.polygons.foreach_set("loop_start", np.arange(0, c.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(c), bool))
    return me


def _roca(mat, img):
    """En las paredes la ortofoto se estira: ahí se funde con roca procedural de estratos."""
    if not img:
        return
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    geo, sep, mr = N("ShaderNodeNewGeometry"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeMapRange")
    L(geo.outputs["Normal"], sep.inputs[0])
    L(sep.outputs["Z"], mr.inputs["Value"])
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.68, 0.38
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.0, 0.6
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.05, 0.05, 0.22)
    L(geo.outputs["Position"], mp.inputs["Vector"])
    nz = N("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value, nz.inputs["Roughness"].default_value = 1.0, 9.0, 0.65
    L(mp.outputs[0], nz.inputs["Vector"])
    ra = N("ShaderNodeValToRGB")
    ra.color_ramp.elements[0].position, ra.color_ramp.elements[0].color = 0.32, (0.10, 0.085, 0.06, 1)
    ra.color_ramp.elements[1].position, ra.color_ramp.elements[1].color = 0.68, (0.46, 0.40, 0.31, 1)
    L(nz.outputs[0], ra.inputs[0])
    mx = N("ShaderNodeMix")
    mx.data_type = "RGBA"
    L(mr.outputs[0], mx.inputs[0])
    L(tex.outputs["Color"], mx.inputs[6])
    L(ra.outputs[0], mx.inputs[7])
    L(mx.outputs[2], b.inputs["Base Color"])
    for k, n in enumerate((geo, sep, mr, mp, nz, ra, mx)):
        n.location = (-1100 + 150 * k, -260 if k < 6 else 120)


def terreno(d, col, img, z0):
    """Superficie curva (cúbica) por los puntos del relieve, con malla más fina que el dato si el ámbito es pequeño."""
    paso = d["paso"] if d["lado"] > 1200 else min(d["paso"], 2.5)
    n = max(2, int(round(d["lado"] / paso))) + 1
    m = d["lado"] / 2
    s = np.linspace(-m, m, n)
    X, Y = np.meshgrid(s, s)
    Z = d["mdt"].cubica(X + d["e"], Y + d["n"]) - z0
    me = _rejilla("Terreno", X, Y, Z)
    _poner_uv(me, d)
    mat = _mat("Mapa 3D · Ortofoto", img, (0.35, 0.33, 0.28))
    _roca(mat, img)
    me.materials.append(mat)
    ob = _objeto(me, col)
    # peana: faldón recto que cierra los bordes
    fondo = float(Z.min()) - max(6.0, d["lado"] * 0.015)
    borde = [(X[0, i], Y[0, i], Z[0, i]) for i in range(n)] + [(X[j, -1], Y[j, -1], Z[j, -1]) for j in range(1, n)] \
        + [(X[-1, i], Y[-1, i], Z[-1, i]) for i in range(n - 2, -1, -1)] + [(X[j, 0], Y[j, 0], Z[j, 0]) for j in range(n - 2, 0, -1)]
    k = len(borde)
    pe = bpy.data.meshes.new("Peana")
    pe.from_pydata([tuple(map(float, p)) for p in borde] + [(float(p[0]), float(p[1]), fondo) for p in borde], [],
                   [(k + i, k + (i + 1) % k, (i + 1) % k, i) for i in range(k)])
    pe.materials.append(_mat("Mapa 3D · Peana", None, (0.55, 0.53, 0.50), 0.95))
    _objeto(pe, col)
    return ob


_dentro_poli = cubierta.dentro_poli


def _altura(b, cel, suelo):
    """Altura sobre el suelo. None = no es un volumen (patio, ruina, piscina)."""
    if b["h"]:
        return b["h"]
    pl = b["plantas"]
    if cel is not None:
        _, _, z, val = cel
        alto = val > 1.5
        # con menos de un tercio de celdas construidas es patio o ruina, no volumen
        h = float(np.median(z[alto])) - suelo if alto.mean() >= 0.34 else 0.0
        if pl == 0:
            return h if h >= 2.2 else None
        if h >= max(2.0, pl * 1.8):
            return h
    return pl * 3.2 if pl > 0 else None


def _teja(d, img):
    """Función que dice si los puntos dados caen sobre teja (color de la ortofoto)."""
    if img is None or d.get("uv"):
        return lambda cel: False
    c = img.copy()
    n = min(2048, img.size[0])
    c.scale(n, n)
    px = np.empty(n * n * 4, np.float32)
    c.pixels.foreach_get(px)
    bpy.data.images.remove(c)
    px = px.reshape(n, n, 4)[..., :3]

    def f(cel):
        if cel is None:
            return False
        i = np.clip(((cel[0] / d["lado"] + 0.5) * n).astype(int), 0, n - 1)
        j = np.clip(((cel[1] / d["lado"] + 0.5) * n).astype(int), 0, n - 1)
        r, g, b = np.median(px[j, i], axis=0)
        return bool(r > g * 1.07 and g > b * 1.0 and r > b * 1.15)
    return f


PRETIL, GRUESO = 0.9, 0.25


def edificios(d, col, img, z0):
    verts, caras, mats, ids = [], [], [], []
    uvf, colf = [], []                        # por esquina: UV y color de fachada
    nd, mdt, mds = d.get("ndsm"), d["mdt"], d.get("mds")
    con = d.get("estilo", "BLANCO") == "COLOR"
    datos, tipos = [], {}
    for b in d["edificios"]:
        ext = b["anillos"][0]
        zt = mdt.muestra(ext[:, 0], ext[:, 1])
        suelo = float(np.median(zt))
        cel = cubierta.celdas(b["anillos"], nd, mdt, mds) if nd is not None else None
        h = _altura(b, cel, suelo)
        b["sin_volumen"] = not h
        datos.append((float(zt.min()), suelo, h, cel))
    vistos = 0
    if con:
        colores, vistos = fachada.paleta(d)
    parcela, celda = fachada.plano_parcelas(d, _dentro_poli)

    es_teja = _teja(d, img)

    def cara(idx, mat, k, uv=None, c=None):
        caras.append(idx)
        mats.append(mat)
        ids.append(k)
        uvf.extend(uv or [(0.0, 0.0)] * len(idx))
        colf.extend([c or (1.0, 1.0, 1.0, 0.0)] * len(idx))

    def quad(p, mat, k, uv=None, c=None):
        i = len(verts)
        verts.extend(p)
        cara([i + j for j in range(len(p))], mat, k, uv, c)

    for k, b in enumerate(d["edificios"]):
        zmin, suelo, h, cel = datos[k]
        if not h:
            continue
        loc = [a - (d["e"], d["n"]) for a in b["anillos"]]
        base, techo = zmin - 0.4, suelo + h
        if b.get("base"):
            base = suelo + b["base"]
        # cubierta
        pts = None
        if b.get("forma"):
            F = cubierta.forma_osm(loc, techo, b)
        else:
            util = None
            if cel is not None and not b["h"]:
                px, py, z, val = cel
                ok = (val > 1.5) & (z - suelo > h * 0.45)
                if ok.sum() >= 6 and abs(float(np.median(z[ok])) - techo) < 3:
                    util = (px[ok] - d["e"], py[ok] - d["n"], z[ok])
            F = cubierta.forma(loc, techo, util, es_teja(util))
        if F.tipo != "plana":
            pts = cubierta.malla(loc, F, max(suelo + 2.2, base + 2.2))
        if pts is None:
            F = cubierta.Forma("plana", lambda x, y, t=techo: np.full(np.shape(x), t), [])
            pts = cubierta.malla(loc, F, techo)
        if pts is None:
            continue
        tipos[F.tipo] = tipos.get(F.tipo, 0) + 1
        V, T, lados, saltos = pts
        V = V - (0.0, 0.0, z0)
        ini = len(verts)
        verts.extend([tuple(map(float, p)) for p in V])
        for t in T:
            p = V[list(t)]
            if abs((p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[1, 1] - p[0, 1]) * (p[2, 0] - p[0, 0])) > 1e-5:
                cara([ini + i for i in t], 1, k)
        # fachadas
        alero = float(min(V[i, 2] for l in lados for i in l))
        b0, s0 = base - z0, suelo - z0
        filas = fachada.plantas(b["plantas"], alero - s0) if con else 0
        alto = (alero - s0) / filas if filas else 3.2
        c0 = tuple(float(x) for x in colores[k]) if con else (0.8, 0.8, 0.8)
        ciego = tuple(0.5 * x + 0.5 * y for x, y in zip(c0, (0.42, 0.38, 0.33)))
        u0 = 64.0 * fachada.semilla(b.get("ref") or k)
        pretil = F.tipo == "plana" and b["plantas"] > 0 and h > 2.5 and abs(cubierta.area(loc[0])) > 30
        for p, q, za, zb in saltos:
            quad([(float(p[0]), float(p[1]), za - z0), (float(q[0]), float(q[1]), za - z0), (float(q[0]), float(q[1]), zb - z0), (float(p[0]), float(p[1]), zb - z0)], 0, k, None, (*c0, 0.0))
        for i, j in lados:
            p, q = V[i], V[j]
            dx, dy = q[0] - p[0], q[1] - p[1]
            largo = math.hypot(dx, dy)
            if largo < 1e-4:
                continue
            nx, ny = dy / largo, -dx / largo  # normal hacia fuera
            s = celda + 0.35
            fuera = parcela((p[0] + q[0]) / 2 + nx * s + d["e"], (p[1] + q[1]) / 2 + ny * s + d["n"])
            medianera = fuera >= 0 and fuera != b["num"]
            propio = fuera == b["num"]
            abre = 1.0 if filas and largo >= 1.8 and not medianera else 0.0
            cc = (*(ciego if medianera else c0), abre)
            vanos = min(60, max(1, int(round(largo / 3.0))))
            sube = PRETIL if pretil and not propio and largo > 0.6 else 0.0
            v0, v1 = (b0 - s0) / alto, (alero - s0) / alto
            P = lambda a, zz: (float(a[0]), float(a[1]), float(zz))
            quad([P(p, b0), P(q, b0), P(q, alero), P(p, alero)], 0, k, [(u0, v0), (u0 + vanos, v0), (u0 + vanos, v1), (u0, v1)], cc)
            lz = (*cc[:3], 0.0)               # por encima del alero no hay huecos
            tp, tq = p[2] + sube, q[2] + sube
            if tp - alero > 0.02 and tq - alero > 0.02:
                quad([P(p, alero), P(q, alero), P(q, tq), P(p, tp)], 0, k, None, lz)
            elif tq - alero > 0.02:
                quad([P(p, alero), P(q, alero), P(q, tq)], 0, k, None, lz)
            elif tp - alero > 0.02:
                quad([P(p, alero), P(q, alero), P(p, tp)], 0, k, None, lz)
            if sube:
                pi, qi = p - (nx * GRUESO, ny * GRUESO, 0), q - (nx * GRUESO, ny * GRUESO, 0)
                quad([P(p, tp), P(q, tq), P(qi, tq), P(pi, tp)], 0, k, None, lz)
                quad([P(qi, q[2]), P(pi, p[2]), P(pi, tp), P(qi, tq)], 0, k, None, lz)
    if not caras:
        return None
    me = bpy.data.meshes.new("Edificios")
    me.from_pydata(verts, [], caras)
    me.polygons.foreach_set("material_index", np.array(mats, np.int32))
    me.attributes.new("edificio", "INT", "FACE").data.foreach_set("value", np.array(ids, np.int32))
    _poner_uv(me, d)
    if con:
        me.uv_layers.new(name="Fachada").data.foreach_set("uv", np.array(uvf, np.float32).ravel())
        me.color_attributes.new("FachadaColor", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.array(colf, np.float32).ravel())
        me.uv_layers["Orto"].active_render = True
        me.uv_layers.active = me.uv_layers["Orto"]
        me.materials.append(fachada.material())
        me.materials.append(_mat("Mapa 3D · Cubierta", img, (0.55, 0.5, 0.45)))
    else:
        me.materials.append(_mat("Mapa 3D · Blanco", None, (0.62, 0.61, 0.59), 0.85))
        me.materials.append(_mat("Mapa 3D · Blanco cubierta", None, (0.62, 0.61, 0.59), 0.85))
    me.update()
    ob = _objeto(me, col)
    ob["volumenes"] = len(set(ids))
    ob["inclinadas"] = sum(v for t, v in tipos.items() if t != "plana")
    ob["cubiertas"] = ", ".join("%s %d" % x for x in sorted(tipos.items()))
    ob["fachadas_con_foto"] = vistos
    return ob


def arbol_base(col):
    """Árbol de 1 m de alto: tronco y copa. Se puede cambiar por otro objeto en el modificador."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
    for v in bm.verts:
        r = 1 + 0.45 * noise.noise(v.co * 2.3) + 0.3 * noise.noise(v.co * 6.5) + 0.22 * noise.noise(v.co * 15.0)
        v.co = Vector((v.co.x * r * 0.27, v.co.y * r * 0.27, 0.62 + v.co.z * r * 0.36))
    tope = max(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z /= tope
    n = len(bm.faces)
    bmesh.ops.create_cone(bm, segments=6, radius1=0.028, radius2=0.018, depth=0.45, matrix=Matrix.Translation((0, 0, 0.2)))
    bm.faces.ensure_lookup_table()
    for i, f in enumerate(bm.faces):
        f.material_index, f.smooth = (0, False) if i < n else (1, False)
    me = bpy.data.meshes.new("Mapa 3D · Árbol")
    bm.to_mesh(me)
    bm.free()
    copa = _mat("Mapa 3D · Copa", None, (0.1, 0.13, 0.05), 0.9)
    nt = copa.node_tree                       # cada árbol, un verde distinto
    az, ra = nt.nodes.new("ShaderNodeObjectInfo"), nt.nodes.new("ShaderNodeValToRGB")
    ra.color_ramp.elements[0].color = (0.05, 0.085, 0.03, 1)
    ra.color_ramp.elements[1].color = (0.17, 0.19, 0.075, 1)
    az.location, ra.location = (-620, 200), (-400, 200)
    nt.links.new(az.outputs["Random"], ra.inputs[0])
    nt.links.new(ra.outputs[0], next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"])
    me.materials.append(copa)
    me.materials.append(_mat("Mapa 3D · Tronco", None, (0.12, 0.085, 0.06), 0.9))
    ob = _objeto(me, col)
    ob.hide_render = ob.hide_viewport = True
    return ob


def _nodos_arboles():
    ng = bpy.data.node_groups.new("Mapa 3D · Árboles", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    s = ng.interface.new_socket("Árbol", in_out="INPUT", socket_type="NodeSocketObject")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes.new, ng.links.new
    gi, go = N("NodeGroupInput"), N("NodeGroupOutput")
    ob, inst = N("GeometryNodeObjectInfo"), N("GeometryNodeInstanceOnPoints")
    al, gr = N("GeometryNodeInputNamedAttribute"), N("GeometryNodeInputNamedAttribute")
    al.data_type = gr.data_type = "FLOAT"
    al.inputs["Name"].default_value, gr.inputs["Name"].default_value = "altura", "giro"
    xyz, esc = N("ShaderNodeCombineXYZ"), N("ShaderNodeCombineXYZ")
    an = N("GeometryNodeInputNamedAttribute")
    an.data_type = "FLOAT"
    an.inputs["Name"].default_value = "ancho"
    L(gi.outputs["Geometry"], inst.inputs["Points"])
    L(gi.outputs["Árbol"], ob.inputs["Object"])
    L(ob.outputs["Geometry"], inst.inputs["Instance"])
    L(an.outputs["Attribute"], esc.inputs["X"])
    L(an.outputs["Attribute"], esc.inputs["Y"])
    L(al.outputs["Attribute"], esc.inputs["Z"])
    L(esc.outputs["Vector"], inst.inputs["Scale"])
    L(gr.outputs["Attribute"], xyz.inputs["Z"])
    L(xyz.outputs["Vector"], inst.inputs["Rotation"])
    L(inst.outputs["Instances"], go.inputs["Geometry"])
    for i, n in enumerate((gi, ob, al, an, gr, xyz, esc, inst, go)):
        n.location = (i * 190, 0)
    return ng, s.identifier


def _fijar(md, ident, valor):
    """Valor de una entrada del modificador (la API cambió en Blender 5)."""
    try:
        md[ident] = valor
        return
    except TypeError:
        pass
    getattr(md.properties.inputs, ident).value = valor


def arboles(d, col, z0):
    a = d["arboles"]
    if len(a):
        # en un cortado el LiDAR confunde la altura del talud con un árbol
        alr = [d["mdt"].muestra(a[:, 0] + i, a[:, 1] + j) for i, j in ((6, 0), (-6, 0), (0, 6), (0, -6))]
        a = a[np.ptp(alr, axis=0) < np.where(a[:, 2] > 15, 5.0, np.where(a[:, 2] > 8, 9.0, 14.0))]
    if not len(a):
        return None
    z = d["mdt"].muestra(a[:, 0], a[:, 1]) - z0 - 0.1
    v = np.stack([a[:, 0] - d["e"], a[:, 1] - d["n"], z], 1).astype(np.float32)
    me = bpy.data.meshes.new("Arbolado")
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    for nom, c in (("altura", a[:, 2]), ("ancho", np.minimum(a[:, 2], 4 + a[:, 2] * 0.55) * (0.85 + 0.3 * np.modf(a[:, 3] * 7.3)[0])), ("giro", a[:, 3])):
        me.attributes.new(nom, "FLOAT", "POINT").data.foreach_set("value", c.astype(np.float32))
    ob = _objeto(me, col)
    base = arbol_base(col)
    md = ob.modifiers.new("Árboles", "NODES")
    md.node_group, ident = _nodos_arboles()
    _fijar(md, ident, base)
    ob.update_tag()
    return ob


def construir(d, escena):
    if d["mdt"] is None:
        d["mdt"] = _terrarium(d)
    z0 = float(d["mdt"].muestra(d["e"], d["n"]))
    col = bpy.data.collections.new("Mapa 3D")
    escena.collection.children.link(col)
    img = None
    if d.get("orto"):
        img = bpy.data.images.load(d["orto"], check_existing=False)
        img.name = "Mapa 3D · Ortofoto"
        img.pack()                            # el .blend viaja completo
    terreno(d, col, img, z0)
    e = edificios(d, col, img, z0)
    a = arboles(d, col, z0)
    for k, v in dict(lat=d["lat"], lon=d["lon"], este=d["e"], norte=d["n"], epsg=d["epsg"], cota=z0,
                     convergencia=d["tm"].convergencia(d["lat"], d["lon"]), atribucion=" · ".join(d["atribucion"])).items():
        col[k] = v
    r = "Terreno %d m" % d["lado"]
    if e:
        r += " · %d volúmenes" % e["volumenes"]
        if e["inclinadas"]:
            r += " · %d cubiertas con forma" % e["inclinadas"]
        if e["fachadas_con_foto"]:
            r += " · %d fachadas con color real" % e["fachadas_con_foto"]
    if a:
        r += " · %d árboles" % len(a.data.vertices)
    col["resumen"] = r + " · cota %.1f m" % z0
    return col
