"""APIs administrativas para registrar, consultar, actualizar y eliminar congresos."""
import json
from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db.models.deletion import ProtectedError
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Actividad, ConceptoCuota, Congreso, CongresoActividad, CongresoFechaImportante, CongresoPatrocinador,
    Cuota, FechaImportante, Pagina, Patrocinador, TipoPatrocinador,
)
from .landing import PuedeEditarLanding, conectar_datos_congreso, heredar_contenido
from .ventanas import NOMBRES, ORDEN, errores_de_orden
from .permissions import PuedeGestionarCongresos
from .serializers import MODALIDADES, CongresoSerializer, PaginaSerializer

NOMBRES_ORDEN = [NOMBRES[k] for k in ORDEN]
ALIAS_CAMPOS = {
    "contraseña_aplicacion": "contrasena_aplicacion",
    "imagen_contraseña": "imagen_contrasena",
    "imagen_crearCuenta": "imagen_crear_cuenta",
}


def _orden_fecha(f):
    return (NOMBRES_ORDEN.index(f.nombre) if f.nombre in NOMBRES_ORDEN else len(NOMBRES_ORDEN), f.pk)


def _lista_json(request, clave):
    crudo = request.data.get(clave)
    if crudo in (None, ""):
        return []
    try:
        valor = json.loads(crudo) if isinstance(crudo, str) else crudo
    except (TypeError, ValueError):
        raise ValueError(f"El campo «{clave}» no tiene un formato válido.")
    if not isinstance(valor, list):
        raise ValueError(f"El campo «{clave}» debe ser una lista.")
    return valor


def _texto_errores(errores):
    partes = []
    for campo, mensajes in errores.items():
        if isinstance(mensajes, (list, tuple)):
            mensajes = " ".join(str(m) for m in mensajes)
        partes.append(f"{campo}: {mensajes}")
    return " | ".join(partes)


def _datos_y_archivos(request):
    datos = {ALIAS_CAMPOS.get(k, k): v for k, v in request.data.items()}
    datos.update({ALIAS_CAMPOS.get(k, k): v for k, v in request.FILES.items()})
    modalidad = datos.get("modalidad_congreso")
    datos["modalidad_congreso"] = MODALIDADES.get(modalidad, modalidad)
    return datos


def _validar_fechas(fechas):
    try:
        nombres = {fi.pk: fi.nombre for fi in FechaImportante.objects.all()}
        items = [
            (nombres.get(int(f.get("id_fecha"))), date.fromisoformat(str(f["fecha_inicio"])), date.fromisoformat(str(f["fecha_fin"])))
            for f in fechas
        ]
        return errores_de_orden(i for i in items if i[0])
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ValueError("Las fechas contienen datos incompletos o inválidos.")


def _guardar_relaciones(congreso, request, *, crear=False):
    """Sincroniza fechas, cuotas y patrocinadores si el formulario envió esos campos."""
    if "fechas" in request.data:
        fechas = _lista_json(request, "fechas")
        errores = _validar_fechas(fechas)
        if errores:
            raise ValueError(" ".join(errores))
        congreso.fechas_importantes.all().delete()
        for f in fechas:
            fecha = CongresoFechaImportante(
                congreso=congreso,
                fecha_importante=FechaImportante.objects.get(pk=f["id_fecha"]),
                fecha_inicio=f["fecha_inicio"],
                fecha_fin=f["fecha_fin"],
            )
            fecha.full_clean()
            fecha.save()

    # Se conserva compatibilidad de la API con integraciones anteriores; el formulario actual ya no muestra este apartado.
    if "actividades" in request.data:
        actividades = _lista_json(request, "actividades")
        for item in actividades:
            actividad = Actividad.objects.get(pk=item["id_actividad"])
            relacion, _ = CongresoActividad.objects.get_or_create(
                congreso=congreso, actividad=actividad,
                defaults={"activa": bool(item.get("activo", True))},
            )
            nueva_activa = bool(item.get("activo", True))
            if relacion.activa != nueva_activa:
                relacion.activa = nueva_activa
                relacion.save(update_fields=["activa"])

    if "cuotas" in request.data:
        cuotas = _lista_json(request, "cuotas")
        conceptos_enviados = set()
        for item in cuotas:
            # Un concepto personalizado se crea dentro de la misma transacción
            # que registra/modifica el congreso. Así no quedan conceptos sueltos
            # si la operación completa falla.
            nombre_nuevo = str(item.get("nuevo_concepto") or "").strip()
            if nombre_nuevo:
                if len(nombre_nuevo) > 100:
                    raise ValueError("El concepto de cuota no puede superar los 100 caracteres.")
                concepto = ConceptoCuota.objects.filter(nombre__iexact=nombre_nuevo).first()
                if concepto is None:
                    concepto = ConceptoCuota.objects.create(nombre=nombre_nuevo)
            else:
                raw_id = item.get("id_Cuota", item.get("id_cuota"))
                if raw_id in (None, ""):
                    raise ValueError("Selecciona un concepto de cuota o escribe uno nuevo.")
                concepto = ConceptoCuota.objects.get(pk=int(raw_id))

            cuota, _ = Cuota.objects.get_or_create(congreso=congreso, concepto=concepto)
            cuota.monto = item.get("importe", cuota.monto)
            cuota.full_clean()
            cuota.save()
            conceptos_enviados.add(concepto.pk)
        # Se eliminan cuotas retiradas solo cuando no tienen pagos asociados.
        for cuota in congreso.cuotas.exclude(concepto_id__in=conceptos_enviados):
            if not cuota.pagos.exists():
                cuota.delete()

    if "patrocinadores" in request.data:
        patrocinadores = _lista_json(request, "patrocinadores")
        enviados = set()
        for item in patrocinadores:
            if isinstance(item, dict):
                patrocinador_id = int(item.get("id", item.get("id_patrocinador")))
                activo = bool(item.get("activo", True))
            else:
                patrocinador_id = int(item)
                activo = True
            patrocinador = Patrocinador.objects.get(pk=patrocinador_id)
            relacion, _ = CongresoPatrocinador.objects.get_or_create(
                congreso=congreso, patrocinador=patrocinador,
                defaults={"activo": activo},
            )
            if relacion.activo != activo:
                relacion.activo = activo
                relacion.save(update_fields=["activo"])
            enviados.add(patrocinador_id)
        # En una edición existente, los que no se seleccionan quedan desactivados,
        # conservando la relación para poder reactivarlos después.
        if not crear:
            for relacion in congreso.patrocinadores.exclude(patrocinador_id__in=enviados):
                if relacion.activo:
                    relacion.activo = False
                    relacion.save(update_fields=["activo"])


def _archivo_url(archivo, request):
    if not archivo:
        return ""
    url = archivo.url
    return request.build_absolute_uri(url) if request else url


def _detalle_congreso(congreso, request):
    datos = dict(CongresoSerializer(congreso).data)
    # La contraseña SMTP nunca se devuelve al navegador; el campo vacío en PATCH conserva el valor existente.
    datos["contrasena_aplicacion"] = ""
    for campo in (
        "convocatoria", "aviso_privacidad", "terminos_condiciones", "plantilla_extenso",
        "plantilla_constancia", "plantilla_fondo_videoponencia", "plantilla_presentacion",
        "plantilla_autores", "qr_congreso",
    ):
        datos[campo] = _archivo_url(getattr(congreso, campo), request)
    try:
        pagina = congreso.pagina
    except Pagina.DoesNotExist:
        pagina = None
    if pagina:
        pagina_data = dict(PaginaSerializer(pagina).data)
        for campo in (
            "cartel", "banner", "logo_congreso", "logo_departamento", "imagen_login",
            "imagen_contrasena", "imagen_crear_cuenta", "programa", "programa_vista_previa",
        ):
            pagina_data[campo] = _archivo_url(getattr(pagina, campo), request)
    else:
        pagina_data = {}
    datos["pagina"] = pagina_data
    datos["fechas"] = [
        {"id_fecha": fila.fecha_importante_id, "fecha_inicio": fila.fecha_inicio.isoformat(), "fecha_fin": fila.fecha_fin.isoformat()}
        for fila in congreso.fechas_importantes.select_related("fecha_importante").order_by("fecha_inicio")
    ]
    datos["cuotas"] = [
        {"id_Cuota": fila.concepto_id, "importe": str(fila.monto)}
        for fila in congreso.cuotas.select_related("concepto").order_by("concepto__nombre")
    ]
    datos["patrocinadores"] = [
        {
            "id": fila.patrocinador_id,
            "id_patrocinador": fila.patrocinador_id,
            "nombre_patrocinador": fila.patrocinador.nombre,
            "activo": fila.activo and fila.patrocinador.activo,
            "logo": _archivo_url(fila.patrocinador.logo, request),
        }
        for fila in congreso.patrocinadores.select_related("patrocinador").order_by("patrocinador__nombre")
    ]
    return datos


class CatalogosCongresoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({
            "fechas": [{"id_fechas": f.pk, "nombre_fecha": f.nombre} for f in sorted(FechaImportante.objects.all(), key=_orden_fecha)],
            "actividades": [{"id_actividad": a.pk, "nombre_actividad": a.nombre} for a in Actividad.objects.all()],
            "cuotas": [{"id_cuota": c.pk, "concepto_cuota": c.nombre} for c in ConceptoCuota.objects.all()],
            "patrocinadores": [
                {"id_patrocinador": p.pk, "nombre_patrocinador": p.nombre, "tipo": p.tipo.nombre,
                 "logo": _archivo_url(p.logo, request), "activo": p.activo}
                for p in Patrocinador.objects.filter(activo=True).select_related("tipo")
            ],
            "tipos_patrocinador": [{"id": t.pk, "nombre": t.nombre} for t in TipoPatrocinador.objects.all()],
        })


class ConceptoCuotaDetalleView(APIView):
    """Permite renombrar o eliminar conceptos de cuota sin romper el historial."""
    permission_classes = [PuedeGestionarCongresos]

    def patch(self, request, pk):
        concepto = ConceptoCuota.objects.filter(pk=pk).first()
        if not concepto:
            return Response({"detail": "No se encontró el concepto de cuota."}, status=status.HTTP_404_NOT_FOUND)

        nombre = str(request.data.get("nombre", "")).strip()
        if not nombre:
            return Response({"detail": "El nombre del concepto no puede quedar vacío."}, status=status.HTTP_400_BAD_REQUEST)
        if len(nombre) > 100:
            return Response({"detail": "El nombre del concepto no puede superar los 100 caracteres."}, status=status.HTTP_400_BAD_REQUEST)
        if ConceptoCuota.objects.filter(nombre__iexact=nombre).exclude(pk=concepto.pk).exists():
            return Response({"detail": "Ya existe otro concepto con ese nombre."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                concepto = ConceptoCuota.objects.select_for_update().get(pk=pk)
                concepto.nombre = nombre
                concepto.full_clean()
                concepto.save(update_fields=["nombre"])
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        except IntegrityError:
            return Response({"detail": "Ya existe otro concepto con ese nombre."}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"id_cuota": concepto.pk, "concepto_cuota": concepto.nombre})

    def delete(self, request, pk):
        """Solo elimina conceptos sin cuotas asociadas; conserva los registros históricos."""
        try:
            with transaction.atomic():
                concepto = ConceptoCuota.objects.select_for_update().filter(pk=pk).first()
                if not concepto:
                    return Response({"detail": "No se encontró el concepto de cuota."}, status=status.HTTP_404_NOT_FOUND)

                usos = concepto.cuotas.count()
                if usos:
                    return Response(
                        {
                            "detail": (
                                f'No se puede eliminar «{concepto.nombre}» porque está asociado a '
                                f'{usos} cuota(s) de congresos. Retira primero esas cuotas de sus '
                                'congresos y guarda los cambios. Si existen pagos asociados, se '
                                'conservan para proteger el historial financiero.'
                            ),
                            "usos": usos,
                        },
                        status=status.HTTP_409_CONFLICT,
                    )
                concepto.delete()
        except ProtectedError:
            return Response(
                {"detail": "No se puede eliminar este concepto porque existen registros relacionados que deben conservarse."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({"detail": "El concepto de cuota se eliminó correctamente."}, status=status.HTTP_200_OK)


class ListaCongresosView(APIView):
    permission_classes = [PuedeGestionarCongresos]

    def get(self, request):
        congresos = Congreso.objects.order_by("-edicion_congreso", "-pk")
        return Response([
            {"id": c.pk, "nombre": c.nombre_congreso, "edicion": c.edicion_congreso,
             "etiqueta": f"{c.nombre_congreso} · {c.edicion_congreso}°", "vigente": c.es_vigente}
            for c in congresos
        ])


class CrearCongresoView(APIView):
    permission_classes = [PuedeGestionarCongresos]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        datos = _datos_y_archivos(request)
        # El programa general de cada edición debe tener PDF y una imagen de vista previa.
        faltantes = [campo for campo in ("programa", "programa_vista_previa") if not datos.get(campo)]
        if faltantes:
            return Response({"detail": "Debes adjuntar el PDF del programa general y su imagen de vista previa."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = CongresoSerializer(data=datos)
        pagina_serializer = PaginaSerializer(data=datos)
        errores = {}
        if not serializer.is_valid():
            errores.update(serializer.errors)
        if not pagina_serializer.is_valid():
            errores.update(pagina_serializer.errors)
        if errores:
            return Response({"detail": _texto_errores(errores), "errors": errores}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                Congreso.objects.update(es_vigente=False)
                congreso = serializer.save(es_vigente=True)
                pagina_serializer.save(congreso=congreso)
                heredar_contenido(congreso)
                _guardar_relaciones(congreso, request, crear=True)
                conectar_datos_congreso(congreso)
        except (ValueError, KeyError, TypeError, FechaImportante.DoesNotExist, Actividad.DoesNotExist, ConceptoCuota.DoesNotExist, Patrocinador.DoesNotExist) as exc:
            return Response({"detail": str(exc) or "Revisa las fechas, cuotas y patrocinadores."}, status=status.HTTP_400_BAD_REQUEST)
        except (ValidationError, IntegrityError) as exc:
            mensajes = getattr(exc, "messages", None)
            detalle = " ".join(mensajes) if mensajes else "No se pudo registrar el congreso; revisa los datos y que la edición no exista ya."
            return Response({"detail": detalle}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": congreso.pk, "detail": "Congreso registrado."}, status=status.HTTP_201_CREATED)


class CongresoDetalleView(APIView):
    permission_classes = [PuedeGestionarCongresos]
    parser_classes = [MultiPartParser, FormParser]

    def get_object(self, pk):
        return Congreso.objects.filter(pk=pk).first()

    def get(self, request, pk):
        congreso = self.get_object(pk)
        if not congreso:
            return Response({"detail": "No se encontró el congreso."}, status=status.HTTP_404_NOT_FOUND)
        return Response(_detalle_congreso(congreso, request))

    def patch(self, request, pk):
        congreso = self.get_object(pk)
        if not congreso:
            return Response({"detail": "No se encontró el congreso."}, status=status.HTTP_404_NOT_FOUND)
        datos = _datos_y_archivos(request)
        pagina_actual, _ = Pagina.objects.get_or_create(congreso=congreso)
        # Si la edición aún no tiene alguno de los dos archivos obligatorios,
        # se exige adjuntarlo al modificarla. Los archivos existentes se conservan.
        faltantes = [
            campo for campo in ("programa", "programa_vista_previa")
            if not datos.get(campo) and not getattr(pagina_actual, campo)
        ]
        if faltantes:
            return Response({"detail": "Debes adjuntar el PDF del programa general y su imagen de vista previa."}, status=status.HTTP_400_BAD_REQUEST)
        # El formulario deja la contraseña en blanco para conservar la existente.
        if not datos.get("contrasena_aplicacion"):
            datos.pop("contrasena_aplicacion", None)
        serializer = CongresoSerializer(congreso, data=datos, partial=True)
        pagina = pagina_actual
        pagina_serializer = PaginaSerializer(pagina, data=datos, partial=True)
        errores = {}
        if not serializer.is_valid():
            errores.update(serializer.errors)
        if not pagina_serializer.is_valid():
            errores.update(pagina_serializer.errors)
        if errores:
            return Response({"detail": _texto_errores(errores), "errors": errores}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                Congreso.objects.exclude(pk=congreso.pk).update(es_vigente=False)
                congreso = serializer.save(es_vigente=True)
                pagina_serializer.save()
                _guardar_relaciones(congreso, request)
                conectar_datos_congreso(congreso)
        except (ValueError, KeyError, TypeError, FechaImportante.DoesNotExist, Actividad.DoesNotExist, ConceptoCuota.DoesNotExist, Patrocinador.DoesNotExist) as exc:
            return Response({"detail": str(exc) or "Revisa las fechas, cuotas y patrocinadores."}, status=status.HTTP_400_BAD_REQUEST)
        except ProtectedError:
            return Response({"detail": "No se puede actualizar la estructura de cuotas porque existen pagos asociados."}, status=status.HTTP_409_CONFLICT)
        except (ValidationError, IntegrityError) as exc:
            mensajes = getattr(exc, "messages", None)
            detalle = " ".join(mensajes) if mensajes else "No se pudieron guardar los cambios del congreso."
            return Response({"detail": detalle}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": congreso.pk, "detail": "Congreso actualizado."})

    def delete(self, request, pk):
        congreso = self.get_object(pk)
        if not congreso:
            return Response({"detail": "No se encontró el congreso."}, status=status.HTTP_404_NOT_FOUND)
        era_vigente = congreso.es_vigente
        try:
            congreso.delete()
            if era_vigente:
                siguiente = Congreso.objects.order_by("-edicion_congreso", "-pk").first()
                if siguiente:
                    siguiente.es_vigente = True
                    siguiente.save(update_fields=["es_vigente"])
        except ProtectedError:
            return Response({"detail": "No se puede eliminar este congreso porque tiene trabajos, pagos u otros registros relacionados que deben conservarse."}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PuedeAdministrarPatrocinadores(PuedeGestionarCongresos):
    message = "No tienes permiso para administrar patrocinadores."

    def has_permission(self, request, view):
        return super().has_permission(request, view) or PuedeEditarLanding().has_permission(request, view)


class PatrocinadoresView(APIView):
    permission_classes = [PuedeAdministrarPatrocinadores]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        return Response({
            "tipos": [{"id": t.pk, "nombre": t.nombre} for t in TipoPatrocinador.objects.all()],
            "patrocinadores": [
                {"id": p.pk, "nombre": p.nombre, "tipo": p.tipo.nombre, "logo": _archivo_url(p.logo, request), "activo": p.activo}
                for p in Patrocinador.objects.select_related("tipo").all()
            ],
        })

    def post(self, request):
        nombre = str(request.data.get("nombre", "")).strip()
        tipo_nombre = str(request.data.get("tipo", "General")).strip() or "General"
        logo = request.FILES.get("logo")
        if not nombre:
            return Response({"detail": "Escribe el nombre del patrocinador."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            tipo, _ = TipoPatrocinador.objects.get_or_create(nombre=tipo_nombre)
            patrocinador = Patrocinador(nombre=nombre, tipo=tipo, logo=logo, activo=True)
            patrocinador.full_clean()
            patrocinador.save()
            # La landing puede solicitar la asociación directa a la edición que está mostrando.
            congreso_id = request.data.get("congreso_id")
            if congreso_id:
                congreso_actual = Congreso.objects.filter(pk=congreso_id).first()
                if congreso_actual:
                    CongresoPatrocinador.objects.get_or_create(congreso=congreso_actual, patrocinador=patrocinador)
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        except IntegrityError:
            return Response({"detail": "Ya existe un patrocinador con ese nombre."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            "id": patrocinador.pk, "id_patrocinador": patrocinador.pk,
            "nombre": patrocinador.nombre, "nombre_patrocinador": patrocinador.nombre,
            "tipo": tipo.nombre, "logo": _archivo_url(patrocinador.logo, request), "activo": patrocinador.activo,
        }, status=status.HTTP_201_CREATED)


class PatrocinadorDetalleView(APIView):
    permission_classes = [PuedeAdministrarPatrocinadores]
    parser_classes = [MultiPartParser, FormParser]

    def patch(self, request, pk):
        patrocinador = Patrocinador.objects.filter(pk=pk).select_related("tipo").first()
        if not patrocinador:
            return Response({"detail": "No se encontró el patrocinador."}, status=status.HTTP_404_NOT_FOUND)
        nombre = request.data.get("nombre")
        tipo_nombre = request.data.get("tipo")
        if nombre is not None:
            patrocinador.nombre = str(nombre).strip()
        if tipo_nombre:
            patrocinador.tipo, _ = TipoPatrocinador.objects.get_or_create(nombre=str(tipo_nombre).strip())
        if request.FILES.get("logo"):
            patrocinador.logo = request.FILES["logo"]
        try:
            patrocinador.full_clean()
            patrocinador.save()
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        except IntegrityError:
            return Response({"detail": "Ya existe un patrocinador con ese nombre."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            "id": patrocinador.pk, "nombre": patrocinador.nombre,
            "tipo": patrocinador.tipo.nombre, "logo": _archivo_url(patrocinador.logo, request),
            "activo": patrocinador.activo,
        })

    def delete(self, request, pk):
        """Elimina permanentemente al patrocinador y sus vínculos con todas las ediciones."""
        try:
            with transaction.atomic():
                patrocinador = (
                    Patrocinador.objects.select_for_update()
                    .filter(pk=pk)
                    .first()
                )
                if not patrocinador:
                    return Response(
                        {"detail": "No se encontró el patrocinador."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                logo_name = patrocinador.logo.name if patrocinador.logo else None

                # La relación usa on_delete=PROTECT: primero quitamos los vínculos
                # de todas las ediciones y después eliminamos el registro global.
                CongresoPatrocinador.objects.filter(patrocinador=patrocinador).delete()
                patrocinador.delete()

                # El archivo se elimina después de confirmar la transacción para
                # evitar perder el logotipo si la operación de base de datos falla.
                if logo_name:
                    def eliminar_logo_si_no_se_comparte(name=logo_name):
                        # Algunas ediciones pueden reutilizar físicamente el mismo
                        # archivo; no lo borres mientras otro patrocinador lo use.
                        if not Patrocinador.objects.filter(logo=name).exists():
                            default_storage.delete(name)

                    transaction.on_commit(eliminar_logo_si_no_se_comparte)
        except ProtectedError:
            return Response(
                {"detail": "No se puede eliminar este patrocinador porque existen otros registros relacionados."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {"detail": "El patrocinador se eliminó correctamente."},
            status=status.HTTP_200_OK,
        )
