from django.contrib import admin
from .models import Mascota, Perfil


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "telefono", "barrio", "direccion")
    search_fields = ("usuario__username", "usuario__email", "barrio", "telefono")
    list_filter = ("barrio",)


@admin.register(Mascota)
class MascotaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "especie", "raza", "edad_anios", "propietario")
    search_fields = ("nombre", "raza", "propietario__username")
    list_filter = ("especie",)
