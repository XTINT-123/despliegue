from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from app_catalogo.models import Producto, Servicio


class Pedido(models.Model):
    ESTADOS = [
        ("PENDIENTE", "Pendiente"),
        ("PAGADO", "Pagado"),
        ("ENVIADO", "Enviado"),
        ("ENTREGADO", "Entregado"),
        ("CANCELADO", "Cancelado"),
    ]
    METODOS_PAGO = [
        ("CONTRAENTREGA", "Pago contra entrega"),
        ("TRANSFERENCIA", "Transferencia bancaria"),
    ]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pedidos",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="PENDIENTE")
    metodo_pago = models.CharField(max_length=15, choices=METODOS_PAGO, default="CONTRAENTREGA")
    direccion_entrega = models.CharField(max_length=200)
    notas = models.CharField(max_length=200, blank=True)
    total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"), message="El total no puede ser negativo.")],
    )

    class Meta:
        ordering = ["-creado_en"]

    def clean(self):
        super().clean()
        if self.total is not None and self.total < Decimal("0.00"):
            raise ValidationError({"total": "El total no puede ser negativo."})

    def __str__(self):
        return f"Pedido #{self.id} de {self.cliente.username}"


class DetallePedido(models.Model):
    TIPOS_ITEM = [
        ("PRODUCTO", "Producto"),
        ("SERVICIO", "Servicio"),
    ]

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="detalles")
    tipo_item = models.CharField(max_length=10, choices=TIPOS_ITEM, default="PRODUCTO")
    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    servicio = models.ForeignKey(
        Servicio,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    cita = models.ForeignKey(
        "app_agenda.Cita",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="detalles_pedido",
    )
    nombre_producto = models.CharField(max_length=120)
    precio_unitario = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.00"), message="El precio unitario no puede ser negativo.")
        ],
    )
    cantidad = models.PositiveIntegerField(
        validators=[MinValueValidator(1, message="La cantidad debe ser al menos 1.")]
    )

    class Meta:
        verbose_name = "detalle de pedido"
        verbose_name_plural = "detalles de pedido"

    def clean(self):
        super().clean()
        errores = {}
        if self.precio_unitario is not None and self.precio_unitario < Decimal("0.00"):
            errores["precio_unitario"] = "El precio unitario no puede ser negativo."
        if self.cantidad is not None and self.cantidad < 1:
            errores["cantidad"] = "La cantidad debe ser al menos 1."
        if not self.producto_id and not self.servicio_id:
            errores["__all__"] = "El detalle debe asociarse a un producto o a un servicio."
        if errores:
            raise ValidationError(errores)

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad

    def __str__(self):
        return f"{self.cantidad} x {self.nombre_producto}"
