import os
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse


class HealthCheckTests(TestCase):
    def test_health_endpoint_is_public_and_confirma_acceso_a_base(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "revision": "unknown"})

    @patch.dict(os.environ, {"APP_RELEASE_COMMIT": "a" * 40})
    def test_health_endpoint_reports_application_revision(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["revision"], "a" * 40)
