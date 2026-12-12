from datetime import datetime, timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota
from .models import Cita


class AgendaTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="agenda_user", password="ClaveSegura2026!")
        self.mascota = Mascota.objects.create(
            propietario=self.usuario,
            nombre="Luna",
            especie="GATO",
            edad_anios=2,
        )
        self.servicio = Servicio.objects.create(
            nombre="Consulta Felina",
            tipo="VETERINARIA",
            precio=Decimal("70000.00"),
            duracion_minutos=45,
            activo=True,
        )

    def _proximo_dia_habil_a_las_10(self):
        tz = timezone.get_current_timezone()
        base = timezone.localtime(timezone.now(), tz) + timedelta(days=1)
        # Avanzar si cae domingo (weekday == 6)
        while base.weekday() == 6:
            base += timedelta(days=1)
        objetivo = datetime(base.year, base.month, base.day, 10, 0)
        return timezone.make_aware(objetivo, tz)

    def test_agendar_cita_valida_y_rechazar_domingo(self):
        self.client.force_login(self.usuario)
        fecha_valida = self._proximo_dia_habil_a_las_10()

        respuesta = self.client.post(
            reverse("agenda:agendar", args=[self.servicio.id]),
            {
                "mascota_id": str(self.mascota.id),
                "fecha_hora": fecha_valida.strftime("%Y-%m-%dT%H:%M"),
                "observaciones": "Chequeo anual",
            },
        )
        self.assertRedirects(respuesta, reverse("agenda:mis_citas"))
        self.assertTrue(Cita.objects.filter(cliente=self.usuario, mascota=self.mascota).exists())

        # Buscar próximo domingo
        tz = timezone.get_current_timezone()
        domingo = timezone.localtime(timezone.now(), tz) + timedelta(days=1)
        while domingo.weekday() != 6:
            domingo += timedelta(days=1)
        domingo_dt = timezone.make_aware(datetime(domingo.year, domingo.month, domingo.day, 10, 0), tz)

        resp_domingo = self.client.post(
            reverse("agenda:agendar", args=[self.servicio.id]),
            {
                "mascota_id": str(self.mascota.id),
                "fecha_hora": domingo_dt.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        self.assertEqual(resp_domingo.status_code, 200)
        self.assertContains(resp_domingo, "domingos")
