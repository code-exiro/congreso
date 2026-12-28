"""Landing pública del congreso: lectura abierta, edición solo para el administrador."""
import os
import re
import uuid

from django.core.files.storage import default_storage
from django.db import transaction
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from users.services import get_user_privilege_codes

from .models import Congreso, CongresoPatrocinador, Pagina

PRIVILEGIO = "diseño_pagina"
EXT_PERMITIDAS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".pdf"}
MAX_MB = 8
MAX_CONTENIDO_KB = 512


class PuedeEditarLanding(BasePermission):
    message = "Solo el administrador puede editar la página."

    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated and u.is_active):
            return False
        return u.is_superuser or PRIVILEGIO in get_user_privilege_codes(u)


def congreso_vigente():
    # La edición marcada como vigente prevalece; el fallback conserva compatibilidad
    # con registros antiguos y pruebas que crean congresos directamente.
    return Congreso.objects.filter(es_vigente=True).order_by("-edicion_congreso", "-pk").first() or Congreso.objects.order_by("-edicion_congreso", "-pk").first()


def pagina_vigente():
    c = congreso_vigente()
    if not c:
        return None
    pagina, _ = Pagina.objects.get_or_create(congreso=c)
    return pagina


def heredar_contenido(congreso, origen=None):
    """Copia el contenido de la landing del congreso anterior al nuevo (sin pedir los archivos otra vez)."""
    if origen is None:
        previo = Congreso.objects.exclude(pk=congreso.pk).order_by("-edicion_congreso", "-pk").first()
        origen = getattr(previo, "pagina", None) if previo else None
    if not origen:
        return
    pagina, _ = Pagina.objects.get_or_create(congreso=congreso)
    contenido = dict(origen.contenido or {})
    # No arrastrar textos ni imágenes propias de la edición anterior a una nueva edición.
    for clave in ("bannerImage", "posterImage", "programImage", "timeline", "contactInfo", "docs"):
        contenido.pop(clave, None)
    pagina.contenido = contenido
    pagina.save(update_fields=["contenido"])


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _periodo(inicio, fin):
    """«del 31 de agosto al 4 de septiembre de 2026.» (o «el 4 de septiembre de 2026.» si es un solo día)."""
    if inicio == fin:
        return f"el {inicio.day} de {MESES[inicio.month - 1]} de {inicio.year}."
    if inicio.year == fin.year:
        return f"del {inicio.day} de {MESES[inicio.month - 1]} al {fin.day} de {MESES[fin.month - 1]} de {fin.year}."
    return f"del {inicio.day} de {MESES[inicio.month - 1]} de {inicio.year} al {fin.day} de {MESES[fin.month - 1]} de {fin.year}."


# Colores del calendario para las fechas del proceso (clave de ventanas.py -> color); las demás reciclan esta paleta.
COLORES_PROCESO = {
    "recepcion": "#2563eb", "asignacion_resumen": "#0891b2", "evaluacion_resumen": "#d97706",
    "entrega_extenso": "#7c3aed", "asignacion_extenso": "#0d9488", "evaluacion_extenso": "#be185d", "realizacion": "#059669",
}
PALETA = ["#2563eb", "#0891b2", "#d97706", "#7c3aed", "#0d9488", "#be185d", "#059669", "#dc2626"]


def fechas_del_proceso(congreso):
    """Fechas importantes del congreso (las que se capturan al crearlo o en «Fechas Importantes») listas para el calendario público.

    Se calculan al momento de consultar la landing, así que siempre reflejan lo último que se editó y no se duplican en el contenido.
    """
    if congreso is None:
        return []
    from . import ventanas
    claves = {nombre: clave for clave, nombre in ventanas.NOMBRES.items()}
    salida = []
    filas = congreso.fechas_importantes.select_related("fecha_importante").order_by("fecha_inicio", "fecha_fin", "pk")
    for n, f in enumerate(filas):
        nombre = f.fecha_importante.nombre
        salida.append({
            "id": f"proceso-{f.pk}", "title": nombre, "startDate": f.fecha_inicio.isoformat(), "endDate": f.fecha_fin.isoformat(),
            "color": COLORES_PROCESO.get(claves.get(nombre), PALETA[n % len(PALETA)]), "proceso": True,
        })
    return salida


# Archivos que se suben al crear el congreso y se muestran al público: (campo del modelo, título, categoría de la landing).
# La plantilla de constancia NO se publica: es de uso interno para emitir las constancias.
DOCUMENTOS_PUBLICOS = [
    ("convocatoria", "Convocatoria", "oficial"),
    ("aviso_privacidad", "Aviso de privacidad", "oficial"),
    ("terminos_condiciones", "Términos y condiciones", "oficial"),
    ("plantilla_extenso", "Plantilla de extensos", "plantilla"),
    ("plantilla_fondo_videoponencia", "Plantilla de fondo para videoponencia", "plantilla"),
    ("plantilla_presentacion", "Plantilla de presentación", "plantilla"),
    ("plantilla_autores", "Plantilla para autores", "plantilla"),
]


def documentos_del_congreso(congreso, request=None):
    """Archivos que se subieron al crear el congreso, con su URL, para «Documentos y plantillas» de la landing.

    Se calculan al consultar: si el coordinador cambia un archivo, la landing lo refleja sin copiar nada.
    """
    if congreso is None:
        return []
    salida = []
    for campo, titulo, categoria in DOCUMENTOS_PUBLICOS:
        archivo = getattr(congreso, campo, None)
        if not archivo:
            continue
        url = archivo.url
        salida.append({
            "id": f"congreso-{campo}", "title": titulo, "category": categoria,
            "url": request.build_absolute_uri(url) if request else url, "proceso": True,
        })
    return salida


def conectar_datos_congreso(congreso):
    """Sincroniza los datos institucionales del congreso con los campos principales de la landing.

    Los campos no capturados en el formulario no heredan el valor de una edición anterior:
    se guardan vacíos para evitar mostrar información desactualizada.
    """
    pagina, _ = Pagina.objects.get_or_create(congreso=congreso)
    contenido = dict(pagina.contenido or {})
    conv = dict(contenido.get("convocatoria") or {})

    realizacion = (congreso.fechas_importantes.select_related("fecha_importante")
                   .filter(fecha_importante__nombre__icontains="realizaci").order_by("fecha_inicio").first())
    recepcion = (congreso.fechas_importantes.select_related("fecha_importante")
                 .filter(fecha_importante__nombre__icontains="recepci").order_by("fecha_inicio").first())

    conv.update({
        "title": congreso.nombre_congreso or "",
        "edition": f"{congreso.edicion_congreso}°" if congreso.edicion_congreso else "",
        "modality": congreso.modalidad_congreso or "",
        "venue": congreso.ubicacion_sede or "",
        "period": _periodo(realizacion.fecha_inicio, realizacion.fecha_fin) if realizacion else "",
        "registrationDate": (
            f"Hasta el {recepcion.fecha_fin.day} de {MESES[recepcion.fecha_fin.month - 1]} de {recepcion.fecha_fin.year}"
            if recepcion else ""
        ),
        "description": "",
    })
    contenido["convocatoria"] = conv
    if pagina.color_banner:
        contenido["primaryColor"] = pagina.color_banner
    contacto = dict(contenido.get("contactInfo") or {})
    contacto.update({
        "institution": contacto.get("institution", ""),
        "address": congreso.ubicacion_sede or "",
        "email": congreso.contacto_correo or "",
        "mapQuery": congreso.ubicacion_sede or "",
    })
    contenido["contactInfo"] = contacto
    pagina.contenido = contenido
    pagina.save(update_fields=["contenido"])


def patrocinadores_del_congreso(congreso, request=None):
    """Patrocinadores ligados a la edición; incluye inactivos para el panel de administración."""
    if congreso is None:
        return []
    salida = []
    relaciones = congreso.patrocinadores.select_related("patrocinador", "patrocinador__tipo").order_by("patrocinador__nombre")
    for relacion in relaciones:
        patrocinador = relacion.patrocinador
        logo = patrocinador.logo.url if patrocinador.logo else ""
        salida.append({
            "id": patrocinador.pk,
            "name": patrocinador.nombre,
            "src": request.build_absolute_uri(logo) if request and logo else logo,
            "activo": bool(relacion.activo and patrocinador.activo),
            "tipo": patrocinador.tipo.nombre,
        })
    return salida


def _url_archivo(archivo, request=None):
    if not archivo:
        return ""
    return request.build_absolute_uri(archivo.url) if request else archivo.url


class LandingView(APIView):
    """GET /api/landing/ (público) · PUT /api/landing/ (admin)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [PuedeEditarLanding()]

    def get_authenticators(self):
        # GET es público: no exige token (y no falla si el token expiró).
        if self.request.method == "GET":
            return []
        return super().get_authenticators()

    def get(self, request):
        pagina = pagina_vigente()
        c = pagina.congreso if pagina else None
        contenido = dict((pagina.contenido if pagina else {}) or {})
        if c:
            convocatoria = dict(contenido.get("convocatoria") or {})
            realizacion = (c.fechas_importantes.select_related("fecha_importante")
                           .filter(fecha_importante__nombre__icontains="realizaci").order_by("fecha_inicio").first())
            recepcion = (c.fechas_importantes.select_related("fecha_importante")
                         .filter(fecha_importante__nombre__icontains="recepci").order_by("fecha_inicio").first())
            convocatoria.update({
                "title": c.nombre_congreso or "",
                "edition": f"{c.edicion_congreso}°" if c.edicion_congreso else "",
                "modality": c.modalidad_congreso or "",
                "venue": c.ubicacion_sede or "",
                "period": _periodo(realizacion.fecha_inicio, realizacion.fecha_fin) if realizacion else "",
                "registrationDate": (f"Hasta el {recepcion.fecha_fin.day} de {MESES[recepcion.fecha_fin.month - 1]} de {recepcion.fecha_fin.year}" if recepcion else ""),
            })
            contenido["convocatoria"] = convocatoria
            contacto = contenido.get("contactInfo")
            if not isinstance(contacto, dict):
                contacto = {}
            contacto.setdefault("institution", "")
            contacto["address"] = c.ubicacion_sede or ""
            contacto["email"] = c.contacto_correo or ""
            contacto["mapQuery"] = c.ubicacion_sede or ""
            contenido["contactInfo"] = contacto
        return Response({
            "congreso": {
                "id": c.pk, "nombre": c.nombre_congreso, "edicion": c.edicion_congreso,
                "modalidad": c.modalidad_congreso, "sede": c.ubicacion_sede or "",
                "contacto_correo": c.contacto_correo or "", "contacto_telefono": c.contacto_telefono or "",
            } if c else None,
            "color_banner": (pagina.color_banner or "") if pagina else "",
            "contenido": contenido,
            "fechas_proceso": fechas_del_proceso(c),
            "documentos_congreso": documentos_del_congreso(c, request),
            "patrocinadores": patrocinadores_del_congreso(c, request),
            "programa_pdf": (request.build_absolute_uri(pagina.programa.url) if pagina and pagina.programa else ""),
            "programa_vista_previa": (_url_archivo(pagina.programa_vista_previa, request) if pagina and pagina.programa_vista_previa else ""),
            "imagenes_landing": {
                "banner": (_url_archivo(pagina.banner, request) if pagina and pagina.banner else contenido.get("bannerImage", "")),
                "cartel": (_url_archivo(pagina.cartel, request) if pagina and pagina.cartel else contenido.get("posterImage", "")),
                "logo_congreso": _url_archivo(pagina.logo_congreso, request) if pagina else "",
            },
        })

    def put(self, request):
        pagina = pagina_vigente()
        if not pagina:
            return Response({"detail": "Aún no hay un congreso registrado."}, status=status.HTTP_400_BAD_REQUEST)
        contenido = request.data.get("contenido")
        if not isinstance(contenido, dict):
            return Response({"detail": "El contenido debe ser un objeto."}, status=status.HTTP_400_BAD_REQUEST)
        import json
        if len(json.dumps(contenido)) > MAX_CONTENIDO_KB * 1024:
            return Response({"detail": "El contenido es demasiado grande; sube las imágenes como archivos."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            pagina.contenido = contenido
            campos = ["contenido"]
            color = contenido.get("primaryColor")
            if isinstance(color, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                pagina.color_banner = color
                campos.append("color_banner")
            pagina.save(update_fields=campos)
        return Response({"detail": "Página actualizada.", "contenido": pagina.contenido})


class LandingArchivoView(APIView):
    """POST /api/landing/archivos/ — sube una imagen o PDF y devuelve su URL."""

    permission_classes = [PuedeEditarLanding]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        archivo = request.FILES.get("archivo")
        if not archivo:
            return Response({"detail": "Falta el archivo."}, status=status.HTTP_400_BAD_REQUEST)
        ext = os.path.splitext(archivo.name)[1].lower()
        if ext not in EXT_PERMITIDAS:
            return Response({"detail": "Formato no permitido (png, jpg, webp, gif, svg o pdf)."}, status=status.HTTP_400_BAD_REQUEST)
        if archivo.size > MAX_MB * 1024 * 1024:
            return Response({"detail": f"El archivo supera {MAX_MB} MB."}, status=status.HTTP_400_BAD_REQUEST)
        nombre = default_storage.save(f"landing/{uuid.uuid4().hex}{ext}", archivo)
        return Response({"url": request.build_absolute_uri(default_storage.url(nombre)), "nombre": archivo.name}, status=status.HTTP_201_CREATED)


class LandingPatrocinadorView(APIView):
    """PATCH /api/landing/patrocinadores/<id>/ — activa o desactiva un patrocinador en la edición vigente."""
    permission_classes = [PuedeEditarLanding]

    def patch(self, request, pk):
        congreso = congreso_vigente()
        if not congreso:
            return Response({"detail": "Aún no hay un congreso registrado."}, status=status.HTTP_404_NOT_FOUND)
        relacion = CongresoPatrocinador.objects.filter(congreso=congreso, patrocinador_id=pk).first()
        if not relacion:
            return Response({"detail": "El patrocinador no está asociado a este congreso."}, status=status.HTTP_404_NOT_FOUND)
        activo = request.data.get("activo")
        if not isinstance(activo, bool):
            return Response({"detail": "El campo activo debe ser verdadero o falso."}, status=status.HTTP_400_BAD_REQUEST)
        relacion.activo = activo
        relacion.save(update_fields=["activo"])
        return Response({"id": pk, "activo": relacion.activo, "detail": "Patrocinador actualizado."})
