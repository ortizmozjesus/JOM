# SPDX-License-Identifier: GPL-3.0-or-later
"""Convierte los datos descargados en objetos de Blender. Hilo principal."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.geometry import tessellate_polygon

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


def terreno(d, col, img, z0):
    """Cuadrícula exacta del ámbito al paso nativo del relieve."""
    n = max(2, int(round(d["lado"] / d["paso"]))) + 1
    m = d["lado"] / 2
    s = np.linspace(-m, m, n)
    X, Y = np.meshgrid(s, s)
    Z = d["mdt"].muestra(X + d["e"], Y + d["n"]) - z0
    v = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange(n * n, dtype=np.int32).reshape(n, n)
    c = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("Terreno")
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(c.size)
    me.loops.foreach_set("vertex_index", c.ravel())
    me.polygons.add(len(c))
    me.polygons.foreach_set("loop_start", np.arange(0, c.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(c), bool))
    _poner_uv(me, d)
    me.materials.append(_mat("Mapa 3D · Ortofoto", img, (0.35, 0.33, 0.28)))
    return _objeto(me, col)


def _dentro_poli(px, py, anillos):
    ok = np.zeros(px.shape, bool)
    for a in anillos:
        x, y = a[:, 0], a[:, 1]
        xj, yj = np.roll(x, 1), np.roll(y, 1)
        for k in range(len(a)):
            if y[k] != yj[k]:
                ok ^= ((y[k] > py) != (yj[k] > py)) & (px < (xj[k] - x[k]) * (py - y[k]) / (yj[k] - y[k]) + x[k])
    return ok


def _altura(b, nd, mdt, suelo, mds=None):
    """Altura medida con LiDAR; si no hay dato, la de OSM o la de las plantas. None = no es un volumen."""
    if b["h"]:
        return b["h"]
    pl = b["plantas"]
    if nd is not None:
        a = b["anillos"][0]
        H, W = nd.v.shape
        i0, i1 = np.clip(((np.array([a[:, 0].min(), a[:, 0].max()]) - nd.x0) / nd.c).astype(int), 0, W - 1)
        j0, j1 = np.clip((H - (np.array([a[:, 1].max(), a[:, 1].min()]) - nd.y0) / nd.c).astype(int), 0, H - 1)
        X, Y = np.meshgrid(nd.x0 + (np.arange(i0, i1 + 1) + 0.5) * nd.c, nd.y0 + (H - np.arange(j0, j1 + 1) - 0.5) * nd.c)
        dentro = _dentro_poli(X, Y, b["anillos"])
        val = nd.v[j0:j1 + 1, i0:i1 + 1][dentro] if dentro.any() else np.array([float(nd.muestra(*a.mean(0)))])
        # con menos de un tercio de celdas construidas es patio o ruina, no volumen
        alto, h = val > 1.5, 0.0
        if alto.mean() >= 0.34:
            # cota de cubierta = relieve + altura, celda a celda: en un cortado el suelo cambia bajo el edificio
            px, py = (X[dentro], Y[dentro]) if dentro.any() else a.mean(0)[:, None]
            z = mdt.muestra(px, py) + val
            if mds is not None:
                z = np.minimum(z, mds.muestra(px, py) + 1.5)
            h = float(np.median(z[alto])) - suelo
        if pl == 0:
            return h if h >= 2.2 else None
        if h >= max(2.0, pl * 1.8):
            return h
    return pl * 3.2 if pl > 0 else None


def edificios(d, col, img, z0):
    verts, caras, mats, ids = [], [], [], []
    nd, mdt, total = d.get("ndsm"), d["mdt"], 0
    for k, b in enumerate(d["edificios"]):
        ext = b["anillos"][0]
        zt = mdt.muestra(ext[:, 0], ext[:, 1]) - z0
        suelo = float(np.median(zt))
        h = _altura(b, nd, mdt, suelo + z0, d.get("mds"))
        if not h:
            continue
        base, techo = float(zt.min()) - 0.4, suelo + h
        if b.get("base"):
            base = suelo + b["base"]
        loc = [a - (d["e"], d["n"]) for a in b["anillos"]]
        tri = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in a] for a in loc])
        if not tri:
            continue
        ini, todos = len(verts), np.concatenate(loc)
        t = len(todos)
        arriba = [(float(x), float(y), techo) for x, y in todos]
        verts += arriba                       # cubierta
        for q in tri:
            p = todos[list(q)]
            ar = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[1, 1] - p[0, 1]) * (p[2, 0] - p[0, 0])
            if abs(ar) > 1e-6:
                caras.append([ini + i for i in (q if ar > 0 else q[::-1])])
                mats.append(1)
                ids.append(k)
        verts += arriba                       # fachada, con vértices propios
        verts += [(x, y, base) for x, y, _ in arriba]
        off, acum = ini + t, 0
        for r, a in enumerate(loc):
            m, x, y = len(a), a[:, 0], a[:, 1]
            area = float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
            directo = (area > 0) == (r == 0)  # exterior antihorario, huecos horarios
            for i in range(m):
                p, q = acum + i, acum + (i + 1) % m
                if not directo:
                    p, q = q, p
                caras.append([off + t + p, off + t + q, off + q, off + p])
                mats.append(0)
                ids.append(k)
            acum += m
        total += 1
    if not caras:
        return None
    me = bpy.data.meshes.new("Edificios")
    me.from_pydata(verts, [], caras)
    me.polygons.foreach_set("material_index", np.array(mats, np.int32))
    me.attributes.new("edificio", "INT", "FACE").data.foreach_set("value", np.array(ids, np.int32))
    _poner_uv(me, d)
    me.materials.append(_mat("Mapa 3D · Fachada", None, (0.60, 0.565, 0.51), 0.9))
    me.materials.append(_mat("Mapa 3D · Cubierta", img, (0.55, 0.5, 0.45)))
    me.update()
    ob = _objeto(me, col)
    ob["volumenes"] = total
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
        a = a[np.ptp(alr, axis=0) < np.where(a[:, 2] > 8, 9.0, 14.0)]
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
    if a:
        r += " · %d árboles" % len(a.data.vertices)
    col["resumen"] = r + " · cota %.1f m" % z0
    return col
