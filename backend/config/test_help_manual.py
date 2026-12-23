from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from config.help_manual import MANUAL_FILES


class HelpManualDownloadTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="manual-reader", password="pass12345")

    def test_anonymous_download_is_rejected(self):
        response = self.client.get("/api/help/manual/?lang=en")
        self.assertIn(response.status_code, (401, 403))

    def test_signed_in_user_can_download_each_language(self):
        self.client.force_authenticate(user=self.user)
        for lang, filename in MANUAL_FILES.items():
            response = self.client.get(f"/api/help/manual/?lang={lang}")
            self.assertEqual(response.status_code, 200, lang)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertIn("attachment", response["Content-Disposition"])
            self.assertIn(filename, response["Content-Disposition"])
            self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))

    def test_unsupported_language_is_rejected(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get("/api/help/manual/?lang=es")
        self.assertEqual(response.status_code, 400)

    def test_missing_manual_returns_not_found(self):
        from unittest.mock import patch

        self.client.force_authenticate(user=self.user)
        with patch("config.help_manual.manual_path", return_value=None):
            response = self.client.get("/api/help/manual/?lang=en")
        self.assertEqual(response.status_code, 404)
