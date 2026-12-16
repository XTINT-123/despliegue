from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .decoradores import asignar_grupo_cliente
from .models import Mascota, Perfil

CAMPOS_REGISTRO = ("username", "first_name", "last_name", "email", "telefono", "direccion", "barrio")
ESPECIES_VALIDAS = {codigo for codigo, _ in Mascota.ESPECIES}


def _validar_datos_contacto(datos, errores):
    """Valida que apellido, teléfono, dirección y barrio no estén vacíos ni sean solo espacios."""
    if not datos.get("last_name"):
        errores.append("El apellido es obligatorio.")

    telefono = datos.get("telefono", "")
    digitos_tel = "".join(ch for ch in telefono if ch.isdigit())
    if not telefono:
        errores.append("El teléfono es obligatorio.")
    elif len(digitos_tel) < 7:
        errores.append("Ingresa un número de teléfono válido (al menos 7 dígitos).")

    if not datos.get("direccion"):
        errores.append("La dirección en Cali es obligatoria.")

    if not datos.get("barrio"):
        errores.append("El barrio es obligatorio.")


def validar_registro(datos, email2, password, password2):
    """Devuelve una lista con los mensajes de error (vacía si todo está bien)."""
    errores = []

    if not datos["username"]:
        errores.append("El nombre de usuario es obligatorio.")
    elif " " in datos["username"]:
        errores.append("El nombre de usuario no debe contener espacios.")
    elif len(datos["username"]) > 150:
        errores.append("El nombre de usuario no puede superar los 150 caracteres.")
    elif User.objects.filter(username__iexact=datos["username"]).exists():
        errores.append("Ese nombre de usuario ya está en uso.")

    if not datos["first_name"]:
        errores.append("El nombre es obligatorio.")

    correo = datos["email"]
    if "@" not in correo or "." not in correo.split("@")[-1]:
        errores.append("El correo electrónico no es válido.")
    elif correo.lower() != email2.lower():
        errores.append("Los correos electrónicos no coinciden.")
    elif User.objects.filter(email__iexact=correo).exists():
        errores.append("Ese correo electrónico ya está registrado.")

    _validar_datos_contacto(datos, errores)

    if not password or not password.strip():
        errores.append("Debe ingresar una contraseña válida (no solo espacios).")
    elif password != password2:
        errores.append("Las contraseñas no coinciden.")
    else:
        try:
            validate_password(password)
        except ValidationError as exc:
            errores.extend(exc.messages)

    return errores


def registro_view(request):
    datos = {campo: "" for campo in CAMPOS_REGISTRO}
    email2 = ""
    errores = []

    if request.method == "POST":
        for campo in CAMPOS_REGISTRO:
            datos[campo] = request.POST.get(campo, "").strip()
        email2 = request.POST.get("email2", "").strip()
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        errores = validar_registro(datos, email2, password, password2)
        if not errores:
            usuario = User.objects.create_user(
                username=datos["username"],
                first_name=datos["first_name"],
                last_name=datos["last_name"],
                email=datos["email"],
                password=password,
            )
            Perfil.objects.create(
                usuario=usuario,
                telefono=datos["telefono"],
                direccion=datos["direccion"],
                barrio=datos["barrio"],
            )
            asignar_grupo_cliente(usuario)
            login(request, usuario)
            messages.success(request, f"¡Bienvenido a Patitas del Valle, {usuario.first_name}!")
            return redirect("inicio")

    return render(
        request,
        "usuarios/registro.html",
        {"datos": datos, "email2": email2, "errores": errores},
    )


def login_view(request):
    username = ""
    errores = []

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        usuario = authenticate(request, username=username, password=password)
        if usuario is not None:
            login(request, usuario)
            messages.success(request, f"Sesión iniciada como {usuario.username}.")
            siguiente = request.POST.get("next") or request.GET.get("next") or ""
            if siguiente and url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
                return redirect(siguiente)
            return redirect("inicio")
        errores.append("Usuario o contraseña incorrectos.")

    return render(request, "usuarios/login.html", {"username": username, "errores": errores})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "Has cerrado sesión.")
    return redirect("inicio")


@login_required(login_url="usuarios:login")
def perfil_view(request):
    perfil, _ = Perfil.objects.get_or_create(usuario=request.user)
    errores = []

    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        email = request.POST.get("email", "").strip()
        telefono = request.POST.get("telefono", "").strip()
        direccion = request.POST.get("direccion", "").strip()
        barrio = request.POST.get("barrio", "").strip()

        if not first_name:
            errores.append("El nombre es obligatorio.")
        if not email or "@" not in email or "." not in email.split("@")[-1]:
            errores.append("El correo electrónico no es válido.")
        elif User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            errores.append("Ese correo electrónico ya está en uso por otra cuenta.")

        _validar_datos_contacto(
            {
                "last_name": last_name,
                "telefono": telefono,
                "direccion": direccion,
                "barrio": barrio,
            },
            errores,
        )

        if not errores:
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = email
            request.user.save()

            perfil.telefono = telefono
            perfil.direccion = direccion
            perfil.barrio = barrio
            perfil.save()

            messages.success(request, "Tu perfil fue actualizado correctamente.")
            return redirect("usuarios:perfil")

    mascotas = request.user.mascotas.all().order_by("nombre")
    return render(
        request,
        "usuarios/perfil.html",
        {
            "perfil": perfil,
            "mascotas": mascotas,
            "errores": errores,
        },
    )


@login_required(login_url="usuarios:login")
def nueva_mascota_view(request):
    errores = []
    datos = {
        "nombre": "",
        "especie": "PERRO",
        "raza": "",
        "edad_anios": "1",
    }

    if request.method == "POST":
        datos["nombre"] = request.POST.get("nombre", "").strip()
        datos["especie"] = request.POST.get("especie", "PERRO").strip().upper()
        datos["raza"] = request.POST.get("raza", "").strip()
        edad_raw = request.POST.get("edad_anios", "1").strip()

        if not datos["nombre"]:
            errores.append("El nombre de la mascota es obligatorio.")
        if datos["especie"] not in ESPECIES_VALIDAS:
            errores.append("Selecciona una especie válida.")

        try:
            edad = int(edad_raw)
            if edad < 0 or edad > 35:
                errores.append("La edad debe estar entre 0 y 35 años.")
        except ValueError:
            edad = 1
            errores.append("La edad debe ser un número entero.")

        if not errores:
            Mascota.objects.create(
                propietario=request.user,
                nombre=datos["nombre"],
                especie=datos["especie"],
                raza=datos["raza"],
                edad_anios=edad,
            )
            messages.success(request, f"¡{datos['nombre']} fue registrada en tu perfil!")
            return redirect("usuarios:perfil")

    return render(
        request,
        "usuarios/nueva_mascota.html",
        {
            "datos": datos,
            "especies": Mascota.ESPECIES,
            "errores": errores,
        },
    )


def recuperar_contrasena_view(request):
    datos = {
        "username": "",
        "email": "",
    }
    errores = []

    if request.method == "POST":
        datos["username"] = request.POST.get("username", "").strip()
        datos["email"] = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        if not datos["username"]:
            errores.append("Ingresa tu nombre de usuario.")
        if not datos["email"]:
            errores.append("Ingresa tu correo electrónico registrado.")

        usuario = None
        if not errores:
            usuario = (
                User.objects.filter(
                    username__iexact=datos["username"],
                    email__iexact=datos["email"],
                ).first()
            )
            if usuario is None:
                errores.append("No encontramos una cuenta que coincida con ese usuario y correo.")

        if not password or not password.strip():
            errores.append("Debes ingresar una contraseña válida (no solo espacios).")
        elif password != password2:
            errores.append("Las contraseñas no coinciden.")
        elif usuario is not None:
            try:
                validate_password(password, user=usuario)
            except ValidationError as exc:
                errores.extend(exc.messages)

        if not errores and usuario is not None:
            usuario.set_password(password)
            usuario.save()
            messages.success(
                request,
                "¡Contraseña actualizada! Ya puedes iniciar sesión con tu nueva clave.",
            )
            return redirect("usuarios:login")

    return render(
        request,
        "usuarios/recuperar_contrasena.html",
        {
            "datos": datos,
            "errores": errores,
        },
    )



def recuperar_usuario_view(request):
    email = ""
    errores = []

    if request.method == "POST":
        email = request.POST.get("email", "").strip()

        if not email:
            errores.append("Ingresa tu correo electrónico registrado.")
        else:
            usuario = User.objects.filter(email__iexact=email).first()
            if usuario is None:
                errores.append("No encontramos una cuenta registrada con ese correo electrónico.")
            else:
                messages.info(
                    request,
                    f"Tu nombre de usuario registrado es: {usuario.username}",
                )
                return redirect("usuarios:login")

    return render(
        request,
        "usuarios/recuperar_usuario.html",
        {
            "email": email,
            "errores": errores,
        },
    )
