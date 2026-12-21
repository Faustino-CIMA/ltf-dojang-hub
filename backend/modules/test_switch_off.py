"""A switched-off club module shows the same state and reason on every desk."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import DeskGrant, User
from clubs.models import Club
from licenses.models import ModulePurchase
from members.models import AdminNotice
from modules.entitlements import set_club_assignment
from modules.models import ClubModuleAssignment, InstallEntitlement


class ModuleSwitchOffTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.owner = User.objects.create_user(
            username="switch-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
            first_name="Lea",
            last_name="Keller",
        )
        self.superuser = User.objects.create_superuser(
            username="switch-ops",
            password="pass12345",
            email="switch-ops@example.test",
        )
        self.club_admin = User.objects.create_user(
            username="switch-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.finance = User.objects.create_user(
            username="switch-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club = Club.objects.create(name="Switch Club", created_by=self.owner)
        self.other = Club.objects.create(name="Other Switch Club", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        InstallEntitlement.objects.update_or_create(
            module_id="competition",
            defaults={"active": True},
        )
        set_club_assignment(club=self.club, module_id="competition", enabled=True, user=self.owner)
        self.purchase = ModulePurchase.objects.create(
            club=self.club,
            description="Competition",
            module_ids=["competition"],
            price_snapshot=Decimal("40.00"),
            status=ModulePurchase.Status.ACTIVE,
            ends_at=self.today + timedelta(days=40),
            source=ModulePurchase.Source.LEGACY,
        )
        DeskGrant.objects.get_or_create(
            user=self.club_admin,
            desk=DeskGrant.Desk.LTF_ADMIN,
            level=DeskGrant.Level.FULL,
            source=DeskGrant.Source.LEGACY,
            defaults={"valid_from": self.today - timedelta(days=1)},
        )
        from members.test_verification import _open_grace

        _open_grace(self.owner, self.club_admin, self.finance, self.superuser)
        self.client = APIClient()

    def test_ops_switch_off_without_a_reason_is_refused(self):
        self.client.force_authenticate(user=self.superuser)
        response = self.client.put(
            "/api/ops/modules/assignments/",
            {"club_id": self.club.id, "module_id": "competition", "enabled": False},
            format="json",
            HTTP_X_DESK="ops",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertTrue(
            ClubModuleAssignment.objects.filter(club=self.club, module_id="competition", enabled=True).exists()
        )

    def test_ltf_admin_switch_off_without_a_reason_is_refused(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            f"/api/module-purchases/{self.purchase.id}/override/",
            {"action": "switch_off"},
            format="json",
            HTTP_X_DESK="ltf_admin",
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_switch_off_with_a_reason_is_the_same_on_every_desk(self):
        self.client.force_authenticate(user=self.superuser)
        saved = self.client.put(
            "/api/ops/modules/assignments/",
            {
                "club_id": self.club.id,
                "module_id": "competition",
                "enabled": False,
                "reason": "Closed for the season",
            },
            format="json",
            HTTP_X_DESK="ops",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        assignment = ClubModuleAssignment.objects.get(club=self.club, module_id="competition")
        self.assertFalse(assignment.enabled)
        self.assertEqual(assignment.disabled_reason, "Closed for the season")

        ops = self.client.get("/api/ops/modules/", HTTP_X_DESK="ops")
        row = next(
            item
            for item in ops.data["assignments"]
            if item["club_id"] == self.club.id and item["module_id"] == "competition"
        )
        self.assertTrue(row["switched_off"])
        self.assertEqual(row["switched_off_reason"], "Closed for the season")

        self.client.force_authenticate(user=self.owner)
        purchases = self.client.get(f"/api/module-purchases/?club={self.club.id}", HTTP_X_DESK="ltf_admin")
        self.assertEqual(purchases.status_code, 200, purchases.data)
        purchase = next(item for item in purchases.data if item["id"] == self.purchase.id)
        self.assertTrue(purchase["switched_off"])
        self.assertEqual(purchase["switched_off_reason"], "Closed for the season")

        self.client.force_authenticate(user=self.finance)
        monitor = self.client.get("/api/module-monitor/", HTTP_X_DESK="ltf_finance")
        self.assertEqual(monitor.status_code, 200, monitor.data)
        watched = next(item for item in monitor.data["rows"] if item["purchase_id"] == self.purchase.id)
        self.assertEqual(watched["status"], "switched_off")
        self.assertEqual(watched["switched_off_reason"], "Closed for the season")

        self.client.force_authenticate(user=self.club_admin)
        catalog = self.client.get(
            f"/api/clubs/{self.club.id}/module-order-catalog/",
            HTTP_X_DESK=f"club_admin:{self.club.id}",
        )
        self.assertEqual(catalog.status_code, 200, catalog.data)
        offer = next(item for item in catalog.data["offers"] if item.get("module_id") == "competition")
        self.assertEqual(offer["state"], "switched_off")
        self.assertEqual(offer["switched_off_reason"], "Closed for the season")

        quote = self.client.get(
            f"/api/clubs/{self.club.id}/module-fees/",
            HTTP_X_DESK=f"club_admin:{self.club.id}",
        )
        self.assertEqual(quote.status_code, 200, quote.data)
        fee = next(item for item in quote.data["modules"] if item["module_id"] == "competition")
        self.assertTrue(fee["switched_off"])
        self.assertEqual(fee["switched_off_reason"], "Closed for the season")
        self.assertNotIn("switched_off_by", fee)

        notices = self.client.get("/api/notices/", HTTP_X_DESK=f"club_admin:{self.club.id}")
        self.assertTrue(any(item["kind"] == "module_switched_off" for item in notices.data))
        self.client.force_authenticate(user=self.club_admin)
        ltf_notices = self.client.get("/api/notices/", HTTP_X_DESK="ltf_admin")
        self.assertFalse(any(item["kind"] == "module_switched_off" for item in ltf_notices.data))

        self.client.force_authenticate(user=self.superuser)
        again = self.client.put(
            "/api/ops/modules/assignments/",
            {"club_id": self.club.id, "module_id": "competition", "enabled": True},
            format="json",
            HTTP_X_DESK="ops",
        )
        self.assertEqual(again.status_code, 200, again.data)
        assignment.refresh_from_db()
        self.assertTrue(assignment.enabled)
        self.assertEqual(assignment.disabled_reason, "")
        self.assertFalse(
            AdminNotice.objects.filter(
                club=self.club,
                kind=AdminNotice.Kind.MODULE_SWITCHED_OFF,
                resolved_at__isnull=True,
            ).exists()
        )
