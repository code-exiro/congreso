# Generated manually for the landing/program and per-congress sponsor controls.
from django.db import migrations, models
import congreso.validators


class Migration(migrations.Migration):
    dependencies = [("congreso", "0002_datos_iniciales")]

    operations = [
        migrations.AddField(
            model_name="pagina",
            name="programa_vista_previa",
            field=models.ImageField(blank=True, db_column="programa_vista_previa", null=True, upload_to="congreso/pagina/", validators=[congreso.validators.extensions("jpg", "jpeg"), congreso.validators.max_size_mb(2)], verbose_name="vista previa del programa"),
        ),
        migrations.AddField(
            model_name="congresopatrocinador",
            name="activo",
            field=models.BooleanField(db_column="activo_en_congreso", default=True, verbose_name="activo en este congreso"),
        ),
    ]
