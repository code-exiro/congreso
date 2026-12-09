# backend/catalogs/models.py
# Las tablas y columnas siguen el diagrama "BASE DE DATOS CONING" (db_table / db_column).
# Los nombres de los atributos en Python no cambian, para no tocar la API ni el frontend.

from django.db import models


class Country(models.Model):
    """Pais."""

    id = models.BigAutoField(primary_key=True, db_column="id_pais")
    name = models.CharField(
        max_length=150,
        unique=True,
        db_column="nombre_pais",
        verbose_name="nombre del país",
    )

    def __str__(self):
        return self.name

    class Meta:
        db_table = "Pais"
        verbose_name = "país"
        verbose_name_plural = "países"
        ordering = ["name"]


class State(models.Model):
    """Estado."""

    id = models.BigAutoField(primary_key=True, db_column="id_estado")
    country = models.ForeignKey(
        Country,
        on_delete=models.PROTECT,
        related_name="states",
        db_column="id_pais",
        verbose_name="país",
    )

    name = models.CharField(
        max_length=150,
        db_column="nombre_estado",
        verbose_name="nombre del estado",
    )

    def __str__(self):
        return f"{self.name}, {self.country.name}"

    class Meta:
        db_table = "Estado"
        verbose_name = "estado"
        verbose_name_plural = "estados"
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                fields=["country", "name"],
                name="unique_state_per_country",
            )
        ]


class AcademicLevel(models.Model):
    """NivelAcademico."""

    id = models.BigAutoField(primary_key=True, db_column="id_nivel")
    degree = models.CharField(
        max_length=150,
        unique=True,
        db_column="grado_nivel",
        verbose_name="grado académico",
    )

    description = models.TextField(
        blank=True,
        db_column="descripcion_nivel",
        verbose_name="descripción",
    )

    def __str__(self):
        return self.degree

    class Meta:
        db_table = "NivelAcademico"
        verbose_name = "nivel académico"
        verbose_name_plural = "niveles académicos"
        ordering = ["degree"]


class AcademicStatus(models.Model):
    """EstatusAcademico."""

    id = models.BigAutoField(primary_key=True, db_column="id_estatus")
    code = models.CharField(
        max_length=30,
        unique=True,
        db_column="clave_estatus",
        verbose_name="clave de estatus académico",
    )
    name = models.CharField(
        max_length=50,
        unique=True,
        db_column="nombre_estatus",
        verbose_name="estatus académico",
    )

    def __str__(self):
        return self.name

    class Meta:
        db_table = "EstatusAcademico"
        verbose_name = "estatus académico"
        verbose_name_plural = "estatus académicos"
        ordering = ["id"]


class Area(models.Model):
    """Area."""

    id = models.BigAutoField(primary_key=True, db_column="id_area")
    code = models.CharField(
        max_length=50,
        unique=True,
        db_column="clave_area",
        verbose_name="clave del área",
    )

    name = models.CharField(
        max_length=200,
        db_column="nombre_area",
        verbose_name="nombre del área",
    )

    def __str__(self):
        return f"{self.code} - {self.name}"

    class Meta:
        db_table = "Area"
        verbose_name = "área"
        verbose_name_plural = "áreas"
        ordering = ["name"]


class Institution(models.Model):
    """Institucion."""

    id = models.BigAutoField(primary_key=True, db_column="id_institucion")
    name = models.CharField(
        max_length=255,
        unique=True,
        db_column="nombre_institucion",
        verbose_name="nombre de la institución",
    )
    acronym = models.CharField(
        max_length=50,
        blank=True,
        default="",
        db_column="acronimo_institucion",
        verbose_name="acrónimo",
    )

    def __str__(self):
        return self.name

    class Meta:
        db_table = "Institucion"
        verbose_name = "institución"
        verbose_name_plural = "instituciones"
        ordering = ["name"]


class Campus(models.Model):
    """Campus (de una institución)."""

    id = models.BigAutoField(primary_key=True, db_column="id_campus")
    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        related_name="campuses",
        db_column="id_institucion",
        verbose_name="institución",
    )
    name = models.CharField(
        max_length=255,
        db_column="nombre_campus",
        verbose_name="nombre del campus",
    )
    acronym = models.CharField(
        max_length=80,
        blank=True,
        default="",
        db_column="acronimo_campus",
        verbose_name="acrónimo",
    )

    def __str__(self):
        return f"{self.name} ({self.institution.name})"

    class Meta:
        db_table = "Campus"
        verbose_name = "campus"
        verbose_name_plural = "campus"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "name"],
                name="unique_campus_per_institution",
            )
        ]


class DialingCode(models.Model):
    """Lada."""

    id = models.BigAutoField(primary_key=True, db_column="id_lada")
    code = models.CharField(
        max_length=50,
        db_column="digitos_lada",
        verbose_name="lada telefónica",
    )
    country_name = models.CharField(
        max_length=150,
        db_column="lugar_lada",
        verbose_name="país de la lada",
    )
    country = models.ForeignKey(
        Country,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dialing_codes",
        db_column="id_pais",
        verbose_name="país",
    )

    def __str__(self):
        return f"{self.code} ({self.country_name})"

    class Meta:
        db_table = "Lada"
        verbose_name = "lada telefónica"
        verbose_name_plural = "ladas telefónicas"
        ordering = ["country_name", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["code", "country_name"],
                name="unique_dialing_code_per_country_name",
            )
        ]
