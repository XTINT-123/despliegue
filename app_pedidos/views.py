from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_agenda.models import Cita
from app_catalogo.models import Producto, Servicio
from app_usuarios.decoradores import es_administrador, solo_administrador

from .models import DetallePedido, Pedido


def _precio_seguro(precio):
    if precio is None or precio < Decimal("0.00"):
        return Decimal("0.00")
    return precio


def _obtener_carrito(request):
    carrito = request.session.get("carrito")
    if not isinstance(carrito, dict):
        carrito = {}
        request.session["carrito"] = carrito
    return carrito


def _construir_items_carrito(carrito):
    items = []
    total = Decimal("0.00")
    ids_a_eliminar = []

    for prod_id_str, cantidad_raw in carrito.items():
        if not str(prod_id_str).isdigit():
            ids_a_eliminar.append(prod_id_str)
            continue

        producto = (
            Producto.objects.filter(pk=int(prod_id_str), disponible=True)
            .select_related("categoria")
            .first()
        )
        if producto is None:
            ids_a_eliminar.append(prod_id_str)
            continue

        try:
            cantidad = int(cantidad_raw)
        except (TypeError, ValueError):
            ids_a_eliminar.append(prod_id_str)
            continue

        if cantidad <= 0:
            ids_a_eliminar.append(prod_id_str)
            continue

        if producto.stock > 0 and cantidad > producto.stock:
            cantidad = producto.stock
            carrito[prod_id_str] = cantidad

        precio_unitario = _precio_seguro(producto.precio)
        subtotal = max(Decimal("0.00"), precio_unitario * cantidad)
        total += subtotal
        items.append(
            {
                "producto": producto,
                "cantidad": cantidad,
                "subtotal": subtotal,
            }
        )

    for prod_id_str in ids_a_eliminar:
        carrito.pop(prod_id_str, None)

    return items, max(Decimal("0.00"), total), bool(ids_a_eliminar)


def _construir_servicios_carrito(request):
    servicios_raw = request.session.get("servicios_carrito")
    if not isinstance(servicios_raw, list):
        return [], Decimal("0.00"), False

    servicios_validos = []
    total_servicios = Decimal("0.00")
    hubo_cambios = False

    for entrada in servicios_raw:
        if not isinstance(entrada, dict):
            hubo_cambios = True
            continue

        cita_id = entrada.get("cita_id")
        if not cita_id:
            hubo_cambios = True
            continue

        cita = (
            Cita.objects.filter(pk=cita_id, estado__in=["SOLICITADA", "CONFIRMADA"], pagada=False)
            .select_related("servicio", "mascota")
            .first()
        )
        if cita is None:
            hubo_cambios = True
            continue

        servicio_obj = Servicio.objects.filter(pk=cita.servicio_id).first()
        precio_base = (
            _precio_seguro(servicio_obj.precio)
            if servicio_obj is not None
            else Decimal("0.00")
        )
        if precio_base == Decimal("0.00") and "precio" in entrada:
            try:
                precio_sesion = Decimal(str(entrada.get("precio", "0.00")))
                precio_base = _precio_seguro(precio_sesion)
            except (InvalidOperation, TypeError, ValueError):
                precio_base = Decimal("0.00")

        total_servicios += precio_base
        servicios_validos.append(
            {
                "cita_id": cita.id,
                "servicio_id": cita.servicio_id,
                "nombre": entrada.get("nombre") or cita.servicio.nombre,
                "mascota": entrada.get("mascota") or cita.mascota.nombre,
                "fecha_hora": entrada.get("fecha_hora") or cita.fecha_hora.strftime("%d/%m/%Y %H:%M"),
                "precio": precio_base,
                "subtotal": precio_base,
            }
        )

    if hubo_cambios:
        request.session["servicios_carrito"] = [
            {
                "cita_id": s["cita_id"],
                "servicio_id": s["servicio_id"],
                "nombre": s["nombre"],
                "mascota": s["mascota"],
                "fecha_hora": s["fecha_hora"],
                "precio": str(s["precio"]),
            }
            for s in servicios_validos
        ]

    return servicios_validos, max(Decimal("0.00"), total_servicios), hubo_cambios


def ver_carrito(request):
    carrito = _obtener_carrito(request)
    items, total_productos, hubo_cambios_prod = _construir_items_carrito(carrito)
    servicios_carrito, total_servicios, hubo_cambios_serv = _construir_servicios_carrito(request)
    if hubo_cambios_prod or hubo_cambios_serv:
        request.session.modified = True

    total = max(Decimal("0.00"), total_productos + total_servicios)

    return render(
        request,
        "pedidos/carrito.html",
        {
            "items": items,
            "servicios_carrito": servicios_carrito,
            "total_productos": total_productos,
            "total_servicios": total_servicios,
            "total": total,
        },
    )


@require_POST
def agregar_al_carrito(request, producto_id):
    producto = get_object_or_404(Producto, pk=producto_id, disponible=True)

    if producto.stock <= 0:
        messages.warning(request, f"'{producto.nombre}' no tiene unidades disponibles en este momento.")
        return redirect("catalogo:detalle_producto", producto_id=producto.id)

    cantidad_raw = request.POST.get("cantidad", "1").strip()
    try:
        cantidad = int(cantidad_raw)
    except ValueError:
        cantidad = 1

    if cantidad < 1:
        messages.error(request, "La cantidad debe ser al menos 1.")
        return redirect("catalogo:detalle_producto", producto_id=producto.id)

    carrito = _obtener_carrito(request)
    clave = str(producto.id)
    cantidad_actual = int(carrito.get(clave, 0) or 0)
    nueva_cantidad = cantidad_actual + cantidad

    if nueva_cantidad > producto.stock:
        nueva_cantidad = producto.stock
        messages.warning(
            request,
            f"Solo hay {producto.stock} unidades de '{producto.nombre}'. Ajustamos la cantidad en tu carrito.",
        )
    else:
        messages.success(request, f"Agregaste '{producto.nombre}' al carrito.")

    carrito[clave] = nueva_cantidad
    request.session.modified = True
    return redirect("pedidos:ver_carrito")


@require_POST
def actualizar_carrito(request, producto_id):
    producto = get_object_or_404(Producto, pk=producto_id)
    carrito = _obtener_carrito(request)
    clave = str(producto.id)

    if clave not in carrito:
        return redirect("pedidos:ver_carrito")

    cantidad_raw = request.POST.get("cantidad", "1").strip()
    try:
        cantidad = int(cantidad_raw)
    except ValueError:
        messages.error(request, "Cantidad no válida.")
        return redirect("pedidos:ver_carrito")

    if cantidad <= 0:
        carrito.pop(clave, None)
        request.session.modified = True
        messages.info(request, f"Quitaste '{producto.nombre}' del carrito.")
        return redirect("pedidos:ver_carrito")

    if not producto.disponible or producto.stock <= 0:
        carrito.pop(clave, None)
        request.session.modified = True
        messages.warning(request, f"'{producto.nombre}' ya no está disponible y fue retirado del carrito.")
        return redirect("pedidos:ver_carrito")

    if cantidad > producto.stock:
        cantidad = producto.stock
        messages.warning(
            request,
            f"Cantidad ajustada al stock máximo disponible ({producto.stock}) de '{producto.nombre}'.",
        )
    else:
        messages.success(request, f"Cantidad actualizada para '{producto.nombre}'.")

    carrito[clave] = cantidad
    request.session.modified = True
    return redirect("pedidos:ver_carrito")


@require_POST
def quitar_del_carrito(request, producto_id):
    carrito = _obtener_carrito(request)
    clave = str(producto_id)
    if clave in carrito:
        carrito.pop(clave, None)
        request.session.modified = True
        messages.info(request, "Producto eliminado del carrito.")
    return redirect("pedidos:ver_carrito")


@require_POST
def vaciar_carrito(request):
    request.session["carrito"] = {}
    request.session["servicios_carrito"] = []
    request.session.modified = True
    messages.info(request, "El carrito quedó vacío.")
    return redirect("pedidos:ver_carrito")


@login_required(login_url="usuarios:login")
def confirmar_pedido(request):
    carrito = _obtener_carrito(request)
    items, total_productos, hubo_cambios_prod = _construir_items_carrito(carrito)
    servicios_carrito, total_servicios, hubo_cambios_serv = _construir_servicios_carrito(request)
    if hubo_cambios_prod or hubo_cambios_serv:
        request.session.modified = True

    total = max(Decimal("0.00"), total_productos + total_servicios)

    if not items and not servicios_carrito:
        messages.warning(request, "Tu carrito está vacío. Agrega productos o agenda un servicio antes de confirmar.")
        return redirect("catalogo:lista_productos")

    perfil_dir = ""
    if hasattr(request.user, "perfil") and request.user.perfil.direccion:
        barrio_txt = f" ({request.user.perfil.barrio})" if request.user.perfil.barrio else ""
        perfil_dir = f"{request.user.perfil.direccion}{barrio_txt}".strip()

    direccion = perfil_dir
    metodo_pago = "CONTRAENTREGA"
    notas = ""
    errores = []

    if request.method == "POST":
        direccion = request.POST.get("direccion_entrega", "").strip()
        metodo_pago = request.POST.get("metodo_pago", "CONTRAENTREGA").strip().upper()
        notas = request.POST.get("notas", "").strip()
        metodos_validos = {codigo for codigo, _ in Pedido.METODOS_PAGO}

        if not direccion:
            errores.append("La dirección de entrega en Cali es obligatoria.")
        if metodo_pago not in metodos_validos:
            metodo_pago = "CONTRAENTREGA"
            errores.append("Selecciona un método de pago válido.")

        if not errores:
            try:
                with transaction.atomic():
                    total_confirmado = Decimal("0.00")
                    lineas_preparadas = []
                    servicios_confirmados = []

                    for item in items:
                        prod_bloqueado = Producto.objects.select_for_update().get(pk=item["producto"].pk)
                        if not prod_bloqueado.disponible or prod_bloqueado.stock < item["cantidad"]:
                            raise ValueError(
                                f"Stock insuficiente para '{prod_bloqueado.nombre}' (disponibles: {prod_bloqueado.stock})."
                            )
                        if prod_bloqueado.precio is None or prod_bloqueado.precio < Decimal("0.00"):
                            raise ValueError(
                                f"El producto '{prod_bloqueado.nombre}' tiene un precio no válido."
                            )
                        total_confirmado += prod_bloqueado.precio * item["cantidad"]
                        lineas_preparadas.append((prod_bloqueado, item["cantidad"]))

                    for serv_item in servicios_carrito:
                        cita_activa = (
                            Cita.objects.select_for_update()
                            .filter(
                                pk=serv_item["cita_id"],
                                estado__in=["SOLICITADA", "CONFIRMADA"],
                                pagada=False,
                            )
                            .select_related("servicio", "mascota")
                            .first()
                        )
                        if cita_activa is None:
                            raise ValueError(
                                f"La cita para '{serv_item['nombre']}' ya no está activa o ya fue pagada."
                            )
                        precio_serv = _precio_seguro(cita_activa.servicio.precio)
                        total_confirmado += precio_serv
                        servicios_confirmados.append(
                            {
                                "cita": cita_activa,
                                "servicio": cita_activa.servicio,
                                "nombre": serv_item["nombre"],
                                "mascota": serv_item["mascota"],
                                "fecha_hora": serv_item["fecha_hora"],
                                "precio": precio_serv,
                            }
                        )

                    pedido = Pedido.objects.create(
                        cliente=request.user,
                        estado="PENDIENTE",
                        metodo_pago=metodo_pago,
                        direccion_entrega=direccion,
                        notas=notas,
                        total=max(Decimal("0.00"), total_confirmado),
                    )

                    for prod_bloqueado, cantidad in lineas_preparadas:
                        DetallePedido.objects.create(
                            pedido=pedido,
                            tipo_item="PRODUCTO",
                            producto=prod_bloqueado,
                            servicio=None,
                            cita=None,
                            nombre_producto=prod_bloqueado.nombre,
                            precio_unitario=prod_bloqueado.precio,
                            cantidad=cantidad,
                        )
                        prod_bloqueado.stock -= cantidad
                        prod_bloqueado.save(update_fields=["stock"])

                    for serv_conf in servicios_confirmados:
                        cita_obj = serv_conf["cita"]
                        DetallePedido.objects.create(
                            pedido=pedido,
                            tipo_item="SERVICIO",
                            producto=None,
                            servicio=serv_conf["servicio"],
                            cita=cita_obj,
                            nombre_producto=serv_conf["nombre"][:120],
                            precio_unitario=serv_conf["precio"],
                            cantidad=1,
                        )
                        cita_obj.pagada = True
                        cita_obj.save(update_fields=["pagada"])

                    request.session["carrito"] = {}
                    request.session["servicios_carrito"] = []
                    request.session.modified = True

                messages.success(request, f"¡Pedido #{pedido.id} confirmado! El inventario y tus servicios quedaron registrados.")
                return redirect("pedidos:detalle_pedido", pedido_id=pedido.id)

            except ValueError as exc:
                errores.append(str(exc))

    return render(
        request,
        "pedidos/confirmar_pedido.html",
        {
            "items": items,
            "servicios_carrito": servicios_carrito,
            "total_productos": total_productos,
            "total_servicios": total_servicios,
            "total": total,
            "direccion_entrega": direccion,
            "metodo_pago": metodo_pago,
            "notas": notas,
            "metodos_pago": Pedido.METODOS_PAGO,
            "errores": errores,
        },
    )


@login_required(login_url="usuarios:login")
def mis_pedidos(request):
    pedidos_qs = list(
        Pedido.objects.filter(cliente=request.user)
        .order_by("creado_en", "pk")
        .prefetch_related("detalles")
    )
    total_pedidos = len(pedidos_qs)
    for idx, pedido_obj in enumerate(pedidos_qs, start=1):
        pedido_obj.numero_cliente = idx
        pedido_obj.es_primer_pedido = idx == 1
    pedidos = list(reversed(pedidos_qs))
    return render(
        request,
        "pedidos/mis_pedidos.html",
        {
            "pedidos": pedidos,
            "total_pedidos": total_pedidos,
        },
    )


@login_required(login_url="usuarios:login")
def detalle_pedido(request, pedido_id):
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related("detalles__cita__mascota", "detalles__cita__servicio", "detalles__servicio"),
        pk=pedido_id,
    )
    if pedido.cliente != request.user and not es_administrador(request.user):
        raise Http404("Pedido no encontrado.")

    numero_pedido_cliente = Pedido.objects.filter(
        cliente=pedido.cliente,
        pk__lte=pedido.pk,
    ).count()

    return render(
        request,
        "pedidos/detalle_pedido.html",
        {
            "pedido": pedido,
            "numero_pedido_cliente": numero_pedido_cliente,
        },
    )


@solo_administrador
def panel_operacion(request):
    if request.method == "POST":
        accion = request.POST.get("accion", "").strip()

        if accion == "estado_pedido":
            pedido_id = request.POST.get("pedido_id", "").strip()
            nuevo_estado = request.POST.get("estado", "").strip().upper()
            estados_validos = {codigo for codigo, _ in Pedido.ESTADOS}
            if pedido_id.isdigit() and nuevo_estado in estados_validos:
                pedido = get_object_or_404(Pedido, pk=int(pedido_id))
                pedido.estado = nuevo_estado
                pedido.save(update_fields=["estado"])
                messages.success(request, f"Pedido #{pedido.id} actualizado a {pedido.get_estado_display()}.")

        elif accion == "estado_cita":
            cita_id = request.POST.get("cita_id", "").strip()
            nuevo_estado = request.POST.get("estado", "").strip().upper()
            estados_validos = {codigo for codigo, _ in Cita.ESTADOS}
            if cita_id.isdigit() and nuevo_estado in estados_validos:
                cita = get_object_or_404(Cita, pk=int(cita_id))
                cita.estado = nuevo_estado
                cita.save(update_fields=["estado"])
                messages.success(request, f"Cita #{cita.id} actualizada a {cita.get_estado_display()}.")

        elif accion == "ajustar_stock":
            producto_id = request.POST.get("producto_id", "").strip()
            nuevo_stock_raw = request.POST.get("stock", "").strip()
            if producto_id.isdigit() and nuevo_stock_raw.isdigit():
                prod = get_object_or_404(Producto, pk=int(producto_id))
                prod.stock = int(nuevo_stock_raw)
                prod.save(update_fields=["stock"])
                messages.success(request, f"Inventario de '{prod.nombre}' actualizado a {prod.stock} unidades.")
            else:
                messages.error(request, "Ingresa un número entero válido (0 o mayor) para el stock.")

        return redirect("pedidos:panel_operacion")

    productos_bajo_stock = Producto.objects.filter(stock__lte=5).select_related("categoria").order_by("stock", "nombre")
    pedidos_recientes = Pedido.objects.select_related("cliente")[:15]
    citas_recientes = Cita.objects.select_related("cliente", "mascota", "servicio")[:15]

    return render(
        request,
        "pedidos/panel_operacion.html",
        {
            "productos_bajo_stock": productos_bajo_stock,
            "pedidos_recientes": pedidos_recientes,
            "citas_recientes": citas_recientes,
            "estados_pedido": Pedido.ESTADOS,
            "estados_cita": Cita.ESTADOS,
        },
    )
