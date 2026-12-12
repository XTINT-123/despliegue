from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.lista_productos, name="lista_productos"),
    path("producto/<int:producto_id>/", views.detalle_producto, name="detalle_producto"),
    path("servicios/", views.lista_servicios, name="lista_servicios"),
    path("inicializar/", views.inicializar_catalogo, name="inicializar"),
]
