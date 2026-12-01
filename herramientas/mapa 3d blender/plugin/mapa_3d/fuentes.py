# SPDX-License-Identifier: GPL-3.0-or-later
"""Descargas. España: IGN (MDT05, MDS LiDAR, PNOA) y Catastro. Resto del mundo: Terrain Tiles, Sentinel-2 y OSM.
Este módulo no usa bpy: se ejecuta en un hilo."""
import hashlib
import concurrent.futures
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import numpy as np

from .geo import TM, mercator

UA = {"User-Agent": "Mapa3DBlender/1.0"}
ATRIB_ES = "MDT, MDS y PNOA CC BY 4.0 scne.es"
ATRIB_CAT = "Dirección General del Catastro"
ATRIB_OSM = "© OpenStreetMap contributors"
ATRIB_MUNDO = "Relieve: Terrain Tiles (Mapzen, AWS Open Data)"
ATRIB_SAT = "Sentinel-2 cloudless (s2maps.eu) por EOX, datos Copernicus Sentinel modificados 2016 y 2017"
SAT_MIN = 1500


class Cancelado(Exception):
    pass


class Red:
    def __init__(self, cache, aviso=lambda t: None, parar=lambda: False):
        self.cache, self.aviso, self.parar = cache, aviso, parar
        os.makedirs(cache, exist_ok=True)

    def ruta(self, url, ext="", datos=None):
        k = hashlib.sha1((url + (datos or "")).encode()).hexdigest()[:20]
        return os.path.join(self.cache, k + ext)

    def bajar(self, url, ext="", datos=None, tipo=None, intentos=3, espera=90):
        """Descarga con caché. «tipo»: texto que debe contener Content-Type."""
        p = self.ruta(url, ext, datos)
        if os.path.exists(p) and os.path.getsize(p):
            return p
        error = None
        for i in range(intentos):
            if self.parar():
                raise Cancelado()
            try:
                cuerpo = urllib.parse.urlencode({"data": datos}).encode() if datos else None
                with urllib.request.urlopen(urllib.request.Request(url, data=cuerpo, headers=UA), timeout=espera) as r:
                    ct, b = r.headers.get("Content-Type", ""), r.read()
                if tipo and tipo not in ct:
                    raise OSError("respuesta inesperada (%s)" % ct.split(";")[0])
                with open(p + ".tmp", "wb") as f:
                    f.write(b)
                os.replace(p + ".tmp", p)
                return p
            except urllib.error.HTTPError as e:
                error = e
                if e.code in (400, 403, 404):
                    break
            except OSError as e:
                error = e
            time.sleep(1.5 * (i + 1))
        raise OSError("%s: %s" % (urllib.parse.urlparse(url).hostname, error))


class Malla:
    """Ráster de alturas con origen en la esquina inferior izquierda; fila 0 = norte."""

    def __init__(self, v, x0, y0, c):
        self.v, self.x0, self.y0, self.c = v, x0, y0, c

    def muestra(self, x, y):
        h, w = self.v.shape
        fx = np.clip((np.asarray(x) - self.x0) / self.c - 0.5, 0, w - 1)
        fy = np.clip(h - 0.5 - (np.asarray(y) - self.y0) / self.c, 0, h - 1)
        ix, iy = np.minimum(fx.astype(int), w - 2), np.minimum(fy.astype(int), h - 2)
        tx, ty = fx - ix, fy - iy
        v = self.v
        return ((v[iy, ix] * (1 - tx) + v[iy, ix + 1] * tx) * (1 - ty)
                + (v[iy + 1, ix] * (1 - tx) + v[iy + 1, ix + 1] * tx) * ty)

    def cubica(self, x, y):
        """Interpolación Catmull-Rom: pasa por los datos y no deja facetas."""
        h, w = self.v.shape
        fx = np.clip((np.asarray(x) - self.x0) / self.c - 0.5, 0, w - 1)
        fy = np.clip(h - 0.5 - (np.asarray(y) - self.y0) / self.c, 0, h - 1)
        ix, iy = np.floor(fx).astype(int), np.floor(fy).astype(int)

        def pesos(t):
            return (-0.5 * t + t * t - 0.5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3, 0.5 * t + 2 * t * t - 1.5 * t ** 3, 0.5 * (t ** 3 - t * t))
        px, py = pesos(fx - ix), pesos(fy - iy)
        out = 0.0
        for j in range(4):
            fila = self.v[np.clip(iy + j - 1, 0, h - 1), np.clip(ix - 1, 0, w - 1)] * px[0]
            for i in range(1, 4):
                fila = fila + self.v[np.clip(iy + j - 1, 0, h - 1), np.clip(ix + i - 1, 0, w - 1)] * px[i]
            out = out + fila * py[j]
        return out


def _asc(ruta):
    with open(ruta, "rb") as f:
        lin = f.read().split(b"\n")
    i = next((k for k, l in enumerate(lin) if l.strip().lower().startswith(b"ncols")), None)
    if i is None:
        os.remove(ruta)
        raise OSError("el servicio no devolvió alturas")
    cab = {}
    while True:
        p = lin[i].split()
        if len(p) != 2 or not p[0][:1].isalpha():
            break
        cab[p[0].lower().decode()] = float(p[1])
        i += 1
    w, h = int(cab["ncols"]), int(cab["nrows"])
    try:
        v = np.array(b" ".join(lin[i:i + h]).split(), dtype=np.float64).reshape(h, w)
    except ValueError:
        os.remove(ruta)
        raise OSError("descarga incompleta, repite la importación")
    nod = cab.get("nodata_value")
    v[(v < -400) | (v > 5000)] = np.nan
    if nod is not None:
        v[v == nod] = np.nan
    return Malla(v, cab["xllcorner"], cab["yllcorner"], cab.get("cellsize") or cab["dx"])


def _wcs(red, base, cob, caja, crs=None):
    x0, y0, x1, y1 = caja
    u = (base + "?request=GetCoverage&service=WCS&version=2.0.1&coverageId=%s&subset=x(%.2f,%.2f)&subset=y(%.2f,%.2f)&format=application/asc"
         % (cob, x0, x1, y0, y1))
    if crs:
        e = "http://www.opengis.net/def/crs/EPSG/0/%d" % crs
        u += "&subsettingCrs=%s&outputCrs=%s" % (e, e)
    return _asc(red.bajar(u, ".asc"))


# ---------------------------------------------------------------- España
def posible_espana(lat, lon):
    return (35.1 <= lat <= 43.9 and -9.5 <= lon <= 4.5) or (27.5 <= lat <= 29.6 and -18.3 <= lon <= -13.3)


def espana(red, lat, lon, lado, px, edif, veg):
    can = lat < 30
    tm = TM(-15 if can else -3)
    e, n = (float(v) for v in tm.directa(lat, lon))
    epsg = 4083 if can else 25830
    m = lado / 2
    caja = (e - m, n - m, e + m, n + m)
    # se pide alineado a 5 m: así el servicio no remuestrea el relieve
    mar = (math.floor((e - m) / 5) * 5 - 15, math.floor((n - m) / 5) * 5 - 15, math.ceil((e + m) / 5) * 5 + 15, math.ceil((n + m) / 5) * 5 + 15)
    red.aviso("Relieve del IGN")
    mdt = _wcs(red, "https://servicios.idee.es/wcs-inspire/mdt", "Elevacion%d_5" % epsg, mar)
    ok = np.isfinite(mdt.v)
    if ok.mean() < 0.5 or (mdt.v[ok] != 0).mean() < 0.2:
        raise OSError("sin cobertura del IGN en este punto")
    mdt.v[~ok] = 0.0
    out = dict(modo="España", tm=tm, e=e, n=n, lat=lat, lon=lon, lado=lado, epsg=epsg, mdt=mdt, paso=5.0,
               edificios=[], arboles=np.zeros((0, 4)), avisos=[], atribucion=[ATRIB_ES], uv=None)
    red.aviso("Ortofoto PNOA")
    u = ("https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=OI.OrthoimageCoverage&STYLES="
         "&CRS=EPSG:%d&BBOX=%.2f,%.2f,%.2f,%.2f&WIDTH=%d&HEIGHT=%d&FORMAT=image/jpeg" % (25828 if can else 25830, *caja, px, px))
    out["orto"] = red.bajar(u, ".jpg", tipo="image/jpeg")
    crs = 4083 if can else None
    nedi = None
    if edif or veg:
        red.aviso("Alturas LiDAR")
        try:
            nedi = _wcs(red, "https://wcs-mds.idee.es/mds", "mdsn_e025", mar, crs)
            nedi.v[~np.isfinite(nedi.v)] = 0
            mds = _wcs(red, "https://wcs-mds.idee.es/mds", "mds05", mar, crs)
            mds.v[~np.isfinite(mds.v)] = 9999
            p = np.pad(mds.v, 1, mode="edge")   # máximo de cada celda y sus vecinas: techo de la cota
            h, w = mds.v.shape
            mds.v = np.max([p[j:j + h, i:i + w] for j in range(3) for i in range(3)], axis=0)
            out["mds"] = mds
        except OSError as x:
            out["avisos"].append("Sin alturas LiDAR de edificios: uso las plantas del Catastro (%s)" % x)
    if edif:
        red.aviso("Edificios del Catastro")
        try:
            out["edificios"] = catastro(red, caja, 32628 if can else 25830)
            out["atribucion"].append(ATRIB_CAT)
        except OSError as x:
            out["avisos"].append("Catastro no responde (%s)" % x)
        if not out["edificios"]:            # Navarra y País Vasco tienen catastro propio
            red.aviso("Edificios de OpenStreetMap")
            try:
                out["edificios"] = osm(red, tm, caja)
                out["atribucion"] = [ATRIB_ES, ATRIB_OSM]
            except OSError as x:
                out["avisos"].append("OpenStreetMap no responde: prueba en un minuto (%s)" % x)
    if veg:
        red.aviso("Vegetación LiDAR")
        try:
            nveg = _wcs(red, "https://wcs-mds.idee.es/mds", "mdsn_v025", mar, crs)
            nveg.v[~np.isfinite(nveg.v)] = 0
            out["arboles"] = arboles(nveg, nedi, caja)
        except OSError as x:
            out["avisos"].append("Sin vegetación LiDAR (%s)" % x)
    out["ndsm"] = nedi
    return out


def _local(t):
    return t.rsplit("}", 1)[-1]


def _anillo(t):
    a = np.array(t.split(), dtype=np.float64).reshape(-1, 2)
    return a[:-1] if len(a) > 1 and np.allclose(a[0], a[-1], rtol=0, atol=1e-3) else a


def _parte(b):
    plantas, polis = 0, []
    for q in b.iter():
        k = _local(q.tag)
        if k == "numberOfFloorsAboveGround" and q.text:
            plantas = int(float(q.text))
        elif k == "PolygonPatch":
            ext, ints = None, []
            for z in q:
                pl = next((w for w in z.iter() if _local(w.tag) == "posList"), None)
                if pl is None or not pl.text:
                    continue
                a = _anillo(pl.text)
                if len(a) < 3:
                    continue
                if _local(z.tag) == "exterior":
                    ext = a
                else:
                    ints.append(a)
            if ext is not None:
                polis.append([ext] + ints)
    return plantas, polis


def catastro(red, caja, epsg):
    res = {}

    def trozo(x0, y0, x1, y1, prof):
        u = ("https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx?service=wfs&version=2&request=getfeature&typenames=BU.BUILDINGPART"
             "&SRSname=EPSG::%d&bbox=%.1f,%.1f,%.1f,%.1f" % (epsg, x0, y0, x1, y1))
        p = red.bajar(u, ".gml")
        cont = 0
        try:
            raiz = ET.parse(p).getroot()
        except ET.ParseError:
            os.remove(p)
            raise OSError("respuesta incompleta")
        for b in raiz.iter():
            if _local(b.tag) != "BuildingPart":
                continue
            cont += 1
            ident = next(iter(b.attrib.values()), "%s-%d" % (p, cont))
            plantas, polis = _parte(b)
            for k, pol in enumerate(polis):
                ref = ident.split(".")[-1].split("_")[0]
                res["%s#%d" % (ident, k)] = dict(anillos=pol, plantas=plantas, h=None, ref=ref if len(ref) == 14 else None)
        if cont >= 4900 and prof < 4:
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            for c in ((x0, y0, mx, my), (mx, y0, x1, my), (x0, my, mx, y1), (mx, my, x1, y1)):
                trozo(*c, prof + 1)

    x0, y0, x1, y1 = caja
    k = max(1, math.ceil((x1 - x0) / 600))
    s = (x1 - x0) / k
    for i in range(k):
        for j in range(k):
            red.aviso("Edificios del Catastro %d/%d" % (i * k + j + 1, k * k))
            trozo(x0 + i * s, y0 + j * s, x0 + (i + 1) * s, y0 + (j + 1) * s, 0)
    return [r for r in res.values() if _dentro(r["anillos"][0], caja)]


def fotos_fachada(red, d, tope):
    """Foto de fachada de las parcelas más cercanas al centro. Solo se usa para sacar su color."""
    d["cache_color"] = os.path.join(red.cache, "colores_fachada_2.json")
    try:
        with open(d["cache_color"], encoding="utf8") as f:
            d["colores"] = json.load(f)
    except (OSError, ValueError):
        d["colores"] = {}
    dist = {}
    for b in d["edificios"]:
        r = b.get("ref")
        if r and b["plantas"] > 0:
            c = b["anillos"][0].mean(0) - (d["e"], d["n"])
            dist[r] = min(dist.get(r, 1e9), float(c @ c))
    refs = [r for r in sorted(dist, key=dist.get)[:tope] if r not in d["colores"]]
    d["fotos"] = {}
    if not refs:
        return

    def una(r):
        u = "https://ovc.catastro.meh.es/OVCServWeb/OVCWcfLibres/OVCFotoFachada.svc/RecuperarFotoFachadaGet?ReferenciaCatastral=" + r
        try:
            return r, red.bajar(u, ".jpg", tipo="image/jpeg", intentos=1, espera=25)
        except OSError:
            return r, None

    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for k, (r, p) in enumerate(ex.map(una, refs)):
            red.aviso("Fotos de fachada %d/%d" % (k + 1, len(refs)))
            if p:
                d["fotos"][r] = p
    if len(refs) >= 10 and len(d["fotos"]) < len(refs) * 0.5:
        d["avisos"].append("Catastro solo ha dado %d de %d fotos de fachada" % (len(d["fotos"]), len(refs)))


def _dentro(a, caja):
    x, y = a.mean(0)
    return caja[0] < x < caja[2] and caja[1] < y < caja[3]


def arboles(nveg, nedi, caja, hmin=2.5, tope=15000):
    """Máximos locales del ráster de vegetación: un árbol por copa. Devuelve x, y, altura, giro."""
    v = nveg.v
    h, w = v.shape
    iy, ix = np.where((v >= hmin) & (v < 45))
    x = nveg.x0 + (ix + 0.5) * nveg.c
    y = nveg.y0 + (h - iy - 0.5) * nveg.c
    ok = (x > caja[0] + 2) & (x < caja[2] - 2) & (y > caja[1] + 2) & (y < caja[3] - 2)
    if nedi is not None and nedi.v.shape == v.shape:
        ok &= nedi.v[iy, ix] < 2
    ix, iy, x, y = ix[ok], iy[ok], x[ok], y[ok]
    libre = np.ones_like(v, bool)
    rng = np.random.default_rng(7)
    out = []
    for k in np.argsort(-v[iy, ix], kind="stable"):
        if not libre[iy[k], ix[k]]:
            continue
        alt = v[iy[k], ix[k]]
        r = int(round(min(max(alt * 0.28, 2.5), 5.0) / nveg.c))
        libre[max(0, iy[k] - r):iy[k] + r + 1, max(0, ix[k] - r):ix[k] + r + 1] = False
        out.append((x[k] + rng.uniform(-1, 1), y[k] + rng.uniform(-1, 1), alt, rng.uniform(0, 2 * math.pi)))
    if len(out) > tope:                     # reparte el recorte por todo el ámbito
        out = [out[i] for i in rng.choice(len(out), tope, replace=False)]
    return np.array(out).reshape(-1, 4)


# ---------------------------------------------------------------- resto del mundo
def _num(s):
    try:
        return float(str(s).lower().replace("m", "").replace(",", ".").strip())
    except ValueError:
        return None


def osm(red, tm, caja):
    xs, ys = np.array([caja[0], caja[2], caja[2], caja[0]]), np.array([caja[1], caja[1], caja[3], caja[3]])
    la, lo = tm.inversa(xs, ys)
    b = "%.6f,%.6f,%.6f,%.6f" % (la.min(), lo.min(), la.max(), lo.max())
    q = '[out:json][timeout:60];(way["building"](%s);way["building:part"](%s);relation["building"]["type"="multipolygon"](%s););out geom;' % (b, b, b)
    error = None
    for s in ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            p = red.bajar(s, ".json", datos=q, tipo="json", intentos=2, espera=75)
            with open(p, encoding="utf8") as f:
                js = json.load(f)
            if js.get("remark") and not js.get("elements"):
                raise ValueError(js["remark"])
            break
        except (OSError, ValueError) as x:
            error = x
            if os.path.exists(red.ruta(s, ".json", q)):
                os.remove(red.ruta(s, ".json", q))
    else:
        raise OSError(str(error))

    def metros(g):
        e, n = tm.directa(np.array([p["lat"] for p in g]), np.array([p["lon"] for p in g]))
        a = np.stack([e, n], 1)
        return a[:-1] if len(a) > 1 and np.allclose(a[0], a[-1], rtol=0, atol=1e-3) else a

    out = []
    for el in js.get("elements", []):
        t = el.get("tags", {})
        geom = el.get("geometry") or []
        if el["type"] == "way" and len(geom) > 3 and geom[0] == geom[-1]:
            polis = [[metros(geom)]]
        elif el["type"] == "relation":
            m = [x for x in el.get("members", []) if len(x.get("geometry") or []) > 3 and x["geometry"][0] == x["geometry"][-1]]
            fuera = [metros(x["geometry"]) for x in m if x.get("role") == "outer"]
            dentro = [metros(x["geometry"]) for x in m if x.get("role") == "inner"]
            polis = [[f] + (dentro if len(fuera) == 1 else []) for f in fuera]
        else:
            continue
        for a in polis:
            if len(a[0]) > 2 and _dentro(a[0], caja):
                out.append(dict(anillos=a, plantas=int(_num(t.get("building:levels")) or 2), h=_num(t.get("height")), base=_num(t.get("min_height")) or 0.0,
                                forma=t.get("roof:shape"), alto_tejado=_num(t.get("roof:height"))))
    return out


def mundo(red, lat, lon, lado, px, edif, veg):
    tm = TM(lon, 1.0, 0.0)
    e, n = (float(v) for v in tm.directa(lat, lon))
    m = lado / 2
    caja = (e - m, n - m, e + m, n + m)
    mar = m + 40
    xs, ys = np.array([-mar, mar, mar, -mar]) + e, np.array([-mar, -mar, mar, mar]) + n
    mx, my = mercator(*tm.inversa(xs, ys))
    z = 14
    total = 2 * math.pi * 6378137.0
    tile = total / 2 ** z
    c0, c1 = int((mx.min() + total / 2) // tile), int((mx.max() + total / 2) // tile)
    f0, f1 = int((total / 2 - my.max()) // tile), int((total / 2 - my.min()) // tile)
    teselas = []
    for f in range(f0, f1 + 1):
        for c in range(c0, c1 + 1):
            red.aviso("Relieve %d/%d" % (len(teselas) + 1, (c1 - c0 + 1) * (f1 - f0 + 1)))
            teselas.append((c - c0, f - f0, red.bajar("https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png" % (z, c, f), ".png", tipo="image/png")))
    g = (float(mx.min()), float(my.min()), float(mx.max()), float(my.max()))
    out = dict(modo="Mundo", tm=tm, e=e, n=n, lat=lat, lon=lon, lado=lado, epsg=0, paso=max(5.0, lado / 200), mdt=None, uv=g, orto=None,
               terrarium=dict(teselas=teselas, cols=c1 - c0 + 1, fils=f1 - f0 + 1, x0=c0 * tile - total / 2, y1=total / 2 - f0 * tile, tile=tile),
               edificios=[], arboles=np.zeros((0, 4)), avisos=[], atribucion=[ATRIB_MUNDO], ndsm=None)
    p = min(px, 2048)
    u = ("https://tiles.maps.eox.at/wms?service=WMS&version=1.1.1&request=GetMap&layers=s2cloudless_3857&styles=&srs=EPSG:3857"
         "&bbox=%.2f,%.2f,%.2f,%.2f&width=%d&height=%d&format=image/jpeg" % (*g, p, p))
    if lado >= SAT_MIN:
        red.aviso("Imagen de satélite")
        try:
            out["orto"] = red.bajar(u, ".jpg", tipo="image/jpeg")
            out["atribucion"].append(ATRIB_SAT)
        except OSError as x:
            out["avisos"].append("Sin imagen de satélite (%s)" % x)
    else:
        out["avisos"].append("Fuera de España la imagen libre es de 10 m por píxel: se usa a partir de %d m de lado" % SAT_MIN)
    if edif:
        red.aviso("Edificios de OpenStreetMap")
        try:
            out["edificios"] = osm(red, tm, caja)
            out["atribucion"].append(ATRIB_OSM)
        except OSError as x:
            out["avisos"].append("OpenStreetMap no responde: prueba en un minuto (%s)" % x)
    if veg:
        out["avisos"].append("Fuera de España no hay arbolado LiDAR")
    return out


def descargar(red, lat, lon, lado, px, edif=True, veg=True, fuente="AUTO", estilo="BLANCO", fotos=120):
    d = _descargar(red, lat, lon, lado, px, edif, veg, fuente)
    d["estilo"] = estilo
    if estilo == "COLOR" and fotos and d["edificios"]:
        fotos_fachada(red, d, fotos)
    return d


def _descargar(red, lat, lon, lado, px, edif, veg, fuente):
    if fuente == "ES" or (fuente == "AUTO" and posible_espana(lat, lon)):
        try:
            return espana(red, lat, lon, lado, px, edif, veg)
        except OSError as x:
            if fuente == "ES":
                raise
            d = mundo(red, lat, lon, lado, px, edif, veg)
            d["avisos"].insert(0, "Uso datos mundiales: %s" % x)
            return d
    return mundo(red, lat, lon, lado, px, edif, veg)
