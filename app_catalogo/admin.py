from decimal import Decimal

from django import forms
from django.contrib import admin
from django.utils.html import format_html

from .models import Categoria, Producto, Servicio


class PrecioNoNegativoForm(forms.ModelForm):
    def clean_precio(self):
        precio = self.cleaned_data.get("precio")
        if precio is not None and precio < Decimal("0.00"):
            raise forms.ValidationError("El precio no puede ser negativo.")
        return precio


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    form = PrecioNoNegativoForm
    list_display = ("nombre", "categoria", "precio", "stock", "alerta_stock", "disponible")
    list_filter = ("categoria", "disponible")
    search_fields = ("nombre", "descripcion")
    list_editable = ("precio", "stock", "disponible")

    @admin.display(description="Inventario")
    def alerta_stock(self, obj):
        if obj.stock == 0:
            return format_html('<span style="color:#b91c1c;font-weight:700;">Agotado</span>')
        if obj.stock <= 5:
            return format_html('<span style="color:#b45309;font-weight:700;">Bajo ({})</span>', obj.stock)
        return format_html('<span style="color:#15803d;font-weight:600;">OK ({})</span>', obj.stock)


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    form = PrecioNoNegativoForm
    list_display = ("nombre", "tipo", "precio", "duracion_minutos", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("nombre", "descripcion")
    list_editable = ("precio", "activo")
