from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounts.models import User
from allauth.account.models import EmailAddress

from .health import collect_health
from .i18n import flatten_messages, unflatten_messages
from .models import AuthEvent, OpsAuditLog, SecurityAlert, TranslationOverride


class OpsAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.member = User.objects.create_user(
            username="clubmember",
            email="member@example.com",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        EmailAddress.objects.create(
            user=self.member, email=self.member.email, verified=True, primary=True
        )
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin",
            email="ltf@example.com",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        EmailAddress.objects.create(
            user=self.ltf_admin, email=self.ltf_admin.email, verified=True, primary=True
        )
        self.superuser = User.objects.create_superuser(
            username="opsroot",
            email="ops@example.com",
            password="pass12345",
        )

    def _login(self, username, password="pass12345"):
        return self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )

    def test_superuser_can_login_without_verified_email(self):
        response = self._login("opsroot")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["user"]["is_superuser"])
        self.assertTrue(
            AuthEvent.objects.filter(
                event_type=AuthEvent.EventType.LOGIN_SUCCESS, username_attempted="opsroot"
            ).exists()
        )

    def test_me_includes_is_superuser(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_superuser"])

    def test_failed_login_writes_event(self):
        response = self._login("clubmember", password="wrong-password")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(
            AuthEvent.objects.filter(
                event_type=AuthEvent.EventType.LOGIN_FAILURE, username_attempted="clubmember"
            ).exists()
        )

    @override_settings(OPS_LOCKOUT_FAILURES=3, OPS_LOCKOUT_WINDOW_MINUTES=15)
    def test_lockout_after_repeated_failures(self):
        for _ in range(3):
            self._login("clubmember", password="wrong-password")
        self.assertTrue(
            SecurityAlert.objects.filter(code="brute_force_username", status=SecurityAlert.Status.OPEN).exists()
        )
        locked = self._login("clubmember", password="pass12345")
        self.assertEqual(locked.status_code, 400)
        self.assertTrue(
            AuthEvent.objects.filter(event_type=AuthEvent.EventType.LOCKOUT).exists()
        )

    def test_ltf_admin_cannot_access_ops(self):
        token = Token.objects.create(user=self.ltf_admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get("/api/ops/overview/")
        self.assertEqual(response.status_code, 403)

    def test_superuser_can_access_ops(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get("/api/ops/overview/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("health", response.data)
        self.assertNotIn("docker", response.data["health"]["checks"])

    def test_logout_deletes_token_and_records_event(self):
        login = self._login("opsroot")
        token_key = login.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token_key}")
        response = self.client.post("/api/auth/logout/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Token.objects.filter(key=token_key).exists())
        self.assertTrue(
            AuthEvent.objects.filter(
                event_type=AuthEvent.EventType.LOGOUT, username_attempted="opsroot"
            ).exists()
        )

    def test_cannot_revoke_last_superuser(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post(
            f"/api/ops/users/{self.superuser.id}/",
            {"action": "revoke_superuser"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_superuser)

    def test_unknown_query_404(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post("/api/ops/queries/not-a-query/run/", {"params": {}}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_catalog_query_runs_and_audits(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post(
            "/api/ops/queries/accounts_hygiene/run/",
            {"params": {}},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("columns", response.data)
        self.assertTrue(OpsAuditLog.objects.filter(action="query_run", target_id="accounts_hygiene").exists())

    def test_translation_page_returns_full_namespace_in_source_order(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get("/api/ops/translations/?namespace=Auth")
        self.assertEqual(response.status_code, 200)
        keys = [row["key"] for row in response.data["results"]]
        self.assertIn("Auth.loginTitle", keys)
        self.assertLess(keys.index("Auth.loginTitle"), keys.index("Auth.loginSubtitle"))
        self.assertTrue(all(row["namespace"] == "Auth" for row in response.data["results"]))
        self.assertGreaterEqual(response.data["count"], 10)

    def test_translation_meta_lists_the_shipped_languages(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get("/api/ops/translations/meta/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["locales"], ["en", "fr", "de", "lb"])
        auth = self.client.get("/api/ops/translations/?namespace=Auth")
        self.assertEqual(auth.status_code, 200)
        row = next(item for item in auth.data["results"] if item["key"] == "Auth.loginTitle")
        self.assertEqual(row["fr"], "Connexion")
        self.assertEqual(row["de"], "Anmelden")
        self.assertTrue(row["lb"])

    def test_public_french_catalog_is_french(self):
        from django.core.cache import cache

        cache.delete("ops:i18n:fr")
        response = self.client.get("/api/i18n/fr/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data.get("Auth", {}).get("loginTitle"), "Connexion")
        tagged = self.client.get("/api/i18n/fr-LU/")
        self.assertEqual(tagged.status_code, 200)
        self.assertEqual(tagged.data.get("Auth", {}).get("loginTitle"), "Connexion")

    def test_translation_meta_lists_pages(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get("/api/ops/translations/meta/")
        self.assertEqual(response.status_code, 200)
        ids = [page["id"] for page in response.data["pages"]]
        self.assertIn("ClubAdmin", ids)
        self.assertIn("Auth", ids)

    def test_translation_batch_save(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post(
            "/api/ops/translations/batch/",
            {
                "namespace": "Auth",
                "changes": [
                    {"locale": "lb", "key": "Auth.loginTitle", "value": "Aloggen (ops)"},
                    {"locale": "en", "key": "Auth.loginSubtitle", "value": "Ops subtitle"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["saved"], 2)
        export = self.client.get("/api/ops/translations/export/lb/")
        self.assertIn("Aloggen (ops)", export.content.decode("utf-8"))

    def test_translation_override_export(self):
        token = Token.objects.create(user=self.superuser)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        TranslationOverride.objects.create(locale="lb", key="Auth.loginTitle", value="OPS LOGIN")
        response = self.client.get("/api/ops/translations/export/lb/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("OPS LOGIN", response.content.decode("utf-8"))

    def test_public_i18n_allows_anonymous(self):
        from django.core.cache import cache

        TranslationOverride.objects.create(locale="en", key="Auth.loginTitle", value="Ops Sign in")
        cache.delete("ops:i18n:en")
        response = self.client.get("/api/i18n/en/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data.get("Auth", {}).get("loginTitle"), "Ops Sign in")

    def test_a_hundred_catalog_reads_still_leave_sign_in_available(self):
        from django.core.cache import cache

        cache.delete("throttle_anon_127.0.0.1")
        for _ in range(100):
            catalog = self.client.get("/api/i18n/en/")
            self.assertEqual(catalog.status_code, 200)
        login = self.client.post(
            "/api/auth/login/",
            {"username": "nobody", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(login.status_code, 400)


class HealthSummaryTests(TestCase):
    @patch("ops.health.probe_postgres", return_value={"ok": True, "detail": "connected"})
    @patch("ops.health.probe_redis", return_value={"ok": True, "detail": "reachable"})
    @patch("ops.health.probe_celery", return_value={"ok": True, "detail": "workers responded"})
    @patch("ops.health.probe_removal", return_value={"ok": True, "detail": "worker is taking removal jobs"})
    @patch("ops.health.probe_smtp", return_value={"ok": True, "detail": "open"})
    @patch("ops.health.probe_media", return_value={"ok": True, "detail": "writable"})
    @patch("ops.health.probe_migrations", return_value={"ok": True, "detail": "up to date"})
    @patch("ops.health.probe_env_keys", return_value={"ok": True, "detail": "presence only"})
    def test_overall_health_does_not_depend_on_docker(self, *_mocks):
        health = collect_health()
        self.assertNotIn("docker", health["checks"])
        self.assertEqual(
            set(health["checks"]),
            {"postgres", "redis", "celery", "removal", "smtp", "media", "migrations", "env_keys", "clock"},
        )
        self.assertTrue(health["ok"])
        self.assertRegex(health["checks"]["clock"]["detail"], r" UTC$")

    def test_removal_card_uses_a_short_broker_check_and_fake_last_success(self):
        from django.core.cache import cache

        cache.set(
            "removal:last_success",
            {"finished_at": "2026-11-17T09:00:00+00:00", "duration_ms": 12400},
            timeout=60,
        )
        with patch("ops.health._removal_queue_length", return_value=2), patch(
            "ops.health._removal_worker_online", return_value=True
        ):
            from ops.health import probe_removal

            card = probe_removal()
        self.assertTrue(card["ok"])
        self.assertEqual(card["queue_length"], 2)
        self.assertEqual(card["memory_limit"], "5g")
        self.assertEqual(card["last_success_at"], "2026-11-17T09:00:00+00:00")
        self.assertEqual(card["last_duration_ms"], 12400)
        with patch("ops.health._removal_queue_length", return_value=0), patch(
            "ops.health._removal_worker_online", return_value=False
        ):
            from ops.health import probe_removal

            down = probe_removal()
        self.assertFalse(down["ok"])


class I18nHelperTests(TestCase):
    def test_flatten_roundtrip(self):
        nested = {"Auth": {"loginTitle": "Sign in"}, "Home": {"title": "LTF"}}
        flat = flatten_messages(nested)
        self.assertEqual(flat["Auth.loginTitle"], "Sign in")
        self.assertEqual(unflatten_messages(flat)["Home"]["title"], "LTF")
