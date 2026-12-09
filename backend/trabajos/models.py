"""Modelos de trabajos, evaluación, horarios y asistencia (borrador local, Diccionario CONING).

Las tablas y columnas siguen el diagrama "BASE DE DATOS CONING" (db_table / db_column).
Los nombres de los atributos en Python no cambian, para no tocar la API ni el frontend.
Las tablas puente usan llave primaria compuesta, como en el diagrama.
"""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone


class Fase(models.Model):
    """Fase: paso por el que avanza un trabajo dentro de su actividad."""

    id = models.BigAutoField(primary_key=True, db_column="id_fase")
    actividad = models.ForeignKey("congreso.Actividad", on_delete=models.PROTECT, related_name="fases", db_column="id_actividad", verbose_name="actividad")
    nombre = models.CharField(max_length=100, db_column="nombre_fase", verbose_name="nombre de la fase")
    descripcion = models.CharField(max_length=255, blank=True, db_column="descripcion_fase", verbose_name="descripción")
    secuencia = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="secuencia", verbose_name="secuencia")
    activa = models.BooleanField(default=True, db_column="activo", verbose_name="activa")

    def __str__(self):
        return f"{self.actividad} · {self.secuencia}. {self.nombre}"

    class Meta:
        db_table = "Fase"
        verbose_name = "fase"
        verbose_name_plural = "fases"
        ordering = ["actividad", "secuencia"]


class Pregunta(models.Model):
    """Pregunta de evaluación de una fase."""

    id = models.BigAutoField(primary_key=True, db_column="id_pregunta")
    fase = models.ForeignKey(Fase, on_delete=models.PROTECT, related_name="preguntas", db_column="id_fase", verbose_name="fase")
    texto = models.CharField(max_length=500, db_column="pregunta", verbose_name="pregunta")
    activa = models.BooleanField(default=True, db_column="activo", verbose_name="activa")

    def __str__(self):
        return self.texto[:60]

    class Meta:
        db_table = "Pregunta"
        verbose_name = "pregunta"
        verbose_name_plural = "preguntas"


class Documento(models.Model):
    """Documento: tipo de documento que se adjunta a un trabajo."""

    id = models.BigAutoField(primary_key=True, db_column="id_documento")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_documento", verbose_name="nombre del documento")
    descripcion = models.CharField(max_length=255, blank=True, db_column="descripcion_documento", verbose_name="descripción")
    tipo_documento = models.CharField(max_length=50, db_column="tipo_documento", verbose_name="tipo de documento")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "Documento"
        verbose_name = "documento"
        verbose_name_plural = "documentos"
        ordering = ["nombre"]


class Trabajo(models.Model):
    """Trabajo enviado a un congreso.

    BORRADOR: para presentar un trabajo el usuario debe tener el perfil completo;
    esa regla va en la API, no en el modelo.
    """

    id = models.BigAutoField(primary_key=True, db_column="id_trabajo")
    congreso = models.ForeignKey("congreso.Congreso", on_delete=models.PROTECT, related_name="trabajos", db_column="id_congreso", verbose_name="congreso")
    actividad = models.ForeignKey("congreso.Actividad", on_delete=models.PROTECT, related_name="trabajos", db_column="id_actividad", verbose_name="actividad")
    area = models.ForeignKey("catalogs.Area", on_delete=models.PROTECT, related_name="trabajos", db_column="id_area", verbose_name="área")
    fase = models.ForeignKey(Fase, on_delete=models.PROTECT, related_name="trabajos", db_column="id_fase", verbose_name="fase actual")
    clave = models.CharField(max_length=20, unique=True, editable=False, db_column="clave_trabajo", verbose_name="clave del trabajo")
    titulo = models.CharField(max_length=250, db_column="titulo_trabajo", verbose_name="título")
    resumen = models.CharField(max_length=2000, db_column="resumen_trabajo", verbose_name="resumen")
    palabras_clave = models.CharField(max_length=200, db_column="palabras_clave", verbose_name="palabras clave")
    expuesto = models.BooleanField(default=False, db_column="expuso_trabajo", verbose_name="expuesto")
    fecha_registro = models.DateTimeField(default=timezone.now, db_column="fecha_registro", verbose_name="fecha de registro")
    # BORRADOR: no está en el diccionario; guarda el motivo que escribe el comité al dictaminar el resumen.
    observaciones = models.TextField(blank=True, db_column="observaciones_trabajo", verbose_name="observaciones del comité")

    def save(self, *args, **kwargs):
        # Clave generada por el sistema (borrador): T000001, T000002...
        if not self.clave:
            with transaction.atomic():
                self.clave = f"tmp-{timezone.now().timestamp():.6f}"[:20]
                super().save(*args, **kwargs)
                self.clave = f"T{self.pk:06d}"
                super().save(update_fields=["clave"])
            return
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.clave} - {self.titulo[:50]}"

    class Meta:
        db_table = "Trabajo"
        verbose_name = "trabajo"
        verbose_name_plural = "trabajos"
        ordering = ["-fecha_registro"]


class TrabajoDocumento(models.Model):
    """TrabajoDocumento: documentos de un trabajo. Llave compuesta (id_trabajo, id_documento)."""

    pk = models.CompositePrimaryKey("trabajo_id", "documento_id")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="documentos", db_column="id_trabajo", verbose_name="trabajo")
    documento = models.ForeignKey(Documento, on_delete=models.PROTECT, related_name="trabajos", db_column="id_documento", verbose_name="documento")
    contenido = models.FileField(upload_to="trabajos/documentos/", db_column="contenido", verbose_name="archivo")

    def __str__(self):
        return f"{self.trabajo.clave} - {self.documento}"

    class Meta:
        db_table = "TrabajoDocumento"
        verbose_name = "documento del trabajo"
        verbose_name_plural = "documentos del trabajo"


class UsuarioTrabajo(models.Model):
    """UsuarioTrabajo: autores de un trabajo. Llave compuesta (id_usuario, id_trabajo).

    Quien entrega el trabajo es el autor; el resto, coautores.
    """

    pk = models.CompositePrimaryKey("usuario_id", "trabajo_id")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="autorias", db_column="id_usuario", verbose_name="usuario")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="autores", db_column="id_trabajo", verbose_name="trabajo")
    es_autor = models.BooleanField(default=False, db_column="autoria", verbose_name="autor (no coautor)")
    orden_autor = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="orden_autor", verbose_name="orden de autoría")

    def __str__(self):
        return f"{self.usuario} - {self.trabajo.clave}"

    class Meta:
        db_table = "UsuarioTrabajo"
        verbose_name = "autor del trabajo"
        verbose_name_plural = "autores del trabajo"
        ordering = ["trabajo", "orden_autor"]


class Evaluador(models.Model):
    """Evaluador: asignación de un evaluador a un trabajo."""

    id = models.BigAutoField(primary_key=True, db_column="id_evaluador")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="evaluaciones", db_column="id_usuario", verbose_name="evaluador")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="evaluadores", db_column="id_trabajo", verbose_name="trabajo")
    numero = models.PositiveIntegerField(validators=[MinValueValidator(1)], db_column="numero_evaluador", verbose_name="número de evaluador")
    # BORRADOR (23-nov-2026): el mismo evaluador revisa el resumen y luego el extenso; cada vuelta al ponente abre una ronda nueva.
    etapa = models.CharField(max_length=10, choices=[("resumen", "Resumen"), ("extenso", "Extenso")], default="resumen", db_column="etapa_evaluacion", verbose_name="etapa")
    ronda = models.PositiveIntegerField(default=1, db_column="ronda_evaluacion", verbose_name="ronda")
    dictamen = models.CharField(max_length=50, null=True, blank=True, db_column="dictamen", verbose_name="dictamen")
    # BORRADOR: campos que no están en el diccionario, los usa el módulo del evaluador.
    comentario = models.TextField(blank=True, db_column="comentario_evaluador", verbose_name="comentario general")
    fecha_asignacion = models.DateTimeField(default=timezone.now, db_column="fecha_asignacion", verbose_name="fecha de asignación")
    fecha_limite = models.DateTimeField(null=True, blank=True, db_column="fecha_limite", verbose_name="fecha límite")
    fecha_envio = models.DateTimeField(null=True, blank=True, db_column="fecha_envio", verbose_name="fecha de envío")

    def __str__(self):
        return f"{self.usuario} evalúa {self.trabajo.clave}"

    class Meta:
        db_table = "Evaluador"
        verbose_name = "evaluador asignado"
        verbose_name_plural = "evaluadores asignados"
        constraints = [models.UniqueConstraint(fields=["usuario", "trabajo", "etapa", "ronda"], name="unico_evaluador_trabajo_etapa_ronda")]


class TrabajoPregunta(models.Model):
    """TrabajoPregunta: respuesta de un evaluador a una pregunta sobre un trabajo."""

    class Respuesta(models.TextChoices):
        SI = "Sí", "Sí"
        NO = "No", "No"

    id = models.BigAutoField(primary_key=True, db_column="id_trabajopregunta")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="respuestas", db_column="id_trabajo", verbose_name="trabajo")
    pregunta = models.ForeignKey(Pregunta, on_delete=models.PROTECT, related_name="respuestas", db_column="id_pregunta", verbose_name="pregunta")
    evaluador = models.ForeignKey(Evaluador, on_delete=models.PROTECT, related_name="respuestas", db_column="id_evaluador", verbose_name="evaluador")
    fecha = models.DateTimeField(default=timezone.now, db_column="fecha", verbose_name="fecha")
    respuesta = models.CharField(max_length=2, choices=Respuesta.choices, null=True, blank=True, db_column="respuesta", verbose_name="respuesta")
    observacion = models.TextField(null=True, blank=True, db_column="observacion", verbose_name="observación")

    def __str__(self):
        return f"{self.trabajo.clave} - {self.pregunta}"

    class Meta:
        db_table = "TrabajoPregunta"
        verbose_name = "respuesta de evaluación"
        verbose_name_plural = "respuestas de evaluación"
        constraints = [models.UniqueConstraint(fields=["trabajo", "pregunta", "evaluador"], name="unico_trabajo_pregunta_evaluador")]


class Horario(models.Model):
    """Horario: programación de la presentación de un trabajo."""

    id = models.BigAutoField(primary_key=True, db_column="id_horario")
    aula = models.ForeignKey("congreso.Aula", on_delete=models.PROTECT, related_name="horarios", db_column="id_aula", verbose_name="aula")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="horarios", db_column="id_trabajo", verbose_name="trabajo")
    fecha = models.DateField(db_column="fecha", verbose_name="fecha")
    hora_inicio = models.TimeField(db_column="hora_inicio", verbose_name="hora de inicio")
    hora_fin = models.TimeField(db_column="hora_fin", verbose_name="hora de fin")

    def __str__(self):
        return f"{self.trabajo.clave} {self.fecha} {self.hora_inicio}"

    class Meta:
        db_table = "Horario"
        verbose_name = "horario"
        verbose_name_plural = "horarios"
        ordering = ["fecha", "hora_inicio"]
        constraints = [models.CheckConstraint(condition=models.Q(hora_fin__gt=models.F("hora_inicio")), name="check_horario_horas")]


class Asistencia(models.Model):
    """Asistencia de un usuario a un trabajo de un congreso. Llave compuesta (id_usuario, id_congreso, id_trabajo)."""

    pk = models.CompositePrimaryKey("usuario_id", "congreso_id", "trabajo_id")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="asistencias", db_column="id_usuario", verbose_name="usuario")
    congreso = models.ForeignKey("congreso.Congreso", on_delete=models.CASCADE, related_name="asistencias", db_column="id_congreso", verbose_name="congreso")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="asistencias", db_column="id_trabajo", verbose_name="trabajo")
    fecha_hora = models.DateTimeField(default=timezone.now, db_column="hora_fecha", verbose_name="fecha y hora")

    def __str__(self):
        return f"{self.usuario} - {self.trabajo.clave}"

    class Meta:
        db_table = "Asistencia"
        verbose_name = "asistencia"
        verbose_name_plural = "asistencias"


class AutorizacionConstancia(models.Model):
    """AutorizacionConstancia (agregar al diagrama): el administrador autoriza liberar la constancia de una persona en un trabajo.

    BORRADOR (no está en el diccionario): minuta del 1-oct-2026, «toda liberación de constancias pasa por la autorización formal del
    Administrador». Además de culminar el trabajo y tener el pago validado, la constancia solo se libera si existe esta fila.
    """

    id = models.BigAutoField(primary_key=True, db_column="id_autorizacion")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="constancias_autorizadas", db_column="id_usuario", verbose_name="usuario")
    trabajo = models.ForeignKey(Trabajo, on_delete=models.CASCADE, related_name="constancias_autorizadas", db_column="id_trabajo", verbose_name="trabajo")
    autorizada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="constancias_que_autorizo", db_column="id_usuario_autorizo", verbose_name="autorizada por")
    fecha_autorizacion = models.DateTimeField(default=timezone.now, db_column="fecha_autorizacion", verbose_name="fecha de autorización")

    def __str__(self):
        return f"{self.usuario} - {self.trabajo.clave}"

    class Meta:
        db_table = "AutorizacionConstancia"
        verbose_name = "autorización de constancia"
        verbose_name_plural = "autorizaciones de constancias"
        constraints = [models.UniqueConstraint(fields=["usuario", "trabajo"], name="unica_autorizacion_constancia")]
