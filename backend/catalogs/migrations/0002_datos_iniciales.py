"""Datos iniciales de catálogos de usuario: países, estados, instituciones, campus, niveles, estatus, áreas, ladas, categorías de ticket y comités.

Antes los cargaban varias migraciones de datos; al rehacer las migraciones desde cero
se exportaron a catalogs/fixtures/catalogos_usuario.json y se cargan aquí.
"""
import json
from pathlib import Path

from django.core.management.color import no_style
from django.db import migrations, models

ARCHIVO = Path(__file__).resolve().parent.parent / "fixtures" / "catalogos_usuario.json"


def cargar(apps, schema_editor):
    registros = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    usados = []
    for r in registros:
        modelo = apps.get_model(r["model"])
        datos = {}
        for nombre, valor in r["fields"].items():
            campo = modelo._meta.get_field(nombre)
            datos[campo.attname if campo.many_to_one else nombre] = valor
        if not isinstance(modelo._meta.pk, models.CompositePrimaryKey):
            datos[modelo._meta.pk.attname] = r["pk"]
        modelo.objects.using(schema_editor.connection.alias).create(**datos)
        if modelo not in usados:
            usados.append(modelo)
    # Se insertaron ids explícitos: hay que mover los contadores (secuencias) para los siguientes registros.
    with schema_editor.connection.cursor() as cursor:
        for sql in schema_editor.connection.ops.sequence_reset_sql(no_style(), usados):
            cursor.execute(sql)


def quitar(apps, schema_editor):
    registros = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    for nombre_modelo in reversed(list(dict.fromkeys(r["model"] for r in registros))):
        apps.get_model(nombre_modelo).objects.using(schema_editor.connection.alias).all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("catalogs", "0001_initial"),
        ("congreso", "0001_initial"),
        ("soporte", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(cargar, quitar),
    ]
