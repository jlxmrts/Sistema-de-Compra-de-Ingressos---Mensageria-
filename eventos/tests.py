from django.test import TestCase
from django.urls import reverse


class SistemaIngressosTests(TestCase):

    def test_pagina_inicial_abre(self):
        response = self.client.get(reverse("listar_eventos"))

        self.assertEqual(response.status_code, 200)

    def test_pagina_de_compra_abre(self):
        response = self.client.get(reverse("comprar_ingresso"))

        self.assertEqual(response.status_code, 200)

    def test_dashboard_exige_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 302)

    def test_pagina_inicial_usa_template(self):
        response = self.client.get(reverse("listar_eventos"))

        self.assertTemplateUsed(
            response,
            "eventos/listar_eventos.html"
        )