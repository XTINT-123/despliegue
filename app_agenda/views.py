from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita

HORA_APERTURA = time(8, 0)
HORA_CIERRE = time(18, 0)
CUPO_MAXIMO_SIMULTANEO = 2


def _formatear_hora_ampm(valor_hora):
    """Formatea un objeto time en estilo 12 horas con 'a. m.' o 'p. m.'."""
    hora_12 = valor_hora.hour % 12
    if hora_12 == 0:
        hora_12 = 12
    sufijo = "a. m." if valor_hora.hour < 12 else "p. m."
    return f"{hora_12}:{valor_hora.minute:02d} {sufijo}"


def _parsear_fecha_hora(texto_fecha_hora):
    """Convierte 'YYYY-MM-DDTHH:MM' en un datetime consciente de la zona horaria."""
    if not texto_fecha_hora:
        return None
    for formato in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            naive_dt = datetime.strptime(texto_fecha_hora.strip(), formato)
            return timezone.make_aware(naive_dt, timezone.get_current_timezone())
        except ValueError:
            continue
    return None


def _validar_reglas_cita(usuario, mascota, servicio, fecha_hora_dt):
    errores = []
    ahora = timezone.localtime(timezone.now())
    cita_local = timezone.localtime(fecha_hora_dt)

    if mascota is None:
        errores.append("Debes seleccionar una de tus mascotas registradas.")
    elif mascota.propietario_id != usuario.id:
        errores.append("Solo puedes agendar citas para tus propias mascotas.")

    if cita_local <= ahora + timedelta(minutes=15):
        errores.append("La cita debe programarse en una fecha y hora futura (al menos 15 minutos adelante).")

    # Lunes=0 ... Sábado=5; Domingo=6 cerrado
    if cita_local.weekday() == 6:
        errores.append("No atendemos citas los domingos. Elige un día de lunes a sábado.")

    duracion_min = servicio.duracion_minutos or 60
    fin_cita = cita_local + timedelta(minutes=duracion_min)
    hora_inicio_cita = cita_local.time()
    hora_fin_cita = fin_cita.time()

    if hora_inicio_cita < HORA_APERTURA or fin_cita.date() != cita_local.date() or hora_fin_cita > HORA_CIERRE:
        apertura_txt = _formatear_hora_ampm(HORA_APERTURA)
        cierre_txt = _formatear_hora_ampm(HORA_CIERRE)
        errores.append(
            f"El horario de atención es de lunes a sábado entre las {apertura_txt} y las {cierre_txt}."
        )

    if errores:
        return errores

    # Verificar solapamiento de cupo para el mismo servicio
    citas_activas_servicio = Cita.objects.filter(
        servicio=servicio,
        estado__in=["SOLICITADA", "CONFIRMADA"],
    ).select_related("servicio")

    choques_servicio = 0
    for otra in citas_activas_servicio:
        otra_inicio = timezone.localtime(otra.fecha_hora)
        otra_dur = otra.servicio.duracion_minutos or 60
        otra_fin = otra_inicio + timedelta(minutes=otra_dur)
        if cita_local < otra_fin and fin_cita > otra_inicio:
            choques_servicio += 1

    if choques_servicio >= CUPO_MAXIMO_SIMULTANEO:
        hora_cita_txt = _formatear_hora_ampm(cita_local.time())
        errores.append(
            f"No hay cupo disponible para '{servicio.nombre}' el {cita_local:%d/%m/%Y} a las {hora_cita_txt}."
        )

    # Verificar que la misma mascota no tenga otra cita activa cruzada
    if mascota is not None:
        citas_mascota = Cita.objects.filter(
            mascota=mascota,
            estado__in=["SOLICITADA", "CONFIRMADA"],
        ).select_related("servicio")

        for otra in citas_mascota:
            otra_inicio = timezone.localtime(otra.fecha_hora)
            otra_dur = otra.servicio.duracion_minutos or 60
            otra_fin = otra_inicio + timedelta(minutes=otra_dur)
            if cita_local < otra_fin and fin_cita > otra_inicio:
                otra_hora_txt = _formatear_hora_ampm(otra_inicio.time())
                errores.append(
                    f"{mascota.nombre} ya tiene una cita programada en ese horario ({otra_hora_txt})."
                )
                break

    return errores


@login_required(login_url="usuarios:login")
def agendar(request, servicio_id):
    servicio = get_object_or_404(Servicio, pk=servicio_id, activo=True)
    mascotas = Mascota.objects.filter(propietario=request.user).order_by("nombre")

    if not mascotas.exists():
        messages.warning(request, "Primero registra al menos una mascota en tu perfil para agendar una cita.")
        return redirect("usuarios:nueva_mascota")

    mascota_id_str = ""
    fecha_hora_str = ""
    observaciones = ""
    errores = []

    if request.method == "POST":
        mascota_id_str = request.POST.get("mascota_id", "").strip()
        fecha_hora_str = request.POST.get("fecha_hora", "").strip()
        observaciones = request.POST.get("observaciones", "").strip()

        mascota = mascotas.filter(pk=int(mascota_id_str)).first() if mascota_id_str.isdigit() else None
        fecha_hora_dt = _parsear_fecha_hora(fecha_hora_str)

        if fecha_hora_dt is None:
            errores.append("Selecciona una fecha y hora válida para la cita.")
        else:
            errores = _validar_reglas_cita(request.user, mascota, servicio, fecha_hora_dt)

        if not errores and mascota is not None and fecha_hora_dt is not None:
            cita_creada = None
            with transaction.atomic():
                list(
                    Cita.objects.select_for_update().filter(
                        servicio=servicio,
                        estado__in=["SOLICITADA", "CONFIRMADA"],
                    )
                )
                errores = _validar_reglas_cita(request.user, mascota, servicio, fecha_hora_dt)
                if not errores:
                    cita_creada = Cita.objects.create(
                        cliente=request.user,
                        mascota=mascota,
                        servicio=servicio,
                        fecha_hora=fecha_hora_dt,
                        estado="SOLICITADA",
                        observaciones=observaciones,
                    )

            if not errores and cita_creada is not None:
                cita_local = timezone.localtime(fecha_hora_dt)
                hora_confirmada_txt = _formatear_hora_ampm(cita_local.time())
                precio_servicio = (
                    servicio.precio
                    if servicio.precio is not None and servicio.precio >= Decimal("0.00")
                    else Decimal("0.00")
                )

                servicios_carrito = request.session.get("servicios_carrito")
                if not isinstance(servicios_carrito, list):
                    servicios_carrito = []

                servicios_carrito = [
                    item for item in servicios_carrito if item.get("cita_id") != cita_creada.id
                ]
                servicios_carrito.append(
                    {
                        "cita_id": cita_creada.id,
                        "servicio_id": servicio.id,
                        "nombre": servicio.nombre,
                        "mascota": mascota.nombre,
                        "fecha_hora": f"{cita_local:%d/%m/%Y} {hora_confirmada_txt}",
                        "precio": str(precio_servicio),
                    }
                )
                request.session["servicios_carrito"] = servicios_carrito
                request.session.modified = True

                messages.success(
                    request,
                    f"Cita solicitada para {mascota.nombre} en '{servicio.nombre}' el {cita_local:%d/%m/%Y} a las {hora_confirmada_txt} y agregada al carrito.",
                )
                return redirect("agenda:mis_citas")

    return render(
        request,
        "agenda/agendar.html",
        {
            "servicio": servicio,
            "mascotas": mascotas,
            "mascota_id_seleccionada": mascota_id_str,
            "fecha_hora_valor": fecha_hora_str,
            "observaciones": observaciones,
            "errores": errores,
        },
    )


@login_required(login_url="usuarios:login")
def mis_citas(request):
    citas = Cita.objects.filter(cliente=request.user).select_related("mascota", "servicio")
    return render(request, "agenda/mis_citas.html", {"citas": citas})


@login_required(login_url="usuarios:login")
@require_POST
def cancelar_cita(request, cita_id):
    cita = get_object_or_404(Cita, pk=cita_id, cliente=request.user)
    if cita.estado == "REALIZADA":
        messages.warning(request, "No puedes cancelar una cita ya realizada.")
    elif cita.estado == "CANCELADA":
        messages.info(request, "Esa cita ya estaba cancelada.")
    else:
        cita.estado = "CANCELADA"
        cita.save(update_fields=["estado"])

        servicios_carrito = request.session.get("servicios_carrito")
        if isinstance(servicios_carrito, list):
            request.session["servicios_carrito"] = [
                item for item in servicios_carrito if item.get("cita_id") != cita.id
            ]
            request.session.modified = True

        messages.success(request, f"La cita de {cita.mascota.nombre} fue cancelada.")
    return redirect("agenda:mis_citas")
