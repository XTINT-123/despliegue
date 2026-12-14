def resumen_carrito(request):
    carrito = request.session.get("carrito", {})
    total_items = 0
    if isinstance(carrito, dict):
        for cantidad in carrito.values():
            try:
                total_items += max(0, int(cantidad))
            except (TypeError, ValueError):
                continue

    servicios_carrito = request.session.get("servicios_carrito", [])
    if isinstance(servicios_carrito, list):
        total_items += len([item for item in servicios_carrito if isinstance(item, dict)])

    return {"total_items_carrito": total_items}
