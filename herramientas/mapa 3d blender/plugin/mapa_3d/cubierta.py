# SPDX-License-Identifier: GPL-3.0-or-later
"""Forma de la cubierta: se prueban plana, una, dos y cuatro aguas contra el LiDAR y gana la que mejor encaja.
En piezas grandes que no encajan con ninguna (monumentos) la cubierta se escalona según el LiDAR.
Coordenadas en metros respecto al centro del mapa; cotas absolutas."""
import math

import bmesh
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon


def dentro_poli(px, py, anillos):
    ok = np.zeros(px.shape, bool)
    for a in anillos:
        x, y = a[:, 0], a[:, 1]
        xj, yj = np.roll(x, 1), np.roll(y, 1)
        for k in range(len(a)):
            if y[k] != yj[k]:
                ok ^= ((y[k] > py) != (yj[k] > py)) & (px < (xj[k] - x[k]) * (py - y[k]) / (yj[k] - y[k]) + x[k])
    return ok


def celdas(anillos, nd, mdt, mds):
    """Celdas LiDAR dentro del polígono: x, y, cota de cubierta, altura sobre el terreno."""
    a = anillos[0]
    H, W = nd.v.shape
    i0, i1 = np.clip(((np.array([a[:, 0].min(), a[:, 0].max()]) - nd.x0) / nd.c).astype(int), 0, W - 1)
    j0, j1 = np.clip((H - (np.array([a[:, 1].max(), a[:, 1].min()]) - nd.y0) / nd.c).astype(int), 0, H - 1)
    X, Y = np.meshgrid(nd.x0 + (np.arange(i0, i1 + 1) + 0.5) * nd.c, nd.y0 + (H - np.arange(j0, j1 + 1) - 0.5) * nd.c)
    d = dentro_poli(X, Y, anillos)
    if d.any():
        px, py, val = X[d], Y[d], nd.v[j0:j1 + 1, i0:i1 + 1][d]
    else:
        px, py = a.mean(0)[:, None]
        val = np.atleast_1d(nd.muestra(px, py))
    # cota = relieve + altura, celda a celda: en un cortado el suelo cambia bajo el edificio
    z = mdt.muestra(px, py) + val
    if mds is not None:
        z = np.minimum(z, mds.muestra(px, py) + 1.5)
    return px, py, z, val


def eje(a):
    """Dirección dominante de los lados del polígono (rad)."""
    v = np.roll(a, -1, 0) - a
    L = np.hypot(v[:, 0], v[:, 1])
    s = np.sum(L * np.exp(4j * np.arctan2(v[:, 1], v[:, 0])))
    return float(np.angle(s)) / 4


def area(a):
    x, y = a[:, 0] - a[0, 0], a[:, 1] - a[0, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


class Forma:
    """z(x, y) de la cubierta y las rectas (punto, normal) por donde se pliega."""

    def __init__(self, tipo, z, rectas):
        self.tipo, self.z, self.rectas = tipo, z, rectas


def _lin(A, z):
    """Mínimos cuadrados con un recorte de atípicos (chimeneas, antenas, bordes)."""
    ok = np.ones(len(z), bool)
    for _ in range(3):
        p = np.linalg.lstsq(A[ok], z[ok], rcond=None)[0]
        r = np.abs(A @ p - z)
        n = r <= max(0.6, 2.2 * float(np.median(r)))
        if n.sum() < max(6, 0.6 * len(z)) or (n == ok).all():
            break
        ok = n
    r = np.abs(A @ p - z)
    return p, float(np.sqrt(np.mean(np.minimum(r, 2.5) ** 2)))


def _dosaguas(o, n, c, zr, s):
    return Forma("dos aguas", lambda x, y: zr - s * np.abs((x - o[0]) * n[0] + (y - o[1]) * n[1] - c),
                 [((o[0] + c * n[0], o[1] + c * n[1]), n)])


def _cuatroaguas(o, u, n, cu, ct, Lu, Lt, ze, s):
    def z(x, y):
        pu = (x - o[0]) * u[0] + (y - o[1]) * u[1] - cu
        pt = (x - o[0]) * n[0] + (y - o[1]) * n[1] - ct
        return ze + s * np.minimum(Lt - np.abs(pt), Lu - np.abs(pu))
    cen = (o[0] + cu * u[0] + ct * n[0], o[1] + cu * u[1] + ct * n[1])
    R = [(cen, n)] if Lu >= Lt else [(cen, u)]
    for a in (1, -1):
        for b in (1, -1):
            no = (a * n[0] - b * u[0], a * n[1] - b * u[1])
            k = (Lt - Lu) / 2
            R.append(((cen[0] + no[0] * k, cen[1] + no[1] * k), no))
    return Forma("cuatro aguas", z, R)


def _niveles(o, th, px, py, z, paso=2.5):
    """Cubierta escalonada: el LiDAR se agrupa en niveles horizontales sobre una cuadrícula girada con el edificio."""
    c, s = math.cos(th), math.sin(th)
    u, t = (px - o[0]) * c + (py - o[1]) * s, -(px - o[0]) * s + (py - o[1]) * c
    u0, t0 = u.min() - paso, t.min() - paso
    w, h = int((u.max() - u0) / paso) + 2, int((t.max() - t0) / paso) + 2
    gu, gt = np.meshgrid(u0 + (np.arange(w) + 0.5) * paso, t0 + (np.arange(h) + 0.5) * paso)
    g = np.empty((h, w))
    for j in range(h):                        # muestra más cercana
        g[j] = z[((gu[j][:, None] - u) ** 2 + (gt[j][:, None] - t) ** 2).argmin(1)]

    def vecinos(m, r):
        p = np.pad(m, r, mode="edge")
        return np.array([p[j:j + h, i:i + w] for j in range(2 * r + 1) for i in range(2 * r + 1)])
    g = np.median(vecinos(g, 1), axis=0)
    # niveles: fusión sucesiva de las alturas parecidas
    orden = np.sort(z)
    cen = [float(x) for x in np.quantile(orden, np.linspace(0.02, 0.98, 14))]
    for _ in range(12):
        idx = np.abs(g[..., None] - np.array(cen)).argmin(-1)
        cen = sorted(float(np.median(g[idx == k])) for k in range(len(cen)) if (idx == k).any())
        k = 0
        while k + 1 < len(cen):
            if cen[k + 1] - cen[k] < 2.0:
                cen[k:k + 2] = [(cen[k] + cen[k + 1]) / 2]
            else:
                k += 1
    cen = np.array(cen)
    idx = np.abs(g[..., None] - cen).argmin(-1)
    for _ in range(3):                        # quita manchas sueltas: manda la mayoría
        votos = np.stack([(vecinos(idx, 1) == k).sum(0) for k in range(len(cen))])
        idx = np.where(votos.max(0) >= 5, votos.argmax(0), idx)
    for _ in range(3):                        # funde las manchas de menos de 8 celdas (50 m²) con lo que las rodea
        visto, cambio = np.zeros((h, w), bool), False
        for j0 in range(h):
            for i0 in range(w):
                if visto[j0, i0]:
                    continue
                k, pila, grupo, borde = idx[j0, i0], [(j0, i0)], [], []
                visto[j0, i0] = True
                while pila:
                    j, i = pila.pop()
                    grupo.append((j, i))
                    for a, b in ((j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)):
                        if 0 <= a < h and 0 <= b < w:
                            if idx[a, b] != k:
                                borde.append(idx[a, b])
                            elif not visto[a, b]:
                                visto[a, b] = True
                                pila.append((a, b))
                if len(grupo) < 8 and borde:
                    n = np.bincount(borde).argmax()
                    for j, i in grupo:
                        idx[j, i] = n
                    cambio = True
        if not cambio:
            break

    def nivel(x, y):
        a, b = (x - o[0]) * c + (y - o[1]) * s, -(x - o[0]) * s + (y - o[1]) * c
        i, j = int(np.clip((a - u0) / paso, 0, w - 1)), int(np.clip((b - t0) / paso, 0, h - 1))
        return float(cen[idx[j, i]])
    R = []
    for i in range(1, w):                     # solo se corta donde cambia el nivel
        if (idx[:, i] != idx[:, i - 1]).any():
            k = u0 + i * paso
            R.append(((o[0] + k * c, o[1] + k * s), (c, s)))
    for j in range(1, h):
        if (idx[j] != idx[j - 1]).any():
            k = t0 + j * paso
            R.append(((o[0] - k * s, o[1] + k * c), (-s, c)))
    f = Forma("escalonada", None, R)
    f.nivel = nivel
    return f


def forma(loc, techo, cel, teja=False):
    """Mejor cubierta para un polígono. cel = (x, y, z) del LiDAR en coordenadas locales, ya sin celdas bajas.
    Si la ortofoto muestra teja, basta una mejora menor para aceptar una cubierta inclinada."""
    plana = Forma("plana", lambda x, y: np.full(np.shape(x), techo), [])
    if cel is None:
        return plana
    px, py, z = cel
    ext = loc[0]
    S = abs(area(ext))
    if len(z) < (6 if teja else 9) or S < (22 if teja else 35):
        return plana
    q, mas, m1 = (0.92, 0.04, 0.10) if teja else (0.76, 0.14, 0.12)
    base = float(np.median(z))
    r0 = float(np.sqrt(np.mean(np.minimum(np.abs(z - base), 2.5) ** 2)))
    mejor, rm = plana, r0
    th, o = eje(ext), ext.mean(0)
    dx, dy = px - o[0], py - o[1]
    # una agua: plano cualquiera
    A = np.stack([np.ones_like(dx), dx, dy], 1)
    p, r = _lin(A, z)
    pend = math.hypot(p[1], p[2])
    if m1 < pend < 0.9 and r < rm * q and rm - r > mas:
        a0, a1, a2 = p
        mejor, rm = Forma("una agua", lambda x, y: a0 + a1 * (x - o[0]) + a2 * (y - o[1]), []), r
    for k in (0, 1):
        u = (math.cos(th + k * math.pi / 2), math.sin(th + k * math.pi / 2))
        n = (-u[1], u[0])
        eu, et = (ext - o) @ u, (ext - o) @ n
        Lu, Lt = np.ptp(eu) / 2, np.ptp(et) / 2
        cu, ct = (eu.max() + eu.min()) / 2, (et.max() + et.min()) / 2
        if Lt < 2.2 or Lu < 2.2 or S / (4 * Lu * Lt) < 0.5:
            continue
        pu, pt = dx * u[0] + dy * u[1], dx * n[0] + dy * n[1]
        if Lt < 22:
            for c in ct + np.linspace(-0.45, 0.45, 13) * Lt:
                p, r = _lin(np.stack([np.ones_like(pt), -np.abs(pt - c)], 1), z)
                if m1 < p[1] < 1.2 and r < rm * (q if mejor is plana else 0.93) and r0 - r > mas:
                    mejor, rm = _dosaguas(o, n, float(c), float(p[0]), float(p[1])), r
        if k == 0 and S / (4 * Lu * Lt) > 0.72 and min(Lu, Lt) < 22:
            d = np.minimum(Lt - np.abs(pt - ct), Lu - np.abs(pu - cu))
            p, r = _lin(np.stack([np.ones_like(d), d], 1), z)
            if m1 < p[1] < 1.2 and r < rm * (q if mejor is plana else 0.93) and r0 - r > mas:
                mejor, rm = _cuatroaguas(o, u, n, cu, ct, Lu, Lt, float(p[0]), float(p[1])), r
    if S > 220 and rm > 1.0 and 30 <= len(z) <= 6000:
        return _niveles(o, th, px, py, z)
    return mejor


def forma_osm(loc, techo, tags):
    """Cubierta según las etiquetas roof:shape y roof:height de OpenStreetMap."""
    ext, t = loc[0], tags.get("forma")
    if t in ("gabled", "hipped", "pyramidal") and len(loc) == 1 and abs(area(ext)) > 20:
        th, o = eje(ext), ext.mean(0)
        ejes = []
        for k in (0, 1):
            u = (math.cos(th + k * math.pi / 2), math.sin(th + k * math.pi / 2))
            n = (-u[1], u[0])
            eu, et = (ext - o) @ u, (ext - o) @ n
            ejes.append((np.ptp(eu) / 2, np.ptp(et) / 2, u, n, (eu.max() + eu.min()) / 2, (et.max() + et.min()) / 2))
        Lu, Lt, u, n, cu, ct = max(ejes, key=lambda e: e[0])   # la cumbrera, por el lado largo
        alto = min(tags.get("alto_tejado") or Lt * 0.4, 8.0)
        s = alto / max(Lt, 0.5)
        if t == "gabled":
            return _dosaguas(o, n, ct, techo, s)
        return _cuatroaguas(o, u, n, cu, ct, Lu, Lt, techo - alto, s)
    return Forma("plana", lambda x, y: np.full(np.shape(x), techo), [])


def malla(loc, f, zmin):
    """Corta la planta por los pliegues. Devuelve vértices 3D, triángulos y lados del contorno (orden antihorario). None si falla."""
    todos = np.concatenate(loc)
    tri = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in a] for a in loc])
    bm = bmesh.new()
    vs = [bm.verts.new((p[0], p[1], 0)) for p in todos]
    for q in tri:
        p = todos[list(q)]
        ar = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[1, 1] - p[0, 1]) * (p[2, 0] - p[0, 0])
        try:
            bm.faces.new([vs[i] for i in (q if ar > 0 else q[::-1])])
        except ValueError:
            pass
    x0, x1 = todos.min(0), todos.max(0)
    for co, no in f.rectas:
        esq = [(a - co[0]) * no[0] + (b - co[1]) * no[1] for a in (x0[0], x1[0]) for b in (x0[1], x1[1])]
        if min(esq) < -1e-3 and max(esq) > 1e-3:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4, plane_co=(co[0], co[1], 0), plane_no=(no[0], no[1], 0))
    bm.verts.index_update()
    xy = np.array([v.co[:2] for v in bm.verts], dtype=np.float64)
    pts, tris, lados, saltos, per = [], [], [], [], 0.0
    if f.z is None:                           # escalonada: cada cara en su nivel, con muros entre niveles
        zc, mapa = {}, {}
        for c in bm.faces:
            m = c.calc_center_median()
            zc[c] = max(f.nivel(m.x, m.y), zmin)

        def punto(v, z):
            k = (v.index, z)
            if k not in mapa:
                mapa[k] = len(pts)
                pts.append((xy[v.index][0], xy[v.index][1], z))
            return mapa[k]
        for c in bm.faces:
            ids = [punto(v, zc[c]) for v in c.verts]
            tris += [(ids[0], ids[i], ids[i + 1]) for i in range(1, len(ids) - 1)]
        for e in bm.edges:
            if len(e.link_loops) == 1:
                l = e.link_loops[0]
                lados.append((punto(l.vert, zc[l.face]), punto(l.link_loop_next.vert, zc[l.face])))
                per += e.calc_length()
            elif len(e.link_loops) == 2:
                l1, l2 = e.link_loops
                z1, z2 = zc[l1.face], zc[l2.face]
                if abs(z1 - z2) > 0.05:
                    l = l1 if z1 > z2 else l2 # el muro mira hacia el lado bajo
                    saltos.append((xy[l.vert.index], xy[l.link_loop_next.vert.index], min(z1, z2), max(z1, z2)))
        V = np.array(pts)
    else:
        z = np.maximum(f.z(xy[:, 0], xy[:, 1]), zmin)
        V = np.column_stack([xy, z])
        for c in bm.faces:
            ids = [v.index for v in c.verts]
            tris += [(ids[0], ids[i], ids[i + 1]) for i in range(1, len(ids) - 1)]
        for e in bm.edges:
            if len(e.link_loops) == 1:
                l = e.link_loops[0]
                lados.append((l.vert.index, l.link_loop_next.vert.index))
                per += e.calc_length()
    bm.free()
    real = sum(float(np.hypot(*(np.roll(a, -1, 0) - a).T).sum()) for a in loc)
    if not tris or abs(per - real) > 0.01 * real + 0.05:
        return None
    return V, tris, lados, saltos
