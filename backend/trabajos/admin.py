from django.apps import apps
from django.contrib import admin
from django.db import models

for modelo in apps.get_app_config("trabajos").get_models():
    # El admin de Django no soporta modelos con llave primaria compuesta.
    if not isinstance(modelo._meta.pk, models.CompositePrimaryKey):
        admin.site.register(modelo)
