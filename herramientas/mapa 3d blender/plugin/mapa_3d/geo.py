# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyecciones (transversa de Mercator, web Mercator) y posición del sol. Solo numpy."""
import math

import numpy as np

A = 6378137.0
F = 1 / 298.257222101
_n = F / (2 - F)
_AA = A / (1 + _n) * (1 + _n ** 2 / 4 + _n ** 4 / 64)
_al = (_n / 2 - 2 / 3 * _n ** 2 + 5 / 16 * _n ** 3, 13 / 48 * _n ** 2 - 3 / 5 * _n ** 3, 61 / 240 * _n ** 3)
_be = (_n / 2 - 2 / 3 * _n ** 2 + 37 / 96 * _n ** 3, 1 / 48 * _n ** 2 + 1 / 15 * _n ** 3, 17 / 480 * _n ** 3)
_de = (2 * _n - 2 / 3 * _n ** 2 - 2 * _n ** 3, 7 / 3 * _n ** 2 - 8 / 5 * _n ** 3, 56 / 15 * _n ** 3)


class TM:
    """Transversa de Mercator: UTM (k0=.9996, E0=500000) o local a escala real (k0=1, E0=0)."""

    def __init__(self, lon0, k0=0.9996, e0=500000.0):
        self.lon0, self.k0, self.e0 = math.radians(lon0), k0, e0

    def directa(self, lat, lon):
        p, l = np.radians(lat), np.radians(lon) - self.lon0
        c = 2 * math.sqrt(_n) / (1 + _n)
        t = np.sinh(np.arctanh(np.sin(p)) - c * np.arctanh(c * np.sin(p)))
        xi, et = np.arctan2(t, np.cos(l)), np.arctanh(np.sin(l) / np.sqrt(1 + t * t))
        x, y = et, xi
        for j, a in enumerate(_al, 1):
            x = x + a * np.cos(2 * j * xi) * np.sinh(2 * j * et)
            y = y + a * np.sin(2 * j * xi) * np.cosh(2 * j * et)
        return self.e0 + self.k0 * _AA * x, self.k0 * _AA * y

    def inversa(self, e, n):
        xi, et = np.asarray(n) / (self.k0 * _AA), (np.asarray(e) - self.e0) / (self.k0 * _AA)
        x, y = et, xi
        for j, b in enumerate(_be, 1):
            x = x - b * np.cos(2 * j * xi) * np.sinh(2 * j * et)
            y = y - b * np.sin(2 * j * xi) * np.cosh(2 * j * et)
        ch = np.arcsin(np.sin(y) / np.cosh(x))
        lat = ch
        for j, d in enumerate(_de, 1):
            lat = lat + d * np.sin(2 * j * ch)
        return np.degrees(lat), np.degrees(self.lon0 + np.arctan2(np.sinh(x), np.cos(y)))

    def convergencia(self, lat, lon):
        """Giro (rad, horario) que pasa de un azimut geográfico a uno de cuadrícula."""
        return -math.atan(math.tan(math.radians(lon) - self.lon0) * math.sin(math.radians(lat)))


def mercator(lat, lon):
    return A * np.radians(lon), A * np.log(np.tan(math.pi / 4 + np.radians(lat) / 2))


def sol(lat, lon, anio, mes, dia, hora, huso):
    """Elevación y azimut del sol en grados (algoritmo NOAA)."""
    a, m = (anio - 1, mes + 12) if mes <= 2 else (anio, mes)
    b = 2 - a // 100 + a // 400
    jd = int(365.25 * (a + 4716)) + int(30.6001 * (m + 1)) + dia + b - 1524.5 + (hora - huso) / 24
    t = (jd - 2451545) / 36525
    rad = math.radians
    L = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    M = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    ec = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    C = (math.sin(rad(M)) * (1.914602 - t * 0.004817) + math.sin(rad(2 * M)) * 0.019993 + math.sin(rad(3 * M)) * 0.000289)
    om = 125.04 - 1934.136 * t
    ap = L + C - 0.00569 - 0.00478 * math.sin(rad(om))
    ob = 23 + (26 + (21.448 - t * 46.815) / 60) / 60 + 0.00256 * math.cos(rad(om))
    de = math.asin(math.sin(rad(ob)) * math.sin(rad(ap)))
    y = math.tan(rad(ob / 2)) ** 2
    eq = 4 * math.degrees(y * math.sin(2 * rad(L)) - 2 * ec * math.sin(rad(M)) + 4 * ec * y * math.sin(rad(M)) * math.cos(2 * rad(L))
                          - 0.5 * y * y * math.sin(4 * rad(L)) - 1.25 * ec * ec * math.sin(2 * rad(M)))
    h = rad(((hora * 60 + eq + 4 * lon - 60 * huso) % 1440) / 4 - 180)
    la = rad(lat)
    el = math.asin(max(-1, min(1, math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(h))))
    az = math.atan2(math.sin(h), math.cos(h) * math.sin(la) - math.tan(de) * math.cos(la)) + math.pi
    return math.degrees(el), math.degrees(az) % 360
