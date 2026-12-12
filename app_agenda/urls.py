from django.urls import path

from . import views

app_name = "agenda"

urlpatterns = [
    path("agendar/<int:servicio_id>/", views.agendar, name="agendar"),
    path("mis-citas/", views.mis_citas, name="mis_citas"),
    path("cancelar/<int:cita_id>/", views.cancelar_cita, name="cancelar_cita"),
]
