from decimal import Decimal
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_usuarios.decoradores import solo_administrador
from .models import Categoria, Producto, Servicio


def lista_productos(request):
    consulta = request.GET.get("q", "").strip()
    categoria_id = request.GET.get("categoria", "").strip()

    productos = Producto.objects.filter(disponible=True).select_related("categoria")
    categorias = Categoria.objects.all()

    if consulta:
        productos = productos.filter(
            Q(nombre__icontains=consulta)
            | Q(descripcion__icontains=consulta)
            | Q(categoria__nombre__icontains=consulta)
        )

    if categoria_id.isdigit():
        productos = productos.filter(categoria_id=int(categoria_id))

    return render(
        request,
        "catalogo/lista_productos.html",
        {
            "productos": productos,
            "categorias": categorias,
            "consulta": consulta,
            "categoria_seleccionada": categoria_id,
        },
    )


def detalle_producto(request, producto_id):
    producto = get_object_or_404(Producto, pk=producto_id, disponible=True)
    relacionados = (
        Producto.objects.filter(disponible=True, categoria=producto.categoria)
        .exclude(pk=producto.pk)[:3]
    )
    return render(
        request,
        "catalogo/detalle_producto.html",
        {
            "producto": producto,
            "relacionados": relacionados,
        },
    )


def lista_servicios(request):
    tipo = request.GET.get("tipo", "").strip().upper()
    tipos_validos = {codigo for codigo, _ in Servicio.TIPOS}

    servicios = Servicio.objects.filter(activo=True)
    if tipo in tipos_validos:
        servicios = servicios.filter(tipo=tipo)

    return render(
        request,
        "catalogo/lista_servicios.html",
        {
            "servicios": servicios,
            "tipos": Servicio.TIPOS,
            "tipo_seleccionado": tipo if tipo in tipos_validos else "",
        },
    )


@solo_administrador
@require_POST
def inicializar_catalogo(request):
    categorias_base = [
        ("Alimento", "Concentrados, snacks y nutrición diaria para perros y gatos."),
        ("Accesorios", "Correas, collares, camas, platos y juguetes resistentes."),
        ("Higiene y Salud", "Shampoos, cepillos, antipulgas y cuidado veterinario."),
    ]
    creadas_cat = {}
    for nombre, desc in categorias_base:
        cat, _ = Categoria.objects.get_or_create(nombre=nombre, defaults={"descripcion": desc})
        creadas_cat[nombre] = cat

    productos_base = [
        {
            "nombre": "Concentrado Adulto Cordero 15 kg",
            "categoria": creadas_cat["Alimento"],
            "precio": Decimal("148000.00"),
            "stock": 20,
            "descripcion": "Nutrición balanceada para perros adultos en clima cálido.",
        },
        {
            "nombre": "Snack Natural de Pollo Deshidratado",
            "categoria": creadas_cat["Alimento"],
            "precio": Decimal("24000.00"),
            "stock": 35,
            "descripcion": "Premio sin conservantes artificiales para entrenamiento.",
        },
        {
            "nombre": "Pechera Acolchada Reflectiva",
            "categoria": creadas_cat["Accesorios"],
            "precio": Decimal("52000.00"),
            "stock": 14,
            "descripcion": "Ajuste ergonómico cómodo para paseos diarios en Cali.",
        },
        {
            "nombre": "Shampoo Neutro Avena y Manzanilla",
            "categoria": creadas_cat["Higiene y Salud"],
            "precio": Decimal("31000.00"),
            "stock": 18,
            "descripcion": "Limpieza suave para piel sensible de perros y gatos.",
        },
    ]

    for item in productos_base:
        Producto.objects.get_or_create(
            nombre=item["nombre"],
            defaults={
                "categoria": item["categoria"],
                "precio": item["precio"],
                "stock": item["stock"],
                "descripcion": item["descripcion"],
                "disponible": True,
            },
        )

    servicios_base = [
        {
            "nombre": "Baño y Peluquería Completa",
            "tipo": "PELUQUERIA",
            "precio": Decimal("58000.00"),
            "duracion_minutos": 90,
            "descripcion": "Baño medicado o aromático, secado, cepillado, corte de uñas y limpieza de oídos.",
        },
        {
            "nombre": "Consulta Veterinaria General",
            "tipo": "VETERINARIA",
            "precio": Decimal("75000.00"),
            "duracion_minutos": 40,
            "descripcion": "Revisión clínica, plan vacunal y orientación nutricional.",
        },
        {
            "nombre": "Paseo Guiado en Parque de Cali",
            "tipo": "PASEO",
            "precio": Decimal("32000.00"),
            "duracion_minutos": 60,
            "descripcion": "Paseo supervisado con hidratación y juego seguro.",
        },
    ]

    for srv in servicios_base:
        Servicio.objects.get_or_create(
            nombre=srv["nombre"],
            defaults={
                "tipo": srv["tipo"],
                "precio": srv["precio"],
                "duracion_minutos": srv["duracion_minutos"],
                "descripcion": srv["descripcion"],
                "activo": True,
            },
        )

    messages.success(request, "Datos iniciales de catálogo y servicios cargados correctamente.")
    return redirect("catalogo:lista_productos")
