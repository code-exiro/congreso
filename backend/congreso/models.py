"""Modelos del congreso (borrador local basado en el Diccionario de Datos CONING).

Las tablas y columnas siguen el diagrama "BASE DE DATOS CONING" (db_table / db_column).
Los nombres de los atributos en Python no cambian, para no tocar la API ni el frontend.
Las tablas puente usan llave primaria compuesta, como en el diagrama.
"""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from .validators import extensions, hex_color, issn_format, max_size_mb, phone_digits

IMG_2MB = [extensions("jpg", "jpeg"), max_size_mb(2)]


class Congreso(models.Model):
    """Congreso: una edición del congreso."""

    class Modalidad(models.TextChoices):
        PRESENCIAL = "Presencial", "Presencial"
        ONLINE = "Online", "Online"
        HIBRIDO = "Híbrido", "Híbrido"

    id = models.BigAutoField(primary_key=True, db_column="id_congreso")
    nombre_congreso = models.CharField(max_length=200, db_column="nombre_congreso", verbose_name="nombre del congreso")
    edicion_congreso = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="edicion_congreso", verbose_name="edición")
    modalidad_congreso = models.CharField(max_length=10, choices=Modalidad.choices, db_column="modalidad_congreso", verbose_name="modalidad")
    es_vigente = models.BooleanField(default=False, db_column="es_vigente", verbose_name="edición vigente para la landing")
    correo_congreso = models.EmailField(max_length=254, db_column="correo_congreso", verbose_name="correo del congreso")
    # BORRADOR: el diccionario pide guardarla; conviene cifrarla o moverla al .env.
    contrasena_aplicacion = models.CharField(max_length=255, db_column="contrasenia_aplicacion", verbose_name="contraseña de aplicación")
    convocatoria = models.FileField(upload_to="congreso/", null=True, blank=True, validators=[extensions("pdf")], db_column="convocatoria", verbose_name="convocatoria")
    aviso_privacidad = models.FileField(upload_to="congreso/", null=True, blank=True, validators=[extensions("pdf")], db_column="aviso_privacidad", verbose_name="aviso de privacidad")
    terminos_condiciones = models.FileField(upload_to="congreso/", null=True, blank=True, validators=[extensions("pdf")], db_column="terminos_condiciones", verbose_name="términos y condiciones")
    plantilla_extenso = models.FileField(upload_to="congreso/plantillas/", null=True, blank=True, validators=[extensions("doc", "docx")], db_column="plantilla_extenso", verbose_name="plantilla de extenso")
    plantilla_constancia = models.FileField(upload_to="congreso/plantillas/", null=True, blank=True, db_column="plantilla_constancia", verbose_name="plantilla de constancia")
    plantilla_fondo_videoponencia = models.FileField(upload_to="congreso/plantillas/", null=True, blank=True, db_column="plantilla_fondo_videoponencia", verbose_name="plantilla de fondo para videoponencia")
    plantilla_presentacion = models.FileField(upload_to="congreso/plantillas/", null=True, blank=True, db_column="plantilla_presentacion", verbose_name="plantilla de presentación")
    plantilla_autores = models.FileField(upload_to="congreso/plantillas/", null=True, blank=True, db_column="plantilla_autores", verbose_name="plantilla para autores")
    # BORRADOR: no está en el diccionario. «Roles y Privilegios» pide un máximo de trabajos por evaluador (5 por defecto).
    max_trabajos_por_evaluador = models.PositiveIntegerField(default=5, validators=[MinValueValidator(1)], db_column="max_trabajos_evaluador", verbose_name="máximo de trabajos por evaluador")
    # Minuta 13-nov-2026: tope global de trabajos por usuario en la edición, sumando todas las modalidades.
    limite_trabajos = models.PositiveIntegerField(default=6, validators=[MinValueValidator(1)], db_column="limite_trabajos", verbose_name="límite global de trabajos por usuario")
    ubicacion_sede = models.CharField(max_length=255, blank=True, db_column="ubicacion_sede", verbose_name="ubicación de la sede")
    contacto_correo = models.EmailField(max_length=254, db_column="contacto_correo", verbose_name="correo de contacto")
    contacto_telefono = models.CharField(max_length=15, validators=[phone_digits], db_column="contacto_telefono", verbose_name="teléfono de contacto")
    url_revista = models.URLField(max_length=255, null=True, blank=True, db_column="url_revista", verbose_name="URL de la revista")
    issn = models.CharField(max_length=9, null=True, blank=True, validators=[issn_format], db_column="issn", verbose_name="ISSN")
    qr_congreso = models.ImageField(upload_to="congreso/qr/", null=True, blank=True, db_column="qr_congreso", verbose_name="código QR")

    def __str__(self):
        return f"{self.nombre_congreso} (edición {self.edicion_congreso})"

    class Meta:
        db_table = "Congreso"
        verbose_name = "congreso"
        verbose_name_plural = "congresos"
        ordering = ["-edicion_congreso"]
        constraints = [
            models.UniqueConstraint(fields=["nombre_congreso", "edicion_congreso"], name="unico_congreso_nombre_edicion"),
        ]


class Pagina(models.Model):
    """Pagina: personalización visual del congreso. Una por congreso."""

    id = models.BigAutoField(primary_key=True, db_column="id_pagina")
    congreso = models.OneToOneField(Congreso, on_delete=models.CASCADE, related_name="pagina", db_column="id_congreso", verbose_name="congreso")
    color_banner = models.CharField(max_length=7, null=True, blank=True, validators=[hex_color], db_column="color_banner", verbose_name="color del banner")
    cartel = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="cartel", verbose_name="cartel")
    banner = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="banner", verbose_name="banner")
    logo_congreso = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="logo_congreso", verbose_name="logotipo del congreso")
    logo_departamento = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="logo_departamento", verbose_name="logotipo del departamento")
    imagen_login = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="imagen_login", verbose_name="imagen de inicio de sesión")
    imagen_contrasena = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="imagen_contrasenia", verbose_name="imagen de recuperar contraseña")
    imagen_crear_cuenta = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="imagen_crear_cuenta", verbose_name="imagen de crear cuenta")
    programa = models.FileField(upload_to="congreso/pagina/", null=True, blank=True, validators=[extensions("pdf"), max_size_mb(5)], db_column="programa", verbose_name="programa general PDF")
    programa_vista_previa = models.ImageField(upload_to="congreso/pagina/", null=True, blank=True, validators=IMG_2MB, db_column="programa_vista_previa", verbose_name="vista previa del programa")
    # Contenido editable de la landing (textos, fechas, enlaces y URLs de archivos). Se hereda al crear un congreso nuevo.
    contenido = models.JSONField(default=dict, blank=True, db_column="contenido", verbose_name="contenido de la landing")

    def __str__(self):
        return f"Página de {self.congreso}"

    class Meta:
        db_table = "Pagina"
        verbose_name = "página del congreso"
        verbose_name_plural = "páginas del congreso"


class TipoPatrocinador(models.Model):
    """TipoPatrocinador."""

    id = models.BigAutoField(primary_key=True, db_column="id_tipopa")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_tipopa", verbose_name="tipo de patrocinador")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "TipoPatrocinador"
        verbose_name = "tipo de patrocinador"
        verbose_name_plural = "tipos de patrocinador"
        ordering = ["nombre"]


class Patrocinador(models.Model):
    """Patrocinador."""

    id = models.BigAutoField(primary_key=True, db_column="id_patrocinador")
    tipo = models.ForeignKey(TipoPatrocinador, on_delete=models.PROTECT, related_name="patrocinadores", db_column="id_tipopa", verbose_name="tipo")
    nombre = models.CharField(max_length=150, unique=True, db_column="nombre_patrocinador", verbose_name="nombre del patrocinador")
    logo = models.ImageField(upload_to="patrocinadores/", null=True, blank=True, validators=[extensions("jpg", "jpeg", "png"), max_size_mb(2)], db_column="logo_patrocinador", verbose_name="logotipo")
    activo = models.BooleanField(default=True, db_column="activo", verbose_name="activo")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "Patrocinador"
        verbose_name = "patrocinador"
        verbose_name_plural = "patrocinadores"
        ordering = ["nombre"]


class CongresoPatrocinador(models.Model):
    """CongresoPatrocinador. Llave compuesta (id_congreso, id_patrocinador)."""

    pk = models.CompositePrimaryKey("congreso_id", "patrocinador_id")
    congreso = models.ForeignKey(Congreso, on_delete=models.CASCADE, related_name="patrocinadores", db_column="id_congreso", verbose_name="congreso")
    patrocinador = models.ForeignKey(Patrocinador, on_delete=models.PROTECT, related_name="congresos", db_column="id_patrocinador", verbose_name="patrocinador")
    activo = models.BooleanField(default=True, db_column="activo_en_congreso", verbose_name="activo en este congreso")

    def __str__(self):
        return f"{self.congreso} - {self.patrocinador}"

    class Meta:
        db_table = "CongresoPatrocinador"
        verbose_name = "patrocinador del congreso"
        verbose_name_plural = "patrocinadores del congreso"


class FechaImportante(models.Model):
    """FechaImportante: catálogo."""

    id = models.BigAutoField(primary_key=True, db_column="id_fecha")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_fecha", verbose_name="nombre")
    descripcion = models.CharField(max_length=255, blank=True, db_column="descripcion_fecha", verbose_name="descripción")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "FechaImportante"
        verbose_name = "fecha importante"
        verbose_name_plural = "fechas importantes"
        ordering = ["nombre"]


class CongresoFechaImportante(models.Model):
    """CongresoFechas: fechas programadas de un congreso. Llave compuesta (id_congreso, id_fecha)."""

    pk = models.CompositePrimaryKey("congreso_id", "fecha_importante_id")
    congreso = models.ForeignKey(Congreso, on_delete=models.CASCADE, related_name="fechas_importantes", db_column="id_congreso", verbose_name="congreso")
    fecha_importante = models.ForeignKey(FechaImportante, on_delete=models.PROTECT, related_name="congresos", db_column="id_fecha", verbose_name="fecha importante")
    fecha_inicio = models.DateField(db_column="fecha_inicio", verbose_name="inicio")
    fecha_fin = models.DateField(db_column="fecha_fin", verbose_name="fin")

    def __str__(self):
        return f"{self.congreso} - {self.fecha_importante}"

    class Meta:
        db_table = "CongresoFechas"
        verbose_name = "fecha importante del congreso"
        verbose_name_plural = "fechas importantes del congreso"
        ordering = ["fecha_inicio"]
        constraints = [
            models.CheckConstraint(condition=models.Q(fecha_fin__gte=models.F("fecha_inicio")), name="check_rango_fecha_importante"),
        ]


class Actividad(models.Model):
    """Actividad: tipo de actividad (ponencia, taller...)."""

    id = models.BigAutoField(primary_key=True, db_column="id_actividad")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_actividad", verbose_name="nombre de la actividad")
    trabajos_por_ponente = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)], db_column="trabajos_por_ponente", verbose_name="trabajos por ponente")
    evaluadores_por_trabajo = models.PositiveIntegerField(default=2, validators=[MinValueValidator(1)], db_column="num_evaluadores", verbose_name="evaluadores por trabajo")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "Actividad"
        verbose_name = "actividad"
        verbose_name_plural = "actividades"
        ordering = ["nombre"]


class CongresoActividad(models.Model):
    """CongresoActividad: actividades ofrecidas en un congreso. Llave compuesta (id_congreso, id_actividad)."""

    pk = models.CompositePrimaryKey("congreso_id", "actividad_id")
    congreso = models.ForeignKey(Congreso, on_delete=models.CASCADE, related_name="actividades", db_column="id_congreso", verbose_name="congreso")
    actividad = models.ForeignKey(Actividad, on_delete=models.PROTECT, related_name="congresos", db_column="id_actividad", verbose_name="actividad")
    activa = models.BooleanField(default=True, db_column="activo", verbose_name="activa")

    def __str__(self):
        return f"{self.congreso} - {self.actividad}"

    class Meta:
        db_table = "CongresoActividad"
        verbose_name = "actividad del congreso"
        verbose_name_plural = "actividades del congreso"


class LimiteTrabajo(models.Model):
    """LimiteTrabajo: límite de trabajos por actividad."""

    id = models.BigAutoField(primary_key=True, db_column="id_limite")
    actividad = models.ForeignKey(Actividad, on_delete=models.PROTECT, related_name="limites", db_column="id_actividad", verbose_name="actividad")
    limite = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="limite", verbose_name="límite de trabajos")

    def __str__(self):
        return f"{self.actividad}: {self.limite}"

    class Meta:
        db_table = "LimiteTrabajo"
        verbose_name = "límite de trabajos"
        verbose_name_plural = "límites de trabajos"


class LimiteUsuario(models.Model):
    """LimiteUsuario (agregar al diagrama): límite personalizado de trabajos para un usuario."""

    id = models.BigAutoField(primary_key=True, db_column="id_limite_usuario")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="limites_trabajos", db_column="id_usuario", verbose_name="usuario")
    limite = models.ForeignKey(LimiteTrabajo, on_delete=models.CASCADE, related_name="limites_usuario", db_column="id_limite", verbose_name="límite")
    limite_personalizado = models.PositiveIntegerField(db_column="limite_personalizado", verbose_name="límite personalizado")

    def __str__(self):
        return f"{self.usuario}: {self.limite_personalizado}"

    class Meta:
        db_table = "LimiteUsuario"
        verbose_name = "límite por usuario"
        verbose_name_plural = "límites por usuario"
        constraints = [models.UniqueConstraint(fields=["usuario", "limite"], name="unico_limite_usuario")]


class LimiteEvaluador(models.Model):
    """LimiteEvaluador (agregar al diagrama): máximo de trabajos que puede evaluar una persona en un congreso."""

    id = models.BigAutoField(primary_key=True, db_column="id_limite_evaluador")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="limites_evaluacion", db_column="id_usuario", verbose_name="evaluador")
    congreso = models.ForeignKey("Congreso", on_delete=models.CASCADE, related_name="limites_evaluador", db_column="id_congreso", verbose_name="congreso")
    limite_personalizado = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="limite_personalizado", verbose_name="límite personalizado")

    def __str__(self):
        return f"{self.usuario}: {self.limite_personalizado}"

    class Meta:
        db_table = "LimiteEvaluador"
        verbose_name = "límite por evaluador"
        verbose_name_plural = "límites por evaluador"
        constraints = [models.UniqueConstraint(fields=["usuario", "congreso"], name="unico_limite_evaluador_congreso")]


class ConceptoCuota(models.Model):
    """ConceptoCuota."""

    id = models.BigAutoField(primary_key=True, db_column="id_concepto")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_concepto", verbose_name="concepto")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "ConceptoCuota"
        verbose_name = "concepto de cuota"
        verbose_name_plural = "conceptos de cuota"
        ordering = ["nombre"]


class Cuota(models.Model):
    """Cuota de inscripción por congreso y concepto."""

    id = models.BigAutoField(primary_key=True, db_column="id_cuota")
    congreso = models.ForeignKey(Congreso, on_delete=models.CASCADE, related_name="cuotas", db_column="id_congreso", verbose_name="congreso")
    concepto = models.ForeignKey(ConceptoCuota, on_delete=models.PROTECT, related_name="cuotas", db_column="id_concepto", verbose_name="concepto")
    monto = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)], db_column="monto_cuota", verbose_name="monto")

    def __str__(self):
        return f"{self.concepto} (${self.monto})"

    class Meta:
        db_table = "Cuota"
        verbose_name = "cuota"
        verbose_name_plural = "cuotas"
        ordering = ["congreso", "concepto"]
        constraints = [models.UniqueConstraint(fields=["congreso", "concepto"], name="unica_cuota_congreso_concepto")]


class Pago(models.Model):
    """Pago de una cuota por un usuario."""

    id = models.BigAutoField(primary_key=True, db_column="id_pago")
    cuota = models.ForeignKey(Cuota, on_delete=models.PROTECT, related_name="pagos", db_column="id_cuota", verbose_name="cuota")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pagos", db_column="id_usuario", verbose_name="usuario")
    referencia = models.CharField(max_length=100, db_column="referencia_pago", verbose_name="referencia de pago")
    comprobante_academico = models.FileField(upload_to="pagos/", null=True, blank=True, db_column="comprobante_academico", verbose_name="comprobante académico")
    validado = models.BooleanField(default=False, db_column="validado", verbose_name="validado")
    # BORRADOR: campos que no están en el diccionario, salen del proceso «ADMIN PAGOS» (estatus: en revisión, validado, rechazado).
    class Estado(models.TextChoices):
        REVISION = "revision", "En revisión"
        VALIDADO = "validado", "Validado"
        RECHAZADO = "rechazado", "Rechazado"

    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.REVISION, db_column="estatus_pago", verbose_name="estatus")
    comentario = models.TextField(blank=True, db_column="comentario_pago", verbose_name="comentario del encargado de pagos")
    fecha_envio = models.DateTimeField(default=timezone.now, db_column="fecha_envio", verbose_name="fecha de envío")
    comprobante_pago = models.FileField(upload_to="pagos/comprobantes/", null=True, blank=True, db_column="comprobante_pago", verbose_name="comprobante de pago")
    revisado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="pagos_revisados", db_column="id_usuario_reviso", verbose_name="revisado por")

    def __str__(self):
        return f"{self.usuario} - {self.referencia}"

    class Meta:
        db_table = "Pago"
        verbose_name = "pago"
        verbose_name_plural = "pagos"


# El modelo Constancia se quitó: nadie lo usaba. Las constancias se generan a partir de
# AutorizacionConstancia (app trabajos), el pago validado y el trabajo terminado.


class CampusCongreso(models.Model):
    """CampusCongreso: sede física o virtual donde se realiza el congreso (campo 1, campo 4, campo virtual...).

    En el diagrama aparece como un segundo «Campus» (solo con nombre).
    """

    id = models.BigAutoField(primary_key=True, db_column="id_campus_congreso")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_campus", verbose_name="nombre de la sede")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "CampusCongreso"
        verbose_name = "campus del congreso"
        verbose_name_plural = "campus del congreso"
        ordering = ["nombre"]


class Edificio(models.Model):
    """Edificio de un campus del congreso."""

    id = models.BigAutoField(primary_key=True, db_column="id_edificio")
    campus = models.ForeignKey(CampusCongreso, on_delete=models.PROTECT, related_name="edificios", db_column="id_campus_congreso", verbose_name="campus")
    nombre = models.CharField(max_length=100, db_column="nombre_edificio", verbose_name="nombre del edificio")

    def __str__(self):
        return f"{self.nombre} - {self.campus}"

    class Meta:
        db_table = "Edificio"
        verbose_name = "edificio"
        verbose_name_plural = "edificios"
        ordering = ["nombre"]
        constraints = [models.UniqueConstraint(fields=["campus", "nombre"], name="unico_edificio_por_campus")]


class Aula(models.Model):
    """Aula de un edificio."""

    id = models.BigAutoField(primary_key=True, db_column="id_aula")
    edificio = models.ForeignKey(Edificio, on_delete=models.PROTECT, related_name="aulas", db_column="id_edificio", verbose_name="edificio")
    nombre = models.CharField(max_length=100, db_column="nombre_aula", verbose_name="nombre del aula")
    capacidad = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="capacidad_aula", verbose_name="capacidad")

    def __str__(self):
        return f"{self.nombre} - {self.edificio.nombre}"

    class Meta:
        db_table = "Aula"
        verbose_name = "aula"
        verbose_name_plural = "aulas"
        ordering = ["nombre"]
        constraints = [models.UniqueConstraint(fields=["edificio", "nombre"], name="unico_aula_por_edificio")]


class Comite(models.Model):
    """Comite."""

    id = models.BigAutoField(primary_key=True, db_column="id_comite")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_comite", verbose_name="nombre del comité")
    descripcion = models.CharField(max_length=255, blank=True, db_column="descripcion_comite", verbose_name="descripción")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "Comite"
        verbose_name = "comité"
        verbose_name_plural = "comités"
        ordering = ["nombre"]


class UsuarioComite(models.Model):
    """UsuarioComite. Llave compuesta (id_usuario, id_comite)."""

    pk = models.CompositePrimaryKey("usuario_id", "comite_id")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comites", db_column="id_usuario", verbose_name="usuario")
    comite = models.ForeignKey(Comite, on_delete=models.PROTECT, related_name="miembros", db_column="id_comite", verbose_name="comité")

    def __str__(self):
        return f"{self.usuario} - {self.comite}"

    class Meta:
        db_table = "UsuarioComite"
        verbose_name = "miembro de comité"
        verbose_name_plural = "miembros de comité"
