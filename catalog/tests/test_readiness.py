from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse


class ReadinessTests(TestCase):
    def test_readiness_checks_database_and_returns_ok(self):
        response = self.client.get(reverse('catalog:readiness'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertIn('no-store', response.headers['Cache-Control'])

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_readiness_is_exempt_from_https_redirect(self):
        response = self.client.get(reverse('catalog:readiness'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    @patch('catalog.views.connection.cursor', side_effect=DatabaseError('test outage'))
    def test_database_failure_returns_503(self, mocked_cursor):
        response = self.client.get(reverse('catalog:readiness'))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'unavailable'})
        self.assertIn('no-store', response.headers['Cache-Control'])

    def test_readiness_rejects_post(self):
        response = self.client.post(reverse('catalog:readiness'))
        self.assertEqual(response.status_code, 405)
        self.assertIn('no-store', response.headers['Cache-Control'])
