from functools import wraps
from django.contrib import messages
from django.contrib.auth.models import Group
from django.shortcuts import redirect


def es_administrador(user):
    return bool(
        user.is_authenticated
        and (user.is_superuser or user.is_staff or user.groups.filter(name="Administrador").exists())
    )


def solo_administrador(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, "Debes iniciar sesión para continuar.")
            return redirect("usuarios:login")
        if not es_administrador(request.user):
            messages.error(request, "No tienes permisos de administrador para esta sección.")
            return redirect("inicio")
        return vista(request, *args, **kwargs)

    return envoltura


def asignar_grupo_cliente(usuario):
    grupo_cliente, _ = Group.objects.get_or_create(name="Cliente")
    usuario.groups.add(grupo_cliente)
