from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Mascota, Perfil


class UsuariosTests(TestCase):
    def test_registro_crea_perfil_grupo_cliente_y_inicia_sesion(self):
        respuesta = self.client.post(
            reverse("usuarios:registro"),
            {
                "username": "cliente_cali",
                "first_name": "Laura",
                "last_name": "Mendoza",
                "email": "laura@ejemplo.com",
                "telefono": "3150001122",
                "direccion": "Cra 50 # 12-30",
                "barrio": "San Fernando",
                "password": "ClaveSegura2026!",
                "password2": "ClaveSegura2026!",
            },
        )
        self.assertRedirects(respuesta, reverse("inicio"))
        usuario = User.objects.get(username="cliente_cali")
        self.assertTrue(Perfil.objects.filter(usuario=usuario, barrio="San Fernando").exists())
        self.assertTrue(usuario.groups.filter(name="Cliente").exists())

    def test_perfil_requiere_sesion(self):
        respuesta = self.client.get(reverse("usuarios:perfil"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("usuarios:login"), respuesta["Location"])

    def test_registrar_mascota_asociada_al_usuario(self):
        usuario = User.objects.create_user(username="dueno", password="ClaveSegura2026!")
        self.client.force_login(usuario)

        respuesta = self.client.post(
            reverse("usuarios:nueva_mascota"),
            {
                "nombre": "Toby",
                "especie": "PERRO",
                "raza": "Criollo",
                "edad_anios": "3",
            },
        )
        self.assertRedirects(respuesta, reverse("usuarios:perfil"))
        self.assertTrue(Mascota.objects.filter(propietario=usuario, nombre="Toby").exists())
