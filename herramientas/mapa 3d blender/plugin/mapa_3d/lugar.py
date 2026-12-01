# SPDX-License-Identifier: GPL-3.0-or-later
"""Lee un lugar: coordenadas, enlaces de Google Maps / Google Earth y archivos KML / KMZ."""
import json
import math
import re
import unicodedata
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
    t = urllib.parse.unquote(urllib.parse.unquote(t))   # los enlaces pasan a veces por consent.google.com
    g = _gms(limpia(t.replace("+", " ").split("/@")[0].rsplit("/", 1)[-1])) if "°" in t else None
    if g:
        return g
    # el pin manda sobre el centro de la vista
    for pat in (r"!3d" + N + r"!4d" + N, r"[?&](?:q|query|ll|destination|center)=(?:loc:)?" + N + r",\s*" + N,
                r"@" + N + r"," + N, r"/(?:search|place|dir)/" + N + r",\s*\+?" + N):
        m = re.findall(pat, t)
        if m:
            return _valido(float(m[-1][0]), float(m[-1][1]))
    return None


def _gms(t):
    """37°23'14.2"N 5°59'33"W"""
    m = re.findall(r"(\d{1,3}(?:[.,]\d+)?)\s*[°º]\s*(?:(\d{1,2})\s*['′’]\s*)?(?:(\d{1,2}(?:[.,]\d+)?)\s*(?:[\"″”]|'')\s*)?([NSEWO])", t, re.I)
    if len(m) != 2:
        return None
    v = []
    for g, mi, s, h in m:
        x = float(g.replace(",", ".")) + float(mi or 0) / 60 + float((s or "0").replace(",", ".")) / 3600
        v.append((-x if h.upper() in "SWO" else x, h.upper()))
    if v[0][1] in "EWO":
        v.reverse()
    return _valido(v[0][0], v[1][0])


def limpia(texto):
    """Normaliza lo que llega del portapapeles: espacios raros, guiones tipográficos, comillas, paréntesis."""
    t = re.sub("[\u00ba\u02da]", "°", texto or "")
    t = re.sub("[\u2032\u2019\u2018\u00b4]", "'", re.sub("[\u2033\u201c\u201d]", '"', t))
    t = unicodedata.normalize("NFKC", t)
    t = re.sub("[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", t)
    t = re.sub("[\u2010-\u2015\u2212]", "-", t)
    t = re.sub(r"\s+", " ", t).strip()
    m = re.search(r"https?://\S+", t)          # texto compartido desde el móvil: nombre + enlace
    if m:
        return m.group(0).rstrip(").,;")
    return t.strip("\"'()[]{}<> ")


def leer(texto, abrir=None, buscar=None):
    """Devuelve (lat, lon) de coordenadas, enlace, código Plus completo o dirección."""
    t = limpia(texto)
    if not t:
        raise ValueError("Escribe unas coordenadas o pega un enlace")
    if re.match(r"(www\.)?google\.[a-z.]+/maps|maps\.app\.goo\.gl/|goo\.gl/maps|maps\.google\.|earth\.google\.", t, re.I):
        t = "https://" + t
    if re.match(r"https?://", t, re.I):
        host = (urllib.parse.urlparse(t).hostname or "").lower()
        if host in CORTOS:
            t = (abrir or _resolver)(t)
        r = _url(t)
        if not r:
            # enlaces del móvil: solo traen el nombre del sitio
            m = re.search(r"/(?:place|search)/([^/@?]+)|[?&](?:q|query)=([^&]+)", urllib.parse.unquote(t))
            if m:
                return (buscar or _buscar)(urllib.parse.unquote_plus(m[1] or m[2]))
            raise ValueError("El enlace no lleva coordenadas: en Maps, clic derecho en el sitio y pulsa los números para copiarlos")
        return r
    r = _gms(t)
    if r:
        return r
    # «37.39, -5.99» · «37,39; -5,99» · «37,39 -5,99» · «37.39 N, 5.99 W»
    num = r"([-+]?\d{1,3}[.,]\d+|[-+]?\d{1,3})"
    t2 = re.sub(r"(?i)\b(lat(itud|itude)?|lon(g|gitud|gitude)?|lng)\b\s*[:=]?\s*", "", t).strip(" ,;")
    m = re.fullmatch(num + r"\s*[°º]?\s*([NS])?\s*(?:[;,]\s*|\s+)\s*" + num + r"\s*[°º]?\s*([EWO])?\.?", t2, re.I)
    if not m:
        r = _plus(t)
        if r:
            return r
        if re.search(r"[A-Za-zÀ-ÿ]{3}", t):
            return (buscar or _buscar)(t)
        raise ValueError("No entiendo el lugar. Ejemplo: 36.7407, -5.1660")
    lat, lon = float(m[1].replace(",", ".")), float(m[3].replace(",", "."))
    if (m[2] or "").upper() == "S":
        lat = -abs(lat)
    if (m[4] or "").upper() in ("W", "O"):
        lon = -abs(lon)
    return _valido(lat, lon)


def _plus(t):
    """Código Plus completo (8CXX+XX), por ejemplo 8CWWPXPR+4C."""
    m = re.match(r"([23456789CFGHJMPQRVWX]{8})\+([23456789CFGHJMPQRVWX]{2,3})?", t.upper())
    if not m:
        return None
    alf = "23456789CFGHJMPQRVWX"
    cod = m[1] + (m[2] or "")[:2]
    lat, lon, p = -90.0, -180.0, 20.0
    for i in range(0, len(cod) - 1, 2):
        lat, lon = lat + alf.index(cod[i]) * p, lon + alf.index(cod[i + 1]) * p
        p /= 20
    p *= 20
    return _valido(lat + p / 2, lon + p / 2)


def _buscar(nombre):
    """Dirección o nombre de un sitio, con Nominatim (OpenStreetMap)."""
    u = "https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + urllib.parse.quote(nombre[:200])
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mapa3DBlender/1.2"}), timeout=20) as r:
            js = json.load(r)
    except OSError:
        raise ValueError("No he podido buscar «%s»: pega las coordenadas" % nombre[:40])
    if not js:
        raise ValueError("No encuentro «%s»: pega las coordenadas" % nombre[:40])
    return _valido(float(js[0]["lat"]), float(js[0]["lon"]))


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
