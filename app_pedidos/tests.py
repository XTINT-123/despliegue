from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from app_catalogo.models import Categoria, Producto
from .models import Pedido


class PedidosTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="comprador", password="ClaveSegura2026!")
        self.categoria = Categoria.objects.create(nombre="Accesorios")
        self.producto = Producto.objects.create(
            nombre="Correa Resistente",
            categoria=self.categoria,
            precio=Decimal("30000.00"),
            stock=8,
            disponible=True,
        )

    def test_agregar_y_confirmar_pedido_descuenta_stock(self):
        self.client.force_login(self.usuario)

        resp_agregar = self.client.post(
            reverse("pedidos:agregar_al_carrito", args=[self.producto.id]),
            {"cantidad": "3"},
        )
        self.assertRedirects(resp_agregar, reverse("pedidos:ver_carrito"))

        resp_confirmar = self.client.post(
            reverse("pedidos:confirmar_pedido"),
            {
                "direccion_entrega": "Av 6N # 23-10, Granada, Cali",
                "metodo_pago": "CONTRAENTREGA",
                "notas": "Timbre azul",
            },
        )
        pedido = Pedido.objects.get(cliente=self.usuario)
        self.assertRedirects(resp_confirmar, reverse("pedidos:detalle_pedido", args=[pedido.id]))
        self.assertEqual(pedido.total, Decimal("90000.00"))

        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 5)
        self.assertEqual(self.client.session.get("carrito"), {})
