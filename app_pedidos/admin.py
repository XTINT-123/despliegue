from django.contrib import admin
from .models import DetallePedido, Pedido



class DetallePedidoInline(admin.TabularInline):
    model = DetallePedido
    extra = 0
    readonly_fields = ("producto", "nombre_producto", "precio_unitario", "cantidad", "subtotal")
    can_delete = False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente", "creado_en", "estado", "metodo_pago", "total")
    list_filter = ("estado", "metodo_pago", "creado_en")
    search_fields = ("id", "cliente__username", "cliente__email", "direccion_entrega")
    list_editable = ("estado",)
    readonly_fields = ("cliente", "creado_en", "total")
    inlines = [DetallePedidoInline]
