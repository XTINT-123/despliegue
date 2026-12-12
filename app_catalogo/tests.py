from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Categoria, Producto, Servicio


class CatalogoTests(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre="Alimento")
        self.producto = Producto.objects.create(
            nombre="Concentrado Cachorro",
            categoria=self.categoria,
            precio=Decimal("85000.00"),
            stock=10,
            disponible=True,
        )
        self.servicio = Servicio.objects.create(
            nombre="Baño Express",
            tipo="PELUQUERIA",
            precio=Decimal("45000.00"),
            duracion_minutos=60,
            activo=True,
        )

    def test_filtro_y_busqueda_en_catalogo(self):
        respuesta = self.client.get(reverse("catalogo:lista_productos"), {"q": "Cachorro"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Concentrado Cachorro")

    def test_inicializar_bloqueado_para_usuario_normal(self):
        normal = User.objects.create_user(username="cliente_normal", password="ClaveSegura2026!")
        self.client.force_login(normal)
        respuesta = self.client.post(reverse("catalogo:inicializar"))
        self.assertRedirects(respuesta, reverse("inicio"))
