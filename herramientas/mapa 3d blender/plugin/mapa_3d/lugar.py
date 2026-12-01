# SPDX-License-Identifier: GPL-3.0-or-later
"""Lee un lugar: coordenadas, enlaces de Google Maps / Google Earth y archivos KML / KMZ."""
import math
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

N = r"([-+]?\d{1,3}(?:\.\d+)?)"
CORTOS = ("maps.app.goo.gl", "goo.gl")


def _valido(lat, lon):
    if not (-84 <= lat <= 84 and -180 <= lon <= 180):
        raise ValueError("Coordenadas fuera de rango")
    return lat, lon


def _url(t):
    t = urllib.parse.unquote(t)
    # el pin manda sobre el centro de la vista
    for pat in (r"!3d" + N + r"!4d" + N, r"[?&](?:q|query|ll|destination|center)=(?:loc:)?" + N + r",\s*" + N,
                r"@" + N + r"," + N, r"/(?:search|place|dir)/" + N + r",\s*\+?" + N):
        m = re.findall(pat, t)
        if m:
            return _valido(float(m[-1][0]), float(m[-1][1]))
    return None


def _gms(t):
    """37°23'14.2"N 5°59'33"W"""
    m = re.findall(r"(\d{1,3})\s*[°º]\s*(?:(\d{1,2})\s*['′’]\s*)?(?:(\d{1,2}(?:[.,]\d+)?)\s*(?:[\"″”]|'')\s*)?([NSEWO])", t, re.I)
    if len(m) != 2:
        return None
    v = []
    for g, mi, s, h in m:
        x = float(g) + float(mi or 0) / 60 + float((s or "0").replace(",", ".")) / 3600
        v.append((-x if h.upper() in "SWO" else x, h.upper()))
    if v[0][1] in "EWO":
        v.reverse()
    return _valido(v[0][0], v[1][0])


def leer(texto, abrir=None):
    """Devuelve (lat, lon). «abrir» resuelve enlaces cortos; por defecto, urllib."""
    t = (texto or "").strip().strip('"')
    if not t:
        raise ValueError("Escribe unas coordenadas o pega un enlace")
    if re.match(r"https?://", t, re.I):
        host = (urllib.parse.urlparse(t).hostname or "").lower()
        if host in CORTOS:
            t = (abrir or _resolver)(t)
        r = _url(t)
        if not r:
            raise ValueError("El enlace no lleva coordenadas: abre el sitio en Maps y copia la dirección completa")
        return r
    r = _gms(t)
    if r:
        return r
    # «37.39, -5.99» · «37,39; -5,99» · «37,39 -5,99» · «37.39 N, 5.99 W»
    num = r"([-+]?\d{1,3}[.,]\d+|[-+]?\d{1,3})"
    m = re.fullmatch(num + r"\s*[°º]?\s*([NS])?\s*(?:[;,]\s*|\s+)\s*" + num + r"\s*[°º]?\s*([EWO])?", t, re.I)
    if not m:
        raise ValueError("No entiendo el lugar. Ejemplo: 36.7407, -5.1660")
    lat, lon = float(m[1].replace(",", ".")), float(m[3].replace(",", "."))
    if (m[2] or "").upper() == "S":
        lat = -abs(lat)
    if (m[4] or "").upper() in ("W", "O"):
        lon = -abs(lon)
    return _valido(lat, lon)


def _resolver(u):
    req = urllib.request.Request(u, headers={"User-Agent": "Mapa3DBlender/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.geturl()


def leer_kml(ruta):
    """Devuelve (lat, lon, lado_m o None) del centro de lo dibujado en Google Earth."""
    if ruta.lower().endswith(".kmz"):
        with zipfile.ZipFile(ruta) as z:
            nombre = next((n for n in z.namelist() if n.lower().endswith(".kml")), None)
            if not nombre:
                raise ValueError("El KMZ no contiene ningún KML")
            if z.getinfo(nombre).file_size > 50_000_000:
                raise ValueError("KML demasiado grande")
            datos = z.read(nombre)
    else:
        with open(ruta, "rb") as f:
            datos = f.read()
    if b"<!ENTITY" in datos:
        raise ValueError("KML no admitido")
    pts = []
    for e in ET.fromstring(datos).iter():
        if e.tag.rsplit("}", 1)[-1] == "coordinates" and e.text:
            for c in e.text.split():
                p = c.split(",")
                if len(p) >= 2:
                    pts.append((float(p[1]), float(p[0])))
    if not pts:
        raise ValueError("El KML no tiene coordenadas")
    la, lo = [p[0] for p in pts], [p[1] for p in pts]
    lat, lon = _valido((min(la) + max(la)) / 2, (min(lo) + max(lo)) / 2)
    lado = max((max(la) - min(la)) * 111320, (max(lo) - min(lo)) * 111320 * math.cos(math.radians(lat)))
    return lat, lon, (lado if lado > 5 else None)
