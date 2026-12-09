"""Compara la estructura real de la BD contra el diccionario de datos (esquema_diagrama.json).

Uso:  python manage.py verificar_esquema

Revisa, para cada una de las tablas del doc «BD CONING: tablas y campos que necesita el sistema actual»:
  - que la tabla exista con ese nombre exacto,
  - que tenga todas sus columnas y ninguna de más,
  - que su llave primaria sea la esperada (simple o compuesta).
Termina con código 1 si encuentra diferencias, para poder usarlo en pruebas automáticas.
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

ARCHIVO = Path(settings.BASE_DIR) / "esquema_diagrama.json"

# Tablas propias de Django que no forman parte del diagrama.
PREFIJOS_DJANGO = ("auth_", "django_", "Usuario_groups", "Usuario_user_permissions")


class Command(BaseCommand):
    help = "Compara las tablas y columnas de la BD contra esquema_diagrama.json (el diccionario de datos)."

    def handle(self, *args, **options):
        esperado = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        tablas = esperado["tablas"]
        sin_uso = set(esperado.get("en_diagrama_sin_uso_hoy", []))

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' ORDER BY table_name, ordinal_position"
            )
            reales = {}
            for tabla, columna in cursor.fetchall():
                reales.setdefault(tabla, []).append(columna)

            cursor.execute(
                """
                SELECT tc.table_name, kcu.column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                  ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
                WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'
                ORDER BY tc.table_name, kcu.ordinal_position
                """
            )
            llaves = {}
            for tabla, columna in cursor.fetchall():
                llaves.setdefault(tabla, []).append(columna)

        problemas = 0
        for tabla, info in tablas.items():
            if tabla not in reales:
                self.stdout.write(self.style.ERROR(f"FALTA LA TABLA  {tabla}"))
                problemas += 1
                continue
            faltan = [c for c in info["columnas"] if c not in reales[tabla]]
            sobran = [c for c in reales[tabla] if c not in info["columnas"]]
            pk_real = llaves.get(tabla, [])
            pk_ok = sorted(pk_real) == sorted(info["llave_primaria"])
            if faltan or sobran or not pk_ok:
                problemas += 1
                self.stdout.write(self.style.ERROR(f"DIFERENTE  {tabla}"))
                if faltan:
                    self.stdout.write(f"    faltan columnas: {', '.join(faltan)}")
                if sobran:
                    self.stdout.write(f"    columnas de más: {', '.join(sobran)}")
                if not pk_ok:
                    self.stdout.write(f"    llave primaria: es ({', '.join(pk_real)}), se esperaba ({', '.join(info['llave_primaria'])})")
            else:
                tipo = "compuesta" if len(pk_real) > 1 else "simple"
                self.stdout.write(f"ok  {tabla:<24} {len(info['columnas']):>2} columnas, llave {tipo} ({', '.join(pk_real)})")

        otras = sorted(t for t in reales if t not in tablas and not t.startswith(PREFIJOS_DJANGO))
        presentes_sin_uso = [t for t in otras if t in sin_uso]
        inesperadas = [t for t in otras if t not in sin_uso]
        if presentes_sin_uso:
            self.stdout.write(f"\nEn el diagrama pero sin uso hoy ({len(presentes_sin_uso)}): {', '.join(presentes_sin_uso)}")
        if inesperadas:
            problemas += 1
            self.stdout.write(self.style.ERROR(f"Tablas que no están en el doc ({len(inesperadas)}): {', '.join(inesperadas)}"))

        total = len(tablas)
        if problemas:
            raise CommandError(f"{problemas} diferencia(s) contra el diccionario de datos ({total} tablas revisadas).")
        self.stdout.write(self.style.SUCCESS(f"\nLas {total} tablas coinciden con el diccionario de datos: nombres, columnas y llaves primarias."))
