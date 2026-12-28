from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import ConceptoCuota, Congreso, Cuota

User = get_user_model()


class ConceptoCuotaAdministracionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(email="admin-conceptos@x.com", password="x12345678")
        cls.usuario = User.objects.create_user(email="usuario-conceptos@x.com", password="x12345678")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_modificar_nombre_de_concepto(self):
        concepto = ConceptoCuota.objects.create(nombre="Cuota anterior")
        response = self.client.patch(
            f"/api/conceptos-cuota/{concepto.pk}/",
            {"nombre": "Cuota actualizada"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        concepto.refresh_from_db()
        self.assertEqual(concepto.nombre, "Cuota actualizada")

    def test_rechaza_nombre_duplicado_sin_distinguir_mayusculas(self):
        concepto = ConceptoCuota.objects.create(nombre="General")
        ConceptoCuota.objects.create(nombre="Estudiante")
        response = self.client.patch(
            f"/api/conceptos-cuota/{concepto.pk}/",
            {"nombre": "ESTUDIANTE"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_eliminar_concepto_sin_cuotas_asociadas(self):
        concepto = ConceptoCuota.objects.create(nombre="Concepto temporal")
        response = self.client.delete(f"/api/conceptos-cuota/{concepto.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ConceptoCuota.objects.filter(pk=concepto.pk).exists())

    def test_no_elimina_concepto_que_tiene_cuotas_asociadas(self):
        concepto = ConceptoCuota.objects.create(nombre="Cuota histórica")
        congreso = Congreso.objects.create(
            nombre_congreso="CONING",
            edicion_congreso=91,
            modalidad_congreso="Presencial",
            correo_congreso="coning@x.com",
            contrasena_aplicacion="x",
            contacto_correo="contacto@x.com",
            contacto_telefono="5512345678",
        )
        Cuota.objects.create(congreso=congreso, concepto=concepto, monto="500.00")

        response = self.client.delete(f"/api/conceptos-cuota/{concepto.pk}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(ConceptoCuota.objects.filter(pk=concepto.pk).exists())
        self.assertEqual(response.json()["usos"], 1)

    def test_requiere_permiso_de_administracion(self):
        concepto = ConceptoCuota.objects.create(nombre="Solo administrador")
        self.client.force_authenticate(self.usuario)
        response = self.client.patch(
            f"/api/conceptos-cuota/{concepto.pk}/",
            {"nombre": "Intento no autorizado"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
