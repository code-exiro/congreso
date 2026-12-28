"""Migra los logotipos de ejemplo de la landing a los registros de patrocinadores."""
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import migrations


ARCHIVOS = ["ECC_2.png", "GECKO.png", "PAPIME_2.png", "DGTIC.png", "PAPIME.png", "FES.png", "ECC.png"]


def cargar_patrocinadores(apps, schema_editor):
    Patrocinador = apps.get_model("congreso", "Patrocinador")
    TipoPatrocinador = apps.get_model("congreso", "TipoPatrocinador")
    Congreso = apps.get_model("congreso", "Congreso")
    CongresoPatrocinador = apps.get_model("congreso", "CongresoPatrocinador")
    db = schema_editor.connection.alias
    tipo, _ = TipoPatrocinador.objects.using(db).get_or_create(nombre="Institucional")
    carpeta = Path(__file__).resolve().parents[3] / "frontend" / "public" / "images"

    for nombre_archivo in ARCHIVOS:
        nombre = Path(nombre_archivo).stem
        patrocinador, _ = Patrocinador.objects.using(db).get_or_create(
            nombre=nombre,
            defaults={"tipo_id": tipo.pk, "activo": True},
        )
        if not patrocinador.logo:
            origen = carpeta / nombre_archivo
            if origen.exists():
                destino = f"patrocinadores/{nombre_archivo}"
                if not default_storage.exists(destino):
                    with origen.open("rb") as archivo:
                        destino = default_storage.save(destino, ContentFile(archivo.read()))
                patrocinador.logo = destino
                patrocinador.save(update_fields=["logo"], using=db)

    # La landing de la edición vigente debe mostrar los patrocinadores que antes
    # estaban definidos de forma estática en el frontend.
    vigente = Congreso.objects.using(db).order_by("-edicion_congreso", "-pk").first()
    if vigente:
        nombres = [Path(nombre_archivo).stem for nombre_archivo in ARCHIVOS]
        for patrocinador in Patrocinador.objects.using(db).filter(nombre__in=nombres):
            CongresoPatrocinador.objects.using(db).get_or_create(
                congreso_id=vigente.pk,
                patrocinador_id=patrocinador.pk,
                defaults={"activo": True},
            )


def sin_reversa(apps, schema_editor):
    # No borrar logotipos que podrían estar ya asociados a una edición.
    pass


class Migration(migrations.Migration):
    dependencies = [("congreso", "0003_programa_preview_sponsor_active")]
    operations = [migrations.RunPython(cargar_patrocinadores, sin_reversa)]
