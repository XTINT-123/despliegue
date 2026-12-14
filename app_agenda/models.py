from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota


class Cita(models.Model):
    ESTADOS = [
        ("SOLICITADA", "Solicitada"),
        ("CONFIRMADA", "Confirmada"),
        ("REALIZADA", "Realizada"),
        ("CANCELADA", "Cancelada"),
    ]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="citas",
    )
    mascota = models.ForeignKey(Mascota, on_delete=models.CASCADE)
    servicio = models.ForeignKey(Servicio, on_delete=models.PROTECT)
    fecha_hora = models.DateTimeField(verbose_name="Fecha y hora")
    estado = models.CharField(max_length=10, choices=ESTADOS, default="SOLICITADA")
    pagada = models.BooleanField(default=False)
    observaciones = models.CharField(max_length=200, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_hora"]

    def clean(self):
        super().clean()
        errores = {}
        if self.mascota_id and self.cliente_id:
            dueno_mascota = getattr(self.mascota, "cliente_id", None) or getattr(
                self.mascota, "usuario_id", None
            )
            if dueno_mascota is not None and dueno_mascota != self.cliente_id:
                errores["mascota"] = "La mascota seleccionada no pertenece al cliente indicado."
        if self.servicio_id and self.servicio and not self.servicio.activo and self.estado in {
            "SOLICITADA",
            "CONFIRMADA",
        }:
            errores["servicio"] = "El servicio seleccionado no está activo."
        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return f"{self.servicio.nombre} - {self.mascota.nombre} - {self.fecha_hora:%d/%m/%Y %H:%M}"
