# SPDX-License-Identifier: GPL-3.0-or-later
"""Mapa 3D · terreno, ciudad y arbolado reales en Blender a partir de unas coordenadas."""
import math
import os
import tempfile
import threading

import bmesh
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Euler, Vector

from . import fuentes, geo, lugar, malla

CON_MALLA = {"MESH", "CURVE", "SURFACE", "META", "FONT"}


class Ajustes(bpy.types.PropertyGroup):
    lugar: StringProperty(name="Lugar", description="Coordenadas, enlace de Google Maps o Earth, o una dirección", default="")
    lado: IntProperty(name="Lado", description="Lado del cuadrado que se importa", default=500, min=50, max=4000, step=50, subtype="DISTANCE")
    px: EnumProperty(name="Ortofoto", items=[("2048", "2048 px", ""), ("4096", "4096 px", "")], default="4096")
    edif: BoolProperty(name="Edificios", default=True)
    veg: BoolProperty(name="Arbolado", default=True)
    estilo: EnumProperty(name="Edificios", items=[
        ("BLANCO", "Edificios en blanco", "Maqueta blanca con su forma y su cubierta"),
        ("COLOR", "Edificios con color y huecos", "Color de la foto del Catastro y huecos según las plantas")], default="BLANCO")
    fotos: IntProperty(name="Fotos del Catastro", description="Parcelas cercanas al centro de las que se toma el color real (unos 0,3 MB cada una). Las demás toman el de sus vecinas", default=120, min=0, max=600)
    fuente: EnumProperty(name="Datos", items=[
        ("AUTO", "Automático", "IGN en España; datos mundiales en el resto"),
        ("ES", "España · IGN y Catastro", ""), ("MUNDO", "Mundo · Sentinel-2 y OSM", "")], default="AUTO")
    reemplazar: BoolProperty(name="Reemplazar el mapa anterior", default=True)
    mes: IntProperty(name="Mes", default=6, min=1, max=12)
    dia: IntProperty(name="Día", default=21, min=1, max=31)
    hora: FloatProperty(name="Hora", default=18.0, min=0, max=24, step=50, precision=2)
    huso: FloatProperty(name="UTC", description="Diferencia con UTC: en la península, 1 en invierno y 2 en verano", default=2.0, min=-12, max=14, step=50, precision=1)


def mapas():
    return [c for c in bpy.data.collections if "atribucion" in c and "este" in c]


def _cache():
    try:
        return bpy.utils.extension_path_user(__package__, path="cache", create=True)
    except ValueError:
        return os.path.join(tempfile.gettempdir(), "mapa_3d_blender")


def importar(escena, lat, lon, lado=500, px=4096, edif=True, veg=True, fuente="AUTO", aviso=lambda t: None, estilo="BLANCO", fotos=120):
    """Importación directa, sin interfaz (scripts)."""
    d = fuentes.descargar(fuentes.Red(_cache(), aviso), lat, lon, lado, px, edif, veg, fuente, estilo, fotos)
    return malla.construir(d, escena), d


class MAPA3D_OT_importar(bpy.types.Operator):
    bl_idname = "mapa3d.importar"
    bl_label = "Importar mapa"
    bl_description = "Descarga el terreno, los edificios y los árboles del lugar"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        if not getattr(bpy.app, "online_access", True):
            cls.poll_message_set("Activa «Permitir acceso en línea» en Preferencias > Sistema")
            return False
        return True

    def _ajustes(self, context):
        a = context.scene.mapa3d
        return a.lugar, (a.lado, int(a.px), a.edif, a.veg, a.fuente, a.estilo, a.fotos)

    def invoke(self, context, event):
        # el hilo no toca el operador (Blender puede liberarlo): comparte solo este diccionario
        sitio, resto = self._ajustes(context)
        est = self._est = dict(parar=False, texto="Buscando el lugar", d=None, error=None)
        red = fuentes.Red(_cache(), lambda t: est.__setitem__("texto", t), lambda: est["parar"])

        def trabajo():
            try:
                lat, lon = lugar.leer(sitio)
                est["d"] = fuentes.descargar(red, lat, lon, *resto)
            except fuentes.Cancelado:
                pass
            except Exception as x:
                est["error"] = str(x)

        self._hilo = threading.Thread(target=trabajo, daemon=True)
        self._hilo.start()
        wm = context.window_manager
        self._reloj = wm.event_timer_add(0.2, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        est = self._est
        if event.type == "ESC":
            est["parar"], est["texto"] = True, "Cancelando"
        if event.type == "TIMER":
            context.workspace.status_text_set("Mapa 3D: %s · Esc cancela" % est["texto"])
            if not self._hilo.is_alive():
                context.workspace.status_text_set(None)
                context.window_manager.event_timer_remove(self._reloj)
                if est["parar"]:
                    return {"CANCELLED"}
                if est["error"] or not est["d"]:
                    self.report({"ERROR"}, est["error"] or "Sin datos")
                    return {"CANCELLED"}
                return self._montar(context, est["d"])
        return {"PASS_THROUGH"}

    def execute(self, context):
        sitio, resto = self._ajustes(context)
        try:
            d = fuentes.descargar(fuentes.Red(_cache()), *lugar.leer(sitio), *resto)
        except (OSError, ValueError) as x:
            self.report({"ERROR"}, str(x))
            return {"CANCELLED"}
        return self._montar(context, d)

    def _montar(self, context, d):
        if context.scene.mapa3d.reemplazar:
            for v in mapas():
                datos = {o.data for o in v.objects if o.data}
                for o in list(v.objects):
                    bpy.data.objects.remove(o)
                bpy.data.collections.remove(v)
                for x in datos:
                    if x.users == 0:
                        (bpy.data.meshes if isinstance(x, bpy.types.Mesh) else bpy.data.lights).remove(x)
                for grupo in (bpy.data.materials, bpy.data.images, bpy.data.node_groups):
                    for x in [x for x in grupo if x.users == 0 and x.name.startswith("Mapa 3D")]:
                        grupo.remove(x)
        c = malla.construir(d, context.scene)
        # el cubo de fábrica queda enterrado en el terreno
        cubo = bpy.data.objects.get("Cube")
        if cubo and len(bpy.data.objects) > 3 and cubo.location.length < 1e-6 and len(cubo.data.vertices) == 8 and not cubo.modifiers:
            cubo.hide_set(True)
            cubo.hide_render = True
        ver_bien(context, d["lado"])
        for t in d["avisos"]:
            self.report({"WARNING"}, t)
        self.report({"INFO"}, c["resumen"])
        return {"FINISHED"}


class MAPA3D_OT_pegar(bpy.types.Operator):
    bl_idname = "mapa3d.pegar"
    bl_label = "Pegar lugar"
    bl_description = "Sustituye el lugar por lo que haya en el portapapeles"

    def execute(self, context):
        t = lugar.limpia(context.window_manager.clipboard)
        if not t:
            self.report({"ERROR"}, "El portapapeles está vacío")
            return {"CANCELLED"}
        # los enlaces largos no caben en un campo de Blender: se guardan ya como coordenadas
        try:
            lat, lon = lugar.leer(t)
        except (ValueError, OSError) as x:
            self.report({"ERROR"}, str(x))
            return {"CANCELLED"}
        context.scene.mapa3d.lugar = "%.6f, %.6f" % (lat, lon)
        return {"FINISHED"}


def ver_bien(context, lado):
    """Deja la escena lista: sol, cielo, vista de material con sombras y encuadre del mapa."""
    e = context.scene
    if not any(o.type == "LIGHT" and o.data.type == "SUN" and o.name in c.objects for c in mapas() for o in c.objects):
        bpy.ops.mapa3d.sol()
    w = e.world
    if w is None:
        w = e.world = bpy.data.worlds.new("Mapa 3D · Cielo")
    if w.node_tree:
        for n in w.node_tree.nodes:           # solo si el cielo es el gris de fábrica
            if n.type == "BACKGROUND" and max(n.inputs[0].default_value[:3]) < 0.06 and not n.inputs[0].is_linked:
                n.inputs[0].default_value, n.inputs[1].default_value = (0.62, 0.74, 0.90, 1), 0.45
    if e.camera and e.camera.type == "CAMERA":
        e.camera.data.clip_end = max(e.camera.data.clip_end, lado * 12)
    for area in (context.screen.areas if context.screen else []):
        if area.type == "VIEW_3D":
            s = area.spaces.active
            s.clip_end = max(s.clip_end, lado * 12)
            s.shading.type = "MATERIAL"
            s.shading.use_scene_lights = True
            r = s.region_3d
            r.view_perspective = "PERSP"
            r.view_location, r.view_distance = (0, 0, 0), lado * 1.5
            r.view_rotation = Euler((math.radians(58), 0, math.radians(35))).to_quaternion()


class MAPA3D_OT_kml(bpy.types.Operator, ImportHelper):
    bl_idname = "mapa3d.kml"
    bl_label = "Abrir KML o KMZ"
    bl_description = "Toma el lugar de un archivo guardado en Google Earth"
    filename_ext = ".kml"
    filter_glob: StringProperty(default="*.kml;*.kmz", options={"HIDDEN"})

    def execute(self, context):
        try:
            lat, lon, lado = lugar.leer_kml(self.filepath)
        except Exception as x:
            self.report({"ERROR"}, "KML: %s" % x)
            return {"CANCELLED"}
        a = context.scene.mapa3d
        a.lugar = "%.6f, %.6f" % (lat, lon)
        if lado:
            a.lado = int(min(4000, max(50, math.ceil(lado * 1.4 / 10) * 10)))
        return {"FINISHED"}


def _partes(tipo):
    return [o for c in mapas() for o in c.objects if o.name.split(".")[0] == tipo]


def _proyecto(context):
    """Raíces seleccionadas (fuera del mapa) y triángulos de todo lo que cuelga de ellas, en el mundo."""
    mios = {o for c in mapas() for o in c.objects}
    raices = [o for o in context.selected_objects if o not in mios and (o.parent is None or not o.parent.select_get())]
    dg = context.evaluated_depsgraph_get()
    tri = []
    for r in raices:
        for o in [r, *r.children_recursive]:
            if o.type not in CON_MALLA:
                continue
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            if me is None or not me.vertices:
                continue
            me.calc_loop_triangles()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            idx = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", idx)
            m = np.array(e.matrix_world)
            w = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
            tri.append(w[idx].reshape(-1, 3, 3))
            e.to_mesh_clear()
    tri = [t for t in tri if len(t)]
    return raices, (np.concatenate(tri) if tri else None)


def _cubre(tri, X, Y):
    """Máscara de los puntos (X, Y) tapados en planta por los triángulos. X, Y: ejes de una cuadrícula."""
    ok = np.zeros((len(Y), len(X)), bool)
    for a, b, c in tri[:, :, :2]:
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        i0, i1 = np.searchsorted(X, [min(a[0], b[0], c[0]), max(a[0], b[0], c[0])])
        j0, j1 = np.searchsorted(Y, [min(a[1], b[1], c[1]), max(a[1], b[1], c[1])])
        if i0 == i1 or j0 == j1:
            continue
        gx, gy = np.meshgrid(X[i0:i1], Y[j0:j1])
        u = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / den
        v = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / den
        ok[j0:j1, i0:i1] |= (u >= 0) & (v >= 0) & (u + v <= 1)
    return ok


class MAPA3D_OT_apoyar(bpy.types.Operator):
    bl_idname = "mapa3d.apoyar"
    bl_label = "Apoyar en el terreno"
    bl_description = "Baja o sube la selección hasta la cota del terreno en su centro"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        raices, tri = _proyecto(context)
        if tri is None:
            self.report({"ERROR"}, "Selecciona tu modelo")
            return {"CANCELLED"}
        bajo, alto = tri.min((0, 1)), tri.max((0, 1))
        cx, cy = float(bajo[0] + alto[0]) / 2, float(bajo[1] + alto[1]) / 2
        for t in _partes("Terreno"):
            inv = t.matrix_world.inverted()
            ok, p, _, _ = t.ray_cast(inv @ Vector((cx, cy, 1e5)), (inv.to_3x3() @ Vector((0, 0, -1))).normalized())
            if ok:
                dz = (t.matrix_world @ p).z - float(bajo[2])
                for o in raices:
                    m = o.matrix_world.copy()
                    m.translation.z += dz
                    o.matrix_world = m
                return {"FINISHED"}
        self.report({"ERROR"}, "La selección está fuera del mapa")
        return {"CANCELLED"}


class MAPA3D_OT_vaciar(bpy.types.Operator):
    bl_idname = "mapa3d.vaciar"
    bl_label = "Vaciar el solar"
    bl_description = "Quita los edificios y árboles reales que ocupan el sitio de la selección"
    bl_options = {"REGISTER", "UNDO"}
    margen: FloatProperty(name="Margen", default=1.0, min=0, max=100, subtype="DISTANCE")

    def execute(self, context):
        _, tri = _proyecto(context)
        if tri is None:
            self.report({"ERROR"}, "Selecciona tu modelo")
            return {"CANCELLED"}
        # huella del proyecto en planta, ampliada con el margen
        bajo, alto = tri.min((0, 1)), tri.max((0, 1))
        paso = max(0.25, float(max(alto[0] - bajo[0], alto[1] - bajo[1]) + 2 * self.margen) / 400)
        X = np.arange(bajo[0] - self.margen - paso, alto[0] + self.margen + 2 * paso, paso)
        Y = np.arange(bajo[1] - self.margen - paso, alto[1] + self.margen + 2 * paso, paso)
        huella = _cubre(tri, X, Y)
        j, i = np.where(huella)
        r = int(math.ceil(self.margen / paso))
        amp = huella.copy()
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                if di * di + dj * dj <= r * r:
                    amp[np.clip(j + dj, 0, len(Y) - 1), np.clip(i + di, 0, len(X) - 1)] = True
        ne = na = 0
        for ob in _partes("Edificios"):
            m, bm = ob.matrix_world, bmesh.new()
            bm.from_mesh(ob.data)
            capa, grupos, borrar = bm.faces.layers.int.get("edificio"), {}, []
            for f in bm.faces:
                grupos.setdefault(f[capa], []).append(f)
            for caras in grupos.values():
                cub = np.array([[(m @ v.co)[:] for v in f.verts] for f in caras if len(f.verts) == 3]).reshape(-1, 3, 3)
                if len(cub) and (cub[..., 0].max() >= X[0] and cub[..., 0].min() <= X[-1] and cub[..., 1].max() >= Y[0] and cub[..., 1].min() <= Y[-1]):
                    if (_cubre(cub, X, Y) & amp).any():
                        borrar += caras
                        ne += 1
            bmesh.ops.delete(bm, geom=borrar, context="FACES")
            bm.to_mesh(ob.data)
            bm.free()
        for ob in _partes("Arbolado"):
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            fuera = []
            for v in bm.verts:
                p = ob.matrix_world @ v.co
                a, b = int(round((p.x - X[0]) / paso)), int(round((p.y - Y[0]) / paso))
                if 0 <= a < len(X) and 0 <= b < len(Y) and amp[b, a]:
                    fuera.append(v)
            na += len(fuera)
            bmesh.ops.delete(bm, geom=fuera, context="VERTS")
            bm.to_mesh(ob.data)
            bm.free()
        self.report({"INFO"}, "Quitados %d volúmenes y %d árboles" % (ne, na))
        return {"FINISHED"}


class MAPA3D_OT_sol(bpy.types.Operator):
    bl_idname = "mapa3d.sol"
    bl_label = "Poner el sol"
    bl_description = "Coloca el sol real del lugar en esa fecha y hora"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ms = mapas()
        if not ms:
            self.report({"ERROR"}, "Importa antes un mapa")
            return {"CANCELLED"}
        a, c = context.scene.mapa3d, ms[-1]
        el, az = geo.sol(c["lat"], c["lon"], 2026, a.mes, a.dia, a.hora, a.huso)
        if el <= 0:
            self.report({"ERROR"}, "A esa hora el sol está bajo el horizonte")
            return {"CANCELLED"}
        o = next((x for x in c.objects if x.type == "LIGHT"), None)
        if o is None:
            luz = bpy.data.lights.new("Sol", "SUN")
            luz.energy, luz.angle = 4.0, math.radians(0.53)
            o = bpy.data.objects.new("Sol", luz)
            c.objects.link(o)
        g, h = math.radians(az) + c["convergencia"], math.radians(el)
        dirs = Vector((math.sin(g) * math.cos(h), math.cos(g) * math.cos(h), math.sin(h)))
        o.rotation_euler = dirs.to_track_quat("Z", "Y").to_euler()
        o.location = dirs * 200
        self.report({"INFO"}, "Sol: altura %.1f°, azimut %.1f°" % (el, az))
        return {"FINISHED"}


class MAPA3D_OT_creditos(bpy.types.Operator):
    bl_idname = "mapa3d.creditos"
    bl_label = "Copiar créditos"
    bl_description = "Copia la atribución que debe acompañar al render publicado"

    def execute(self, context):
        partes = []
        for c in mapas():
            partes += [p for p in c["atribucion"].split(" · ") if p not in partes]
        context.window_manager.clipboard = " · ".join(partes)
        self.report({"INFO"}, "Créditos copiados")
        return {"FINISHED"}


class MAPA3D_PT_panel(bpy.types.Panel):
    bl_label = "Mapa 3D"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Mapa 3D"

    def draw(self, context):
        a, l = context.scene.mapa3d, self.layout
        f = l.row(align=True)
        f.prop(a, "lugar", text="", icon="WORLD")
        f.operator("mapa3d.pegar", text="", icon="PASTEDOWN")
        f.operator("mapa3d.kml", text="", icon="FILE_FOLDER")
        c = l.column(align=True)
        c.prop(a, "lado")
        c.prop(a, "px", text="")
        c.prop(a, "fuente", text="")
        f = l.row(align=True)
        f.prop(a, "edif", toggle=True)
        f.prop(a, "veg", toggle=True)
        if a.edif:
            l.prop(a, "estilo", text="")
            if a.estilo == "COLOR":
                l.prop(a, "fotos")
        f = l.row()
        f.scale_y = 1.5
        f.operator("mapa3d.importar", icon="IMPORT")
        ms = mapas()
        if not ms:
            return
        l.prop(a, "reemplazar")
        c = l.column(align=True)
        for t in ms[-1]["resumen"].split(" · "):
            c.label(text=t)
        l.separator()
        l.label(text="Tu modelo")
        c = l.column(align=True)
        c.operator("mapa3d.apoyar", icon="SNAP_ON")
        c.operator("mapa3d.vaciar", icon="TRASH")
        l.separator()
        l.label(text="Sol")
        f = l.row(align=True)
        for p in ("dia", "mes", "hora", "huso"):
            f.prop(a, p, text="")
        l.operator("mapa3d.sol", icon="LIGHT_SUN")
        l.separator()
        l.operator("mapa3d.creditos", icon="COPYDOWN")


CLASES = (Ajustes, MAPA3D_OT_pegar, MAPA3D_OT_importar, MAPA3D_OT_kml, MAPA3D_OT_apoyar, MAPA3D_OT_vaciar, MAPA3D_OT_sol, MAPA3D_OT_creditos, MAPA3D_PT_panel)


def register():
    for c in CLASES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mapa3d = PointerProperty(type=Ajustes)


def unregister():
    del bpy.types.Scene.mapa3d
    for c in reversed(CLASES):
        bpy.utils.unregister_class(c)
