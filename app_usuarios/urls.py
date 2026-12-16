from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("registro/", views.registro_view, name="registro"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("perfil/", views.perfil_view, name="perfil"),
    path("mascotas/nueva/", views.nueva_mascota_view, name="nueva_mascota"),
    path("recuperar-contrasena/", views.recuperar_contrasena_view, name="password_reset"),
    path("recuperar-usuario/", views.recuperar_usuario_view, name="recuperar_usuario"),
]
