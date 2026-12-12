def resumen_carrito(request):
    carrito = request.session.get("carrito", {})
    total_items = 0
    for cantidad in carrito.values():
        try:
            total_items += max(0, int(cantidad))
        except (TypeError, ValueError):
            continue
    return {"total_items_carrito": total_items}
