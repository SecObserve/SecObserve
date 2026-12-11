from datetime import date
from unittest.mock import patch

from django.utils import timezone

from application.access_control.models import (
    API_Token_Multiple,
    Authorization_Group,
    Authorization_Group_Member,
    Instance_Permission,
    JWT_Secret,
    User,
)
from application.access_control.services.oidc_authentication import OIDCAuthentication
from application.access_control.services.user_api_token import (
    create_user_api_token,
    revoke_user_api_token,
)
from application.audit_trail.models import Instance_Audit_Event, Product_Audit_Event
from application.authorization.services.roles_permissions import (
    Instance_Areas,
    Instance_Roles,
    Roles,
)
from application.commons.models import Settings
from application.core.models import Product
from application.core.services.product_api_token import (
    create_product_api_token,
    revoke_product_api_token,
)
from application.licenses.models import (
    License,
    License_Group,
    License_Policy,
    License_Policy_Item,
    License_Policy_Member,
)
from application.vex.models import VEX_Counter, VEX_Document
from unittests.base_test_case import BaseTestCase


class TestInstanceAuditTrailSignals(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.user = User.objects.create(username="audit_user", first_name="Audit", last_name="User")
        patcher = patch("application.audit_trail.services.audit_trail.get_current_user", return_value=self.user)
        patcher.start()
        self.addCleanup(patcher.stop)
        Instance_Audit_Event.objects.all().delete()

    def _events(self) -> list[tuple]:
        return list(
            Instance_Audit_Event.objects.order_by("id").values_list("object_type", "object_name", "action", "changes")
        )

    def test_user(self) -> None:
        user = User.objects.create(username="new_user", email="new@example.com")
        user.set_password("password")
        user.setting_theme = "dark"
        user.last_login = timezone.now()
        user.save()
        # Preferences only, no event
        user.setting_list_size = "small"
        user.notification_slack_active = True
        user.notification_slack_webhook = "https://hooks.slack.com/secret"
        user.save()
        user.is_superuser = True
        user.save()
        user.delete()

        self.assertEqual(
            [
                (
                    "User",
                    "new_user",
                    "Created",
                    {
                        "username": {"new": "new_user"},
                        "email": {"new": "new@example.com"},
                        "full_name": {"new": "new_user"},
                    },
                ),
                ("User", "new_user", "Changed", {"password": {"old": "***", "new": "***"}}),
                ("User", "new_user", "Changed", {"is_superuser": {"old": False, "new": True}}),
                ("User", "new_user", "Deleted", None),
            ],
            self._events(),
        )
        event = Instance_Audit_Event.objects.first()
        self.assertEqual(self.user, event.user)
        self.assertEqual("Audit User", event.user_full_name)

    def test_password_rehash_not_recorded(self) -> None:
        user = User.objects.create(username="rehash_user")
        Instance_Audit_Event.objects.all().delete()

        # Like Django's check_password() when it rehashes an outdated hash
        user.set_password("password")
        user.save(update_fields=["password"])

        self.assertEqual([], self._events())

    def test_user_deletion_records_only_user(self) -> None:
        user = User.objects.create(username="deleted_user")
        group = Authorization_Group.objects.create(name="group")
        Authorization_Group_Member.objects.create(authorization_group=group, user=user)
        create_user_api_token(user, "token", date(2030, 1, 1))
        Instance_Audit_Event.objects.all().delete()

        user.delete()

        self.assertEqual([("User", "deleted_user", "Deleted", None)], self._events())

    def test_user_api_token(self) -> None:
        create_user_api_token(self.user, "token", date(2030, 1, 1))
        revoke_user_api_token(self.user, "token")

        self.assertEqual(
            [
                (
                    "API token",
                    "audit_user / token",
                    "Created",
                    {
                        "name": {"new": "token"},
                        "api_token_hash": {"new": "***"},
                        "api_token_digest": {"new": "***"},
                        "expiration_date": {"new": date(2030, 1, 1).isoformat()},
                    },
                ),
                ("API token", "audit_user / token", "Deleted", None),
            ],
            self._events(),
        )

    def test_product_api_token_in_product_trail(self) -> None:
        product = Product.objects.create(name="product")
        create_product_api_token(product, Roles.Upload, "token", None)
        revoke_product_api_token(product, API_Token_Multiple.objects.get(name="token"))

        self.assertEqual([], self._events())
        self.assertEqual(
            [("token", "Created"), ("token", "Deleted")],
            list(
                Product_Audit_Event.objects.filter(product_id=product.pk, object_type="API token")
                .order_by("id")
                .values_list("object_name", "action")
            ),
        )

    @patch.dict("os.environ", {"OIDC_GROUPS": "groups"})
    def test_oidc_group_synchronization_records_only_real_changes(self) -> None:
        old_group = Authorization_Group.objects.create(name="old_group", oidc_group="old")
        Authorization_Group.objects.create(name="other_group", oidc_group="other")
        Authorization_Group.objects.create(name="new_group", oidc_group="new")
        old_group.users.add(self.user)
        Instance_Audit_Event.objects.all().delete()

        OIDCAuthentication()._synchronize_groups(self.user, {"groups": ["new"]})

        self.assertEqual(
            [
                ("Authorization group", "old_group", "Changed", {"users": {"removed": ["audit_user"]}}),
                ("Authorization group", "new_group", "Changed", {"users": {"added": ["audit_user"]}}),
            ],
            self._events(),
        )

    def test_authorization_group(self) -> None:
        group = Authorization_Group.objects.create(name="group")
        member = Authorization_Group_Member.objects.create(authorization_group=group, user=self.user)
        member.is_manager = True
        member.save()
        # Used by the OIDC synchronization
        group.users.remove(self.user)
        self.user.authorization_groups.add(group)
        Instance_Audit_Event.objects.filter(action="Created").delete()

        group.delete()

        self.assertEqual(
            [
                (
                    "Authorization group member",
                    "group / audit_user",
                    "Changed",
                    {"is_manager": {"old": False, "new": True}},
                ),
                ("Authorization group", "group", "Changed", {"users": {"removed": ["audit_user"]}}),
                ("Authorization group", "group", "Changed", {"users": {"added": ["audit_user"]}}),
                ("Authorization group", "group", "Deleted", None),
            ],
            self._events(),
        )

    def test_instance_permission(self) -> None:
        group = Authorization_Group.objects.create(name="group")
        Instance_Audit_Event.objects.all().delete()

        permission = Instance_Permission.objects.create(
            authorization_group=group, area=Instance_Areas.General_Rules, role=Instance_Roles.Reader
        )
        permission.role = Instance_Roles.Maintainer
        permission.save()
        permission.delete()

        self.assertEqual(
            [
                (
                    "Instance permission",
                    "group / General Rules",
                    "Created",
                    {"area": {"new": 20}, "role": {"new": 1}, "authorization_group": {"new": "group"}},
                ),
                ("Instance permission", "group / General Rules", "Changed", {"role": {"old": 1, "new": 2}}),
                ("Instance permission", "group / General Rules", "Deleted", None),
            ],
            self._events(),
        )

    def test_license_policy(self) -> None:
        license_group = License_Group.objects.create(name="license_group")
        license_group.licenses.add(License.objects.create(spdx_id="audit-license", name="Audit License"))
        policy = License_Policy.objects.create(name="policy")
        item = License_Policy_Item.objects.create(
            license_policy=policy, license_group=license_group, evaluation_result="Allowed"
        )
        item.evaluation_result = "Forbidden"
        item.save()
        License_Policy_Member.objects.create(license_policy=policy, user=self.user, is_manager=True)
        Instance_Audit_Event.objects.filter(object_type="License policy item", action="Created").delete()

        policy.delete()

        self.assertEqual(
            [
                ("License group", "license_group", "Created", {"name": {"new": "license_group"}}),
                ("License group", "license_group", "Changed", {"licenses": {"added": ["audit-license"]}}),
                ("License policy", "policy", "Created", {"name": {"new": "policy"}}),
                (
                    "License policy item",
                    "policy / license_group",
                    "Changed",
                    {"evaluation_result": {"old": "Allowed", "new": "Forbidden"}},
                ),
                (
                    "License policy member",
                    "policy / audit_user",
                    "Created",
                    {"license_policy": {"new": "policy"}, "user": {"new": "audit_user"}, "is_manager": {"new": True}},
                ),
                ("License policy", "policy", "Deleted", None),
            ],
            self._events(),
        )

    def test_settings(self) -> None:
        settings = Settings.load()
        settings.save()
        Instance_Audit_Event.objects.all().delete()

        settings.exception_slack_webhook = "https://slack"
        settings.exception_rate_limit = 60
        settings.save()
        settings.feature_audit_trail = False
        settings.save()
        # Not recorded while the audit trail is switched off
        settings.exception_rate_limit = 120
        settings.save()

        self.assertEqual(
            [
                (
                    "Settings",
                    "Settings",
                    "Changed",
                    {
                        "exception_slack_webhook": {"old": "***", "new": "***"},
                        "exception_rate_limit": {"old": 3600, "new": 60},
                    },
                ),
                ("Settings", "Settings", "Changed", {"feature_audit_trail": {"old": True, "new": False}}),
            ],
            self._events(),
        )

    def test_jwt_secret_reset(self) -> None:
        JWT_Secret.load()
        Instance_Audit_Event.objects.all().delete()

        JWT_Secret(secret=JWT_Secret.create_secret()).save()

        self.assertEqual([("JWT secret", "JWT secret", "Created", {"secret": {"new": "***"}})], self._events())

    def test_vex_document_and_counter(self) -> None:
        document = VEX_Document.objects.create(
            type="CSAF",
            document_id="doc",
            version="1",
            current_release_date=timezone.now(),
            initial_release_date=timezone.now(),
            author="author",
        )
        document.delete()
        counter = VEX_Counter.objects.create(document_id_prefix="prefix", year=2026)
        counter.counter = 5
        counter.save()
        counter.year = 2027
        counter.save()

        events = self._events()
        self.assertEqual(
            [
                ("Imported VEX document", "CSAF doc / 1", "Created"),
                ("Imported VEX document", "CSAF doc / 1", "Deleted"),
            ],
            [event[:3] for event in events[:2]],
        )
        self.assertEqual(
            [
                (
                    "VEX counter",
                    "prefix / 2026",
                    "Created",
                    {"document_id_prefix": {"new": "prefix"}, "year": {"new": 2026}},
                ),
                ("VEX counter", "prefix / 2027", "Changed", {"year": {"old": 2026, "new": 2027}}),
            ],
            events[2:],
        )
