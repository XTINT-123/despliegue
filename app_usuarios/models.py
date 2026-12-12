from django.conf import settings
from django.db import models


class Perfil(models.Model):
    """Datos adicionales del cliente. Se une 1 a 1 con el usuario de Django."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )
    telefono = models.CharField(max_length=15, blank=True, verbose_name="Teléfono")
    direccion = models.CharField(max_length=200, blank=True, verbose_name="Dirección")
    barrio = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return f"Perfil de {self.usuario.username}"


class Mascota(models.Model):
    ESPECIES = [
        ("PERRO", "Perro"),
        ("GATO", "Gato"),
        ("OTRA", "Otra"),
    ]

    propietario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mascotas",
    )
    nombre = models.CharField(max_length=60)
    especie = models.CharField(max_length=5, choices=ESPECIES, default="PERRO")
    raza = models.CharField(max_length=60, blank=True)
    edad_anios = models.PositiveSmallIntegerField(default=1, verbose_name="Edad (años)")

    def __str__(self):
        return f"{self.nombre} ({self.get_especie_display()})"
