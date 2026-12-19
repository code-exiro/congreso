from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from .managers import UserManager

# Las tablas y columnas siguen el diagrama "BASE DE DATOS CONING" (db_table / db_column).
# Los nombres de los atributos en Python no cambian, para no tocar la API ni el frontend.


class User(AbstractUser):
    """Usuario."""

    id = models.BigAutoField(primary_key=True, db_column="id_usuario")
    username = None
    date_joined = None  # se usa created_at (fecha_registro)
    password = models.CharField(max_length=128, db_column="contrasenia", verbose_name="contraseña")
    last_login = models.DateTimeField(null=True, blank=True, db_column="ultimo_acceso", verbose_name="último acceso")
    first_name = models.CharField(max_length=150, blank=True, db_column="nombre_usuario", verbose_name="nombre")
    last_name = models.CharField(max_length=150, blank=True, db_column="apellido_paterno", verbose_name="apellido paterno")
    is_active = models.BooleanField(default=True, db_column="activo", verbose_name="activo")
    is_staff = models.BooleanField(default=False, db_column="es_staff", verbose_name="es staff")
    is_superuser = models.BooleanField(default=False, db_column="es_superusuario", verbose_name="es superusuario")
    email = models.EmailField(unique=True, db_column="correo", verbose_name="correo electrónico")
    maternal_last_name = models.CharField(max_length=150, blank=True, db_column="apellido_materno", verbose_name="apellido materno")

    # Histórico anterior al versionado. Las nuevas aceptaciones se guardan en
    # UserLegalDocument; estos campos se conservan para no perder información.
    # La aceptación de términos y aviso de privacidad se guarda en UsuarioDocumentoLegal (con versión y fecha).
    # PROPUESTO (no está en el diccionario): confirmación de mayoría de edad al registrarse.
    confirmed_adult = models.BooleanField(default=False, db_column="mayor_edad", verbose_name="confirmó mayoría de edad")
    adult_confirmed_at = models.DateTimeField(null=True, blank=True, db_column="fecha_mayor_edad", verbose_name="fecha de confirmación de mayoría de edad")
    created_at = models.DateTimeField(auto_now_add=True, db_column="fecha_registro")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def clean(self):
        super().clean()
        self.email = self.__class__.objects.normalize_email(self.email)

    def save(self, *args, **kwargs):
        self.email = self.__class__.objects.normalize_email(self.email)
        # Minuta 23-oct-2026: nombre y apellidos se guardan siempre en MAYÚSCULAS.
        for campo in ("first_name", "last_name", "maternal_last_name"):
            setattr(self, campo, (getattr(self, campo) or "").strip().upper())
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.email

    class Meta(AbstractUser.Meta):
        db_table = "Usuario"
        constraints = [models.UniqueConstraint(Lower("email"), name="unique_user_email_ci")]


class Profile(models.Model):
    """Perfil."""

    id = models.BigAutoField(primary_key=True, db_column="id_perfil")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile", db_column="id_usuario", verbose_name="usuario")
    state = models.ForeignKey("catalogs.State", on_delete=models.PROTECT, related_name="profiles", null=True, blank=True, db_column="id_estado", verbose_name="estado")
    institution = models.ForeignKey("catalogs.Institution", on_delete=models.PROTECT, related_name="profiles", null=True, blank=True, db_column="id_institucion", verbose_name="institución")
    campus = models.ForeignKey("catalogs.Campus", on_delete=models.PROTECT, related_name="profiles", null=True, blank=True, db_column="id_campus", verbose_name="campus")
    academic_level = models.ForeignKey("catalogs.AcademicLevel", on_delete=models.PROTECT, related_name="profiles", null=True, blank=True, db_column="id_nivel", verbose_name="nivel académico")
    academic_status = models.ForeignKey("catalogs.AcademicStatus", on_delete=models.PROTECT, related_name="profiles", null=True, blank=True, db_column="id_estatus", verbose_name="estatus académico")
    # Antes era texto libre (dialing_code); ahora es llave foránea a Lada, como pide el diagrama.
    # La API sigue recibiendo y devolviendo los dígitos en "dialing_code" (ver ProfileSerializer).
    lada = models.ForeignKey("catalogs.DialingCode", on_delete=models.PROTECT, related_name="profiles", null=True, blank=True, db_column="id_lada", verbose_name="lada")
    profile_picture = models.ImageField(upload_to="profiles/", null=True, blank=True, db_column="foto_perfil", verbose_name="foto de perfil")
    mobile_phone = models.CharField(max_length=20, blank=True, db_column="telefono_movil", verbose_name="teléfono móvil")
    phone = models.CharField(max_length=20, blank=True, db_column="telefono_fijo", verbose_name="teléfono fijo")
    biography = models.TextField(blank=True, db_column="semblanza", verbose_name="semblanza")
    created_at = models.DateTimeField(auto_now_add=True, db_column="fecha_perfil")
    updated_at = models.DateTimeField(auto_now=True, db_column="fecha_actualizacion")
    is_complete = models.BooleanField(default=False, editable=False, db_column="perfil_completo", verbose_name="perfil completo")

    def calculate_is_complete(self):
        return bool(
            self.state_id
            and self.institution_id
            and self.campus_id
            and self.academic_level_id
            and self.academic_status_id
            and self.biography.strip()
        )

    def save(self, *args, **kwargs):
        old_name = ""
        if self.pk:
            old_name = (
                Profile.objects.filter(pk=self.pk)
                .values_list("profile_picture", flat=True)
                .first()
                or ""
            )
        storage = self.profile_picture.storage
        self.is_complete = self.calculate_is_complete()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"is_complete"}
        result = super().save(*args, **kwargs)
        new_name = self.profile_picture.name or ""
        if old_name and old_name != new_name:
            transaction.on_commit(lambda s=storage, name=old_name: _delete_profile_picture_file(s, name))
        return result

    def __str__(self):
        return f"Perfil de {self.user.email}"

    class Meta:
        db_table = "Perfil"
        verbose_name = "perfil"
        verbose_name_plural = "perfiles"


def _delete_profile_picture_file(storage, file_name):
    """Elimina físicamente la foto anterior del almacenamiento cuando ya ningún perfil la usa."""
    if not file_name or Profile.objects.filter(profile_picture=file_name).exists():
        return
    try:
        if storage.exists(file_name):
            storage.delete(file_name)
    except OSError:
        pass


@receiver(post_delete, sender=Profile)
def _cleanup_profile_picture_on_delete(sender, instance, **kwargs):
    file_name = instance.profile_picture.name or ""
    if file_name:
        storage = instance.profile_picture.storage
        transaction.on_commit(lambda s=storage, name=file_name: _delete_profile_picture_file(s, name))


class UserArea(models.Model):
    """UsuarioArea. Llave compuesta (id_usuario, id_area)."""

    pk = models.CompositePrimaryKey("user_id", "area_id")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_areas", db_column="id_usuario", verbose_name="usuario")
    area = models.ForeignKey("catalogs.Area", on_delete=models.PROTECT, related_name="user_areas", db_column="id_area", verbose_name="área")
    created_at = models.DateTimeField(auto_now_add=True, db_column="fecha_registro")

    def __str__(self):
        return f"{self.user.email} - {self.area.name}"

    class Meta:
        db_table = "UsuarioArea"
        verbose_name = "área de usuario"
        verbose_name_plural = "áreas de usuario"


class Role(models.Model):
    """Rol."""

    id = models.BigAutoField(primary_key=True, db_column="id_rol")
    name = models.CharField(max_length=100, unique=True, db_column="nombre_rol", verbose_name="nombre del rol")
    description = models.TextField(blank=True, db_column="descripcion_rol", verbose_name="descripción")
    is_active = models.BooleanField(default=True, db_column="activo", verbose_name="activo")

    def __str__(self):
        return self.name

    class Meta:
        db_table = "Rol"
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ["name"]


class Privilege(models.Model):
    """Privilegio."""

    id = models.BigAutoField(primary_key=True, db_column="id_privilegio")
    code = models.CharField(max_length=100, unique=True, db_column="clave_privilegio", verbose_name="clave del privilegio")
    name = models.CharField(max_length=150, db_column="nombre_privilegio", verbose_name="nombre del privilegio")
    description = models.TextField(blank=True, db_column="descripcion_privilegio", verbose_name="descripción")

    def __str__(self):
        return self.name

    class Meta:
        db_table = "Privilegio"
        verbose_name = "privilegio"
        verbose_name_plural = "privilegios"
        ordering = ["name"]


class UserRole(models.Model):
    """UsuarioRol. Llave compuesta (id_usuario, id_rol)."""

    pk = models.CompositePrimaryKey("user_id", "role_id")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_roles", db_column="id_usuario", verbose_name="usuario")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="user_roles", db_column="id_rol", verbose_name="rol")
    assigned_at = models.DateTimeField(auto_now_add=True, db_column="fecha_asignacion")

    def __str__(self):
        return f"{self.user.email} - {self.role.name}"

    class Meta:
        db_table = "UsuarioRol"
        verbose_name = "rol de usuario"
        verbose_name_plural = "roles de usuario"


class RolePrivilege(models.Model):
    """RolPrivilegio. Llave compuesta (id_rol, id_privilegio)."""

    pk = models.CompositePrimaryKey("role_id", "privilege_id")
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_privileges", db_column="id_rol", verbose_name="rol")
    privilege = models.ForeignKey(Privilege, on_delete=models.PROTECT, related_name="role_privileges", db_column="id_privilegio", verbose_name="privilegio")

    def __str__(self):
        return f"{self.role.name} - {self.privilege.name}"

    class Meta:
        db_table = "RolPrivilegio"
        verbose_name = "privilegio de rol"
        verbose_name_plural = "privilegios de rol"


class Menu(models.Model):
    """Menu (agregar al diagrama)."""

    id = models.BigAutoField(primary_key=True, db_column="id_menu")
    name = models.CharField(max_length=150, db_column="nombre_menu", verbose_name="nombre del menú")
    route = models.CharField(max_length=255, unique=True, db_column="ruta_menu", verbose_name="ruta")
    icon = models.CharField(max_length=100, blank=True, db_column="icono_menu", verbose_name="icono")
    order = models.PositiveIntegerField(default=0, db_column="orden_menu", verbose_name="orden")
    is_active = models.BooleanField(default=True, db_column="activo", verbose_name="activo")

    def __str__(self):
        return self.name

    class Meta:
        db_table = "Menu"
        verbose_name = "menú"
        verbose_name_plural = "menús"
        ordering = ["order", "id"]


class MenuPrivilege(models.Model):
    """MenuPrivilegio (agregar al diagrama). Llave compuesta (id_menu, id_privilegio)."""

    pk = models.CompositePrimaryKey("menu_id", "privilege_id")
    menu = models.ForeignKey(Menu, on_delete=models.CASCADE, related_name="menu_privileges", db_column="id_menu", verbose_name="menú")
    privilege = models.ForeignKey(Privilege, on_delete=models.PROTECT, related_name="menu_privileges", db_column="id_privilegio", verbose_name="privilegio")

    def __str__(self):
        return f"{self.menu.name} - {self.privilege.code}"

    class Meta:
        db_table = "MenuPrivilegio"
        verbose_name = "privilegio de menú"
        verbose_name_plural = "privilegios de menú"


class LegalDocument(models.Model):
    """DocumentoLegal (agregar al diagrama)."""

    class Type(models.TextChoices):
        TERMS = "TERMS", "Términos y condiciones"
        PRIVACY_NOTICE = "PRIVACY_NOTICE", "Aviso de privacidad"

    id = models.BigAutoField(primary_key=True, db_column="id_documento_legal")
    type = models.CharField(max_length=30, choices=Type.choices, db_column="tipo_documento_legal", verbose_name="tipo")
    version = models.CharField(max_length=50, db_column="version_documento_legal", verbose_name="versión")
    name = models.CharField(max_length=255, db_column="nombre_documento_legal", verbose_name="nombre del documento")
    file = models.FileField(upload_to="legal_documents/%Y/%m/", db_column="archivo_documento_legal", verbose_name="archivo")
    published_at = models.DateTimeField(default=timezone.now, db_column="fecha_publicacion", verbose_name="fecha de publicación")
    is_active = models.BooleanField(default=False, db_column="activo", verbose_name="activo")

    def clean(self):
        super().clean()
        if not self.pk or not self.user_acceptances.exists():
            return
        previous = type(self).objects.get(pk=self.pk)
        frozen_fields = ("type", "version", "name", "file", "published_at")
        if any(getattr(previous, field) != getattr(self, field) for field in frozen_fields) or not self.file._committed:
            raise ValidationError("Este documento ya tiene aceptaciones. Publica una versión nueva para cambiar su contenido.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_type_display()} — {self.version}"

    class Meta:
        db_table = "DocumentoLegal"
        verbose_name = "documento legal"
        verbose_name_plural = "documentos legales"
        ordering = ["type", "-published_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["type", "version"], name="unique_legal_document_version"),
            models.UniqueConstraint(fields=["type"], condition=models.Q(is_active=True), name="unique_active_legal_document_type"),
        ]


class UserLegalDocument(models.Model):
    """UsuarioDocumentoLegal (agregar al diagrama). Llave compuesta (id_usuario, id_documento_legal)."""

    pk = models.CompositePrimaryKey("user_id", "document_id")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="legal_acceptances", db_column="id_usuario", verbose_name="usuario")
    document = models.ForeignKey(LegalDocument, on_delete=models.PROTECT, related_name="user_acceptances", db_column="id_documento_legal", verbose_name="documento legal")
    accepted_at = models.DateTimeField(default=timezone.now, editable=False, db_column="fecha_aceptacion", verbose_name="fecha de aceptación")

    def clean(self):
        super().clean()
        # Con llave compuesta, self.pk nunca es vacío: se revisa si la fila ya existe.
        if not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            if any(getattr(previous, field) != getattr(self, field) for field in ("user_id", "document_id", "accepted_at")):
                raise ValidationError("Una aceptación registrada no se puede modificar.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email} — {self.document}"

    class Meta:
        db_table = "UsuarioDocumentoLegal"
        verbose_name = "aceptación de documento legal"
        verbose_name_plural = "aceptaciones de documentos legales"


class UserPrivilege(models.Model):
    """UsuarioPrivilegio (agregar al diagrama). Llave compuesta (id_usuario, id_privilegio)."""

    pk = models.CompositePrimaryKey("user_id", "privilege_id")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="user_privileges",
        db_column="id_usuario",
        verbose_name="usuario",
    )
    privilege = models.ForeignKey(
        Privilege,
        on_delete=models.CASCADE,
        related_name="user_privileges",
        db_column="id_privilegio",
        verbose_name="privilegio",
    )
    is_enabled = models.BooleanField(
        default=True,
        db_column="habilitado",
        verbose_name="habilitado para este usuario",
    )
    updated_at = models.DateTimeField(auto_now=True, db_column="fecha_actualizacion")

    def __str__(self):
        state = "Habilitado" if self.is_enabled else "Deshabilitado"
        return f"{self.user.email} - {self.privilege.code} ({state})"

    class Meta:
        db_table = "UsuarioPrivilegio"
        verbose_name = "privilegio personalizado de usuario"
        verbose_name_plural = "privilegios personalizados de usuario"


class SolicitudRol(models.Model):
    """SolicitudRol (agregar al diagrama): un usuario pide un rol y el coordinador lo acepta o lo rechaza."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        APROBADA = "aprobada", "Aprobada"
        RECHAZADA = "rechazada", "Rechazada"

    id = models.BigAutoField(primary_key=True, db_column="id_solicitud")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="solicitudes_rol", db_column="id_usuario", verbose_name="usuario")
    rol = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="solicitudes", db_column="id_rol", verbose_name="rol solicitado")
    motivo = models.TextField(blank=True, max_length=500, db_column="motivo_solicitud", verbose_name="motivo de la solicitud")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE, db_column="estatus_solicitud", verbose_name="estado")
    comentario_resolucion = models.TextField(blank=True, max_length=500, db_column="comentario_resolucion", verbose_name="comentario de la resolución")
    resuelta_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="solicitudes_rol_resueltas", db_column="id_usuario_resolvio", verbose_name="resuelta por")
    created_at = models.DateTimeField(auto_now_add=True, db_column="fecha_solicitud", verbose_name="fecha de solicitud")
    resuelta_at = models.DateTimeField(null=True, blank=True, db_column="fecha_resolucion", verbose_name="fecha de resolución")

    def __str__(self):
        return f"{self.usuario.email} → {self.rol.name} ({self.estado})"

    class Meta:
        db_table = "SolicitudRol"
        verbose_name = "solicitud de rol"
        verbose_name_plural = "solicitudes de rol"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["usuario", "rol"], condition=models.Q(estado="pendiente"), name="unica_solicitud_rol_pendiente"),
        ]
