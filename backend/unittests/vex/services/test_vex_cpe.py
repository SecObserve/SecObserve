import io
import json

from django.utils import timezone

from application.access_control.models import User
from application.commons.models import Settings
from application.core.models import Branch, Observation, Observation_Log, Product
from application.core.types import Status
from application.import_observations.models import Parser
from application.vex.models import VEX_Document, VEX_Statement
from application.vex.services.vex_engine import VEX_Engine
from application.vex.services.vex_import import import_vex
from unittests.base_test_case import BaseTestCase

RHEL_8 = "cpe:2.3:o:redhat:enterprise_linux:8:*:*:*:*:*:*:*"

PLATFORMS = {
    "rhel_6": "cpe:/o:redhat:enterprise_linux:6",
    "rhel_8_client": "cpe:/o:redhat:enterprise_linux:8::client",
    "rhel_8_server": "cpe:/o:redhat:enterprise_linux:8::server",
}

CSAF_DOCUMENT = {
    "document": {
        "category": "csaf_vex",
        "csaf_version": "2.0",
        "publisher": {"category": "vendor", "name": "Example", "namespace": "https://example.com"},
        "tracking": {"id": "EXAMPLE-3", "version": "1", "initial_release_date": "2026-12-23T00:00:00Z"},
    },
    "product_tree": {
        "full_product_names": [
            {"product_id": "libtirpc", "product_identification_helper": {"purl": "pkg:rpm/redhat/libtirpc"}},
            *[
                {"product_id": platform, "product_identification_helper": {"cpe": cpe}}
                for platform, cpe in PLATFORMS.items()
            ],
        ],
        "relationships": [
            {
                "category": "default_component_of",
                "full_product_name": {"product_id": f"{platform}:libtirpc"},
                "product_reference": "libtirpc",
                "relates_to_product_reference": platform,
            }
            for platform in PLATFORMS
        ],
    },
    "vulnerabilities": [
        {
            "cve": "CVE-2018-14622",
            "product_status": {
                "known_affected": ["rhel_6:libtirpc"],
                "known_not_affected": ["rhel_8_client:libtirpc", "rhel_8_server:libtirpc"],
            },
        }
    ],
}


class TestVEXCPE(BaseTestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        super().setUpTestData()
        # Observation logs fall back to a superuser when there is no request
        User.objects.create(username="vex_admin", is_superuser=True)
        settings = Settings.load()
        settings.feature_vex = True
        settings.save()
        cls.parser = Parser.objects.create(name="parser", type="SCA", source="Other")

    def _create_observation(
        self, product_cpe23: str, branch_cpe23: str = "", purl: str = "pkg:rpm/redhat/libtirpc@1.1.4?arch=x86_64"
    ) -> Observation:
        product = Product.objects.create(name="product", cpe23=product_cpe23)
        branch = Branch.objects.create(product=product, name="branch", cpe23=branch_cpe23)
        return Observation.objects.create(
            product=product,
            branch=branch,
            parser=self.parser,
            title="CVE-2018-14622",
            vulnerability_id="CVE-2018-14622",
            import_last_seen=timezone.now(),
            parser_status=Status.STATUS_OPEN,
            origin_component_name="libtirpc",
            origin_component_purl=purl,
        )

    def _import_vex(self, document: dict = CSAF_DOCUMENT) -> None:
        import_vex(io.StringIO(json.dumps(document)))

    def _apply_engine(self, observation: Observation) -> None:
        observation = Observation.objects.get(pk=observation.pk)
        VEX_Engine(observation.product, observation.branch).apply_vex_statements_for_observation(observation)

    def _assert_vex_status(self, expected: str, observation: Observation) -> None:
        self.assertEqual(expected, Observation.objects.get(pk=observation.pk).vex_status)

    def test_vex_import_after_observation(self):
        observation = self._create_observation(RHEL_8)
        logs = Observation_Log.objects.filter(observation=observation).count()

        self._import_vex()

        self._assert_vex_status(Status.STATUS_NOT_AFFECTED, observation)
        # Client and server match both, but only one statement is applied
        self.assertEqual(logs + 1, Observation_Log.objects.filter(observation=observation).count())

    def test_vex_import_before_observation(self):
        self._import_vex()
        observation = self._create_observation(RHEL_8)

        self._apply_engine(observation)

        self._assert_vex_status(Status.STATUS_NOT_AFFECTED, observation)

    def test_branch_wins_over_product(self):
        observation = self._create_observation(RHEL_8.replace(":8:", ":6:"), RHEL_8)

        self._import_vex()
        self._assert_vex_status(Status.STATUS_NOT_AFFECTED, observation)

        self._apply_engine(observation)
        self._assert_vex_status(Status.STATUS_NOT_AFFECTED, observation)

    def test_newest_statement_wins(self):
        status = {"known_affected": ["rhel_8_client:libtirpc"], "known_not_affected": ["rhel_8_server:libtirpc"]}
        cpe_document = {
            **CSAF_DOCUMENT,
            "vulnerabilities": [{"cve": "CVE-2018-14622", "product_status": status}],
        }
        # One OpenVEX product is matched by the product, the other one by the component
        openvex_documents = [
            {
                "@context": "https://openvex.dev/ns/v0.2.0",
                "@id": "https://example.com/openvex",
                "author": "Example",
                "timestamp": "2026-12-23T00:00:00Z",
                "version": 1,
                "statements": [
                    {"vulnerability": {"name": "CVE-2018-14622"}, "products": [{"@id": purl}], "status": vex_status}
                    for vex_status in ("under_investigation", "fixed")
                ],
            }
            for purl in ("pkg:generic/product", "pkg:rpm/redhat/libtirpc")
        ]
        observation = self._create_observation(RHEL_8)
        Product.objects.filter(pk=observation.product.pk).update(purl="pkg:generic/product")

        for document, expected in [
            (cpe_document, Status.STATUS_NOT_AFFECTED),
            *[(document, Status.STATUS_RESOLVED) for document in openvex_documents],
        ]:
            # The order of a set of statements depends on their ids, every import gets new ones
            for i in range(8):
                with self.subTest(document=document, i=i):
                    self._import_vex(document)
                    self._assert_vex_status(expected, observation)

                    self._apply_engine(observation)
                    self._assert_vex_status(expected, observation)

                    # Shifts the ids of the next import by one
                    VEX_Statement.objects.create(
                        document=VEX_Document.objects.latest("id"), vulnerability_id="other", status="affected"
                    )
            VEX_Document.objects.all().delete()

    def test_statement_without_component(self):
        sles = "cpe:2.3:o:suse:sles:15:sp5:*:*:*:*:*:*"
        image = "cpe:2.3:o:suse:sles:15:sp5:chost-amazon:suse-sles-15-sp5-chost-byos-v20240807:*:*:*:*"
        for vex_cpe23, product_cpe23, expected in [
            # A fixed cloud image doesn't fix the packages of the platform
            (image, sles, ""),
            (image, image, Status.STATUS_RESOLVED),
            (sles, sles, Status.STATUS_RESOLVED),
            (sles, image, Status.STATUS_RESOLVED),
        ]:
            with self.subTest(vex_cpe23=vex_cpe23, product_cpe23=product_cpe23):
                document = {
                    **CSAF_DOCUMENT,
                    "product_tree": {
                        "full_product_names": [
                            {"product_id": "platform", "product_identification_helper": {"cpe": vex_cpe23}}
                        ]
                    },
                    "vulnerabilities": [{"cve": "CVE-2018-14622", "product_status": {"recommended": ["platform"]}}],
                }
                observation = self._create_observation(product_cpe23)

                self._import_vex(document)
                self._assert_vex_status(expected, observation)

                self._apply_engine(observation)
                self._assert_vex_status(expected, observation)
                observation.product.delete()

    def test_no_match(self):
        for product_cpe23, purl in [
            (RHEL_8.replace(":8:", ":9:"), "pkg:rpm/redhat/libtirpc@1.1.4"),
            (RHEL_8, "pkg:rpm/redhat/other@1.1.4"),
            ("", "pkg:rpm/redhat/libtirpc@1.1.4"),
        ]:
            with self.subTest(product_cpe23=product_cpe23, purl=purl):
                observation = self._create_observation(product_cpe23, purl=purl)

                self._import_vex()
                self._apply_engine(observation)

                self._assert_vex_status("", observation)
                observation.product.delete()
