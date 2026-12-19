"""Carga los catálogos del congreso de la hoja «CATALOGOS CONGRESO» (datos en catalogs/data/catalogos_congreso.json).

Carga patrocinadores, documentos, fases, actividades, cuotas, sedes, edificios, aulas, preguntas
y fechas importantes conservando los ids del catálogo. Los catálogos de usuario (países, estados,
instituciones, campus, niveles, estatus, áreas, ladas, categorías de ticket y comités) se administran
desde `catalogs/fixtures/catalogos_usuario.json`. Es idempotente.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.db.models import ProtectedError
from django.core.management.color import no_style

from congreso.models import (
    Actividad, Aula, CampusCongreso, ConceptoCuota, Edificio, FechaImportante,
    LimiteTrabajo, Patrocinador, TipoPatrocinador,
)
from trabajos.models import Documento, Fase, Pregunta

DATOS = Path(__file__).resolve().parents[2] / "data" / "catalogos_congreso.json"


def _guardar(modelo, filas):
    """Upsert por pk conservando los ids de la hoja."""
    for pk, campos in filas:
        modelo.objects.update_or_create(pk=pk, defaults=campos)


def _quitar_sobrantes(modelo, ids_hoja):
    """Borra filas de catálogo que no están en la hoja (p. ej. datos de prueba) si nadie las usa."""
    for obj in modelo.objects.exclude(pk__in=ids_hoja):
        try:
            obj.delete()
        except ProtectedError:
            pass


class Command(BaseCommand):
    help = "Carga los catálogos de la hoja «Catalogos CONING» (idempotente)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--solo-congreso", action="store_true",
            help="Mantenida por compatibilidad: este comando ya carga exclusivamente los catálogos del congreso.",
        )

    def handle(self, *args, **opts):
        d = json.loads(DATOS.read_text(encoding="utf-8"))

        with transaction.atomic():
            # --- Congreso ---
            _guardar(TipoPatrocinador, [(r["id"], {"nombre": r["nombre"]}) for r in d["tipos_patrocinador"]])
            _guardar(Patrocinador, [(r["id"], {"nombre": r["nombre"], "tipo_id": r["tipo_id"], "activo": r["activo"]}) for r in d["patrocinadores"]])
            _guardar(ConceptoCuota, [(r["id"], {"nombre": r["nombre"]}) for r in d["conceptos_cuota"]])
            _guardar(Actividad, [(r["id"], {"nombre": r["nombre"], "evaluadores_por_trabajo": r["evaluadores"]}) for r in d["actividades"]])
            for r in d["limites_trabajo"]:
                LimiteTrabajo.objects.update_or_create(actividad_id=r["actividad_id"], defaults={"limite": r["limite"]})
            _guardar(CampusCongreso, [(r["id"], {"nombre": r["nombre"]}) for r in d["campus_congreso"]])
            _guardar(Edificio, [(r["id"], {"campus_id": r["campus_id"], "nombre": r["nombre"]}) for r in d["edificios"]])
            _guardar(Aula, [(r["id"], {"edificio_id": r["edificio_id"], "nombre": r["nombre"], "capacidad": r["capacidad"]}) for r in d["aulas"]])
            for r in d["documentos"]:
                Documento.objects.update_or_create(nombre=r["nombre"], defaults={"descripcion": r["descripcion"], "tipo_documento": r["tipo"]})
            _guardar(Fase, [(r["id"], {"actividad_id": r["actividad_id"], "nombre": r["nombre"], "descripcion": r["descripcion"], "secuencia": r["secuencia"], "activa": r["activa"]}) for r in d["fases"]])
            # Preguntas de evaluación: las de la fase 5 (extenso) son del diccionario; las de resumen son PROVISIONALES.
            _guardar(Pregunta, [(r["id"], {"fase_id": r["fase_id"], "texto": r["texto"], "activa": True}) for r in d.get("preguntas", [])])
            if d.get("fechas_importantes"):
                for r in d["fechas_importantes"]:
                    FechaImportante.objects.update_or_create(
                        nombre=r["nombre"], defaults={"descripcion": r["descripcion"]}
                    )
            else:
                from congreso.ventanas import CATALOGO as fechas_proceso
                for nombre, descripcion in fechas_proceso.values():
                    FechaImportante.objects.get_or_create(nombre=nombre, defaults={"descripcion": descripcion})

            # Quita los datos de prueba del seed anterior que no están en la hoja (si nadie los usa).
            _quitar_sobrantes(Patrocinador, [r["id"] for r in d["patrocinadores"]])
            _quitar_sobrantes(TipoPatrocinador, [r["id"] for r in d["tipos_patrocinador"]])
            _quitar_sobrantes(ConceptoCuota, [r["id"] for r in d["conceptos_cuota"]])
            _quitar_sobrantes(Actividad, [r["id"] for r in d["actividades"]])

            # Con ids explícitos hay que realinear las secuencias de PostgreSQL.
            modelos = [
                TipoPatrocinador, Patrocinador, ConceptoCuota, Actividad,
                LimiteTrabajo, CampusCongreso, Edificio, Aula, Documento, Fase, Pregunta,
            ]
            with connection.cursor() as cur:
                for sql in connection.ops.sequence_reset_sql(no_style(), modelos):
                    cur.execute(sql)

        self.stdout.write(self.style.SUCCESS(
            f"Catálogos del congreso cargados: {len(d['patrocinadores'])} patrocinadores, "
            f"{len(d['documentos'])} documentos, {len(d['fases'])} fases, {len(d['actividades'])} actividades."
        ))
