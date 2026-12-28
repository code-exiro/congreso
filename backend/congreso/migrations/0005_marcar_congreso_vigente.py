from django.db import migrations, models


def marcar_edicion_actual(apps, schema_editor):
    Congreso = apps.get_model("congreso", "Congreso")
    db = schema_editor.connection.alias
    vigente = Congreso.objects.using(db).order_by("-edicion_congreso", "-pk").first()
    if vigente:
        Congreso.objects.using(db).filter(pk=vigente.pk).update(es_vigente=True)


def desmarcar_edicion_actual(apps, schema_editor):
    Congreso = apps.get_model("congreso", "Congreso")
    Congreso.objects.using(schema_editor.connection.alias).update(es_vigente=False)


class Migration(migrations.Migration):
    dependencies = [("congreso", "0004_cargar_patrocinadores_iniciales")]

    operations = [
        migrations.AddField(
            model_name="congreso",
            name="es_vigente",
            field=models.BooleanField(db_column="es_vigente", default=False, verbose_name="edición vigente para la landing"),
        ),
        migrations.RunPython(marcar_edicion_actual, desmarcar_edicion_actual),
    ]
