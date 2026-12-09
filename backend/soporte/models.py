"""Modelos de soporte / tickets (borrador local, Diccionario CONING).

Las tablas y columnas siguen el diagrama "BASE DE DATOS CONING" (db_table / db_column),
con la ortografía corregida («ticket» en lugar de «tiket»).
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class CategoriaTicket(models.Model):
    """CategoriaTicket."""

    id = models.BigAutoField(primary_key=True, db_column="id_categoria")
    nombre = models.CharField(max_length=100, unique=True, db_column="nombre_categoria", verbose_name="categoría")
    descripcion = models.CharField(max_length=255, blank=True, db_column="descripcion_categoria", verbose_name="descripción")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "CategoriaTicket"
        verbose_name = "categoría de ticket"
        verbose_name_plural = "categorías de ticket"
        ordering = ["nombre"]


class Ticket(models.Model):
    """Ticket: tipo de solicitud de soporte, por categoría."""

    id = models.BigAutoField(primary_key=True, db_column="id_ticket")
    nombre = models.CharField(max_length=100, db_column="nombre_ticket", verbose_name="nombre del ticket")
    descripcion = models.CharField(max_length=255, blank=True, db_column="descripcion_ticket", verbose_name="descripción")
    categoria = models.ForeignKey(CategoriaTicket, on_delete=models.PROTECT, related_name="tickets", db_column="id_categoria", verbose_name="categoría")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "Ticket"
        verbose_name = "ticket"
        verbose_name_plural = "tickets"
        ordering = ["nombre"]


class TicketUsuario(models.Model):
    """TicketUsuario: tickets que levanta un usuario. Llave compuesta (id_ticket, id_usuario)."""

    pk = models.CompositePrimaryKey("ticket_id", "usuario_id")
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="tickets_usuario", db_column="id_ticket", verbose_name="ticket")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tickets", db_column="id_usuario", verbose_name="usuario")
    descripcion = models.CharField(max_length=255, db_column="descripcion", verbose_name="descripción del problema")
    fecha_expedicion = models.DateTimeField(default=timezone.now, db_column="fecha_expedicion", verbose_name="fecha de expedición")
    fecha_cierre = models.DateTimeField(null=True, blank=True, db_column="fecha_cierre", verbose_name="fecha de cierre")
    estatus = models.CharField(max_length=20, db_column="estatus", verbose_name="estatus")
    respuesta = models.TextField(null=True, blank=True, db_column="respuesta", verbose_name="respuesta")

    def __str__(self):
        return f"{self.ticket} - {self.usuario}"

    class Meta:
        db_table = "TicketUsuario"
        verbose_name = "ticket de usuario"
        verbose_name_plural = "tickets de usuario"
        ordering = ["-fecha_expedicion"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(fecha_cierre__isnull=True) | models.Q(fecha_cierre__gte=models.F("fecha_expedicion")),
                name="check_fechas_ticket",
            ),
        ]
