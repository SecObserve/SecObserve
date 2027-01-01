from copy import deepcopy
from decimal import Decimal
from unittest.mock import patch

from django.core.management import call_command
from django.db import connection
from django.db.models import CharField
from django.test.utils import CaptureQueriesContext

from application.commons.services.functions import clip_fields
from application.core.models import Component, Observation, Product, Service
from application.core.services.observation import (
    _get_string_to_hash,
    _normalize_update_impact_score_and_fix_available,
    get_current_priority,
    get_current_severity,
    get_current_status,
    get_field_values,
    get_identity_hash,
    normalize_observation_fields,
    save_changed_fields,
    set_product_flags,
)
from application.core.types import Severity, Status
from unittests.base_test_case import BaseTestCase


class TestObservation(BaseTestCase):
    def setUp(self) -> None:
        self.addTypeEqualityFunc(Observation, _observation_equal)
        self.observation = Observation()

        return super().setUp()

    # --- product flags ---

    def test_set_product_flags_keeps_changed_settings(self):
        product = Product.objects.create(name="product")
        # Settings changed after the product has been loaded
        Product.objects.filter(pk=product.pk).update(description="changed", security_gate_threshold_critical=7)

        set_product_flags(Observation(product=product, origin_source_file="source_file"))

        product = Product.objects.get(pk=product.pk)
        self.assertEqual("changed", product.description)
        self.assertEqual(7, product.security_gate_threshold_critical)
        self.assertTrue(product.has_source)

    # --- identity hash ---

    def test_get_identity_hash(self):
        observation = Observation(title="observation")
        self.assertEqual(
            "772c6953848bf5b19aedf9a34ccb066f31eacca29bdbfcb1b9821765f1060149",
            get_identity_hash(observation),
        )

    def test_get_string_to_hash_empty(self):
        observation = Observation(title="empty")
        self.assertEqual("empty", _get_string_to_hash(observation))

    def test_get_string_to_hash_full(self):
        service = Service(name="service_name")

        observation = Observation(
            title="full",
            origin_component_name_version="component_name:version",
            origin_docker_image_name="docker_image_name",
            origin_docker_image_name_tag="docker_image_name:tag",
            origin_endpoint_url="endpoint_url",
            origin_service=service,
            origin_source_file="source_file",
            origin_source_line_start=1,
            origin_source_line_end=999,
        )
        self.assertEqual(
            "fullcomponent_name:versiondocker_image_nameendpoint_urlservice_namesource_file1999",
            _get_string_to_hash(observation),
        )

    def test_get_string_to_hash_intermediate(self):
        observation = Observation(
            title="intermediate",
            origin_component_name="component_name",
            origin_component_version="component_version",
            origin_docker_image_name_tag="docker_image_name:tag",
        )
        self.assertEqual(
            "intermediatecomponent_namecomponent_versiondocker_image_name:tag",
            _get_string_to_hash(observation),
        )

    # --- get_current_severity ---

    def test_get_current_severity_unknown(self):
        observation = Observation(
            title="unknown",
            current_severity=Severity.SEVERITY_NONE,
        )
        self.assertEqual(Severity.SEVERITY_UNKNOWN, get_current_severity(observation))

    def test_get_current_severity_assessment(self):
        observation = Observation(
            title="assessment_severity",
            current_severity=Severity.SEVERITY_NONE,
            parser_severity=Severity.SEVERITY_LOW,
            rule_rego_severity=Severity.SEVERITY_LOW,
            rule_severity=Severity.SEVERITY_LOW,
            assessment_severity=Severity.SEVERITY_MEDIUM,
            cvss3_score=9.5,
            cvss4_score=9.5,
        )
        self.assertEqual(Severity.SEVERITY_MEDIUM, get_current_severity(observation))

    def test_get_current_severity_rule(self):
        observation = Observation(
            title="rule_severity",
            current_severity=Severity.SEVERITY_NONE,
            parser_severity=Severity.SEVERITY_LOW,
            rule_severity=Severity.SEVERITY_MEDIUM,
            cvss3_score=9.5,
        )
        self.assertEqual(Severity.SEVERITY_MEDIUM, get_current_severity(observation))

    def test_get_current_severity_rule_rego(self):
        observation = Observation(
            title="rule_severity",
            current_severity=Severity.SEVERITY_NONE,
            parser_severity=Severity.SEVERITY_CRITICAL,
            rule_severity=Severity.SEVERITY_MEDIUM,
            rule_rego_severity=Severity.SEVERITY_LOW,
            cvss3_score=9.5,
        )
        self.assertEqual(Severity.SEVERITY_LOW, get_current_severity(observation))

    def test_get_current_severity_parser(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            parser_severity=Severity.SEVERITY_LOW,
            cvss3_score=9.5,
        )
        self.assertEqual(Severity.SEVERITY_LOW, get_current_severity(observation))

    def test_get_current_severity_cvss3_critical(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=9,
        )
        self.assertEqual(Severity.SEVERITY_CRITICAL, get_current_severity(observation))

    def test_get_current_severity_cvss3_high(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=7,
        )
        self.assertEqual(Severity.SEVERITY_HIGH, get_current_severity(observation))

    def test_get_current_severity_cvss3_medium(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=4,
        )
        self.assertEqual(Severity.SEVERITY_MEDIUM, get_current_severity(observation))

    def test_get_current_severity_cvss3_low(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=Decimal("0.1"),
        )
        self.assertEqual(Severity.SEVERITY_LOW, get_current_severity(observation))

    def test_get_current_severity_cvss3_none(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_MEDIUM,
            cvss3_score=0,
        )
        self.assertEqual(Severity.SEVERITY_NONE, get_current_severity(observation))

    def test_get_current_severity_scores_from_vectors_are_decimal(self):
        observation = Observation(
            title="cvss_vectors",
            cvss3_vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            cvss4_vector="CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N",
        )

        get_current_severity(observation)

        self.assertEqual(Decimal("9.8"), observation.cvss3_score)
        self.assertIsInstance(observation.cvss3_score, Decimal)
        # The CVSS 4 calculator delivers a float
        self.assertEqual(Decimal("9.3"), observation.cvss4_score)
        self.assertIsInstance(observation.cvss4_score, Decimal)

    def test_get_current_severity_cvss4_critical(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=4,
            cvss4_score=9,
        )
        self.assertEqual(Severity.SEVERITY_CRITICAL, get_current_severity(observation))

    def test_get_current_severity_cvss4_high(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=9,
            cvss4_score=7,
        )
        self.assertEqual(Severity.SEVERITY_HIGH, get_current_severity(observation))

    def test_get_current_severity_cvss4_medium(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=9,
            cvss4_score=4,
        )
        self.assertEqual(Severity.SEVERITY_MEDIUM, get_current_severity(observation))

    def test_get_current_severity_cvss4_low(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_NONE,
            cvss3_score=9,
            cvss4_score=Decimal("0.1"),
        )
        self.assertEqual(Severity.SEVERITY_LOW, get_current_severity(observation))

    def test_get_current_severity_cvss4_none(self):
        observation = Observation(
            title="parser_severity",
            current_severity=Severity.SEVERITY_MEDIUM,
            cvss3_score=9,
            cvss4_score=0,
        )
        self.assertEqual(Severity.SEVERITY_NONE, get_current_severity(observation))

    @patch("application.core.services.observation.logger")
    def test_get_current_severity_cvss4_vector_of_wrong_version(self, mock_logger):
        observation = Observation(
            title="parser_severity",
            cvss3_vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            cvss4_vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        )
        self.assertEqual(Severity.SEVERITY_CRITICAL, get_current_severity(observation))
        self.assertIsNone(observation.cvss4_score)
        mock_logger.warning.assert_called_once()

    @patch("application.core.services.observation.logger")
    def test_get_current_severity_cvss3_vector_of_wrong_version(self, mock_logger):
        observation = Observation(
            title="parser_severity",
            cvss3_vector="CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:L/VI:N/VA:N/SC:N/SI:N/SA:N",
            cvss4_vector="CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:L/VI:N/VA:N/SC:N/SI:N/SA:N",
        )
        self.assertEqual(Severity.SEVERITY_MEDIUM, get_current_severity(observation))
        self.assertIsNone(observation.cvss3_score)
        mock_logger.warning.assert_called_once()

    # --- get_current_status ---

    def test_get_current_status_open(self):
        observation = Observation(
            title="open",
            current_status=Status.STATUS_RESOLVED,
        )
        self.assertEqual(Status.STATUS_OPEN, get_current_status(observation))

    def test_get_current_status_assessment(self):
        observation = Observation(
            title="assessment_status",
            current_status=Status.STATUS_RESOLVED,
            parser_status=Status.STATUS_NOT_AFFECTED,
            rule_status=Status.STATUS_DUPLICATE,
            rule_rego_status=Status.STATUS_DUPLICATE,
            assessment_status=Status.STATUS_FALSE_POSITIVE,
            cvss3_score=9.5,
        )
        self.assertEqual(Status.STATUS_FALSE_POSITIVE, get_current_status(observation))

    def test_get_current_status_rule(self):
        observation = Observation(
            title="assessment_status",
            current_status=Status.STATUS_RESOLVED,
            parser_status=Status.STATUS_NOT_AFFECTED,
            rule_status=Status.STATUS_DUPLICATE,
            cvss3_score=9.5,
        )
        self.assertEqual(Status.STATUS_DUPLICATE, get_current_status(observation))

    def test_get_current_status_rule_rego(self):
        observation = Observation(
            title="assessment_status",
            current_status=Status.STATUS_RESOLVED,
            parser_status=Status.STATUS_NOT_AFFECTED,
            rule_status=Status.STATUS_FALSE_POSITIVE,
            rule_rego_status=Status.STATUS_DUPLICATE,
            cvss3_score=9.5,
        )
        self.assertEqual(Status.STATUS_DUPLICATE, get_current_status(observation))

    def test_get_current_status_parser(self):
        observation = Observation(
            title="parser_status",
            current_status=Status.STATUS_RESOLVED,
            parser_status=Status.STATUS_NOT_AFFECTED,
        )
        self.assertEqual(Status.STATUS_NOT_AFFECTED, get_current_status(observation))

    # --- get_current_priority ---

    def test_get_current_priority_assessment(self):
        observation = Observation(
            title="assessment_priority",
            current_priority=4,
            rule_priority=3,
            rule_rego_priority=2,
            assessment_priority=1,
        )
        self.assertEqual(1, get_current_priority(observation))

    def test_get_current_priority_rule_rego(self):
        observation = Observation(
            title="assessment_status",
            current_priority=4,
            rule_priority=3,
            rule_rego_priority=2,
        )
        self.assertEqual(2, get_current_priority(observation))

    def test_get_current_priority_rule(self):
        observation = Observation(
            title="assessment_status",
            current_priority=4,
            rule_priority=3,
        )
        self.assertEqual(3, get_current_priority(observation))

    def test_get_current_priority(self):
        observation = Observation(
            title="assessment_status",
            current_priority=4,
        )
        self.assertEqual(None, get_current_priority(observation))

    # --- normalize_observation_fields ---

    def test_normalize_observation_fields_empty(self):
        before_observation = Observation(title="empty")
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_none(self):
        before_observation = Observation(title="empty")
        after_observation = deepcopy(before_observation)
        for key in dir(after_observation):
            if key not in _get_excludes() and not callable(getattr(after_observation, key)) and not key.startswith("_"):
                value = after_observation.__dict__.get(key)
                if value == "":
                    after_observation.__dict__[key] = None
                    value = None

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_selected_fields(self):
        before_observation = Observation(
            title="empty",
            description="desc\n\n",
            origin_endpoint_url="https://www.example.com/subpath?var=1",
        )
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.description = "desc"
        before_observation.origin_endpoint_scheme = "https"
        before_observation.origin_endpoint_hostname = "www.example.com"
        before_observation.origin_endpoint_path = "/subpath"
        before_observation.origin_endpoint_query = "var=1"

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_cvss_scores(self):
        for score, expected in [
            (9.8, Decimal("9.8")),
            ("7.5", Decimal("7.5")),
            (5, Decimal("5.0")),
            (Decimal("7.25"), Decimal("7.2")),
            (None, None),
            ("n/a", None),
            ("", None),
            ("NaN", None),
            (100, None),
            (-1, None),
        ]:
            with self.subTest(score=score):
                observation = Observation(title="cvss", cvss3_score=score, cvss4_score=score)

                normalize_observation_fields(observation)

                self.assertEqual(expected, observation.cvss3_score)
                self.assertEqual(expected, observation.cvss4_score)
                if expected is not None:
                    self.assertIsInstance(observation.cvss3_score, Decimal)
                    self.assertIsInstance(observation.cvss4_score, Decimal)

    def test_normalize_observation_fields_invalid_cvss_score_with_vector(self):
        observation = Observation(
            title="cvss", cvss3_score="n/a", cvss3_vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
        )

        normalize_observation_fields(observation)

        self.assertEqual(Decimal("9.8"), observation.cvss3_score)
        self.assertEqual(Severity.SEVERITY_CRITICAL, observation.current_severity)

    def test_normalize_observation_fields_integers(self):
        for value, expected in [
            (79, 79),
            ("79", 79),
            (1000000, 1000000),
            (2147483647, 2147483647),
            (2147483648, None),
            (99999999999, None),
            ("CWE-79", None),
            ("", None),
            ([], None),
            (float("inf"), None),
            (None, None),
        ]:
            with self.subTest(value=value):
                observation = Observation(
                    title="integers", cwe=value, origin_source_line_start=value, origin_source_line_end=value
                )

                normalize_observation_fields(observation)

                self.assertEqual(expected, observation.cwe)
                self.assertEqual(expected, observation.origin_source_line_start)
                self.assertEqual(expected, observation.origin_source_line_end)

    def test_normalize_observation_fields_origin_component_name_version_1(self):
        before_observation = Observation(title="empty", origin_component_name_version="component_name")
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_component_name = "component_name"
        before_observation.origin_component_version = ""
        before_observation.fix_available = False

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_component_name_version_2(self):
        before_observation = Observation(
            title="empty",
            origin_component_name_version="component_name:component_version",
        )
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_component_name = "component_name"
        before_observation.origin_component_version = "component_version"
        before_observation.fix_available = False

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_component_name_component_version(self):
        before_observation = Observation(
            title="empty",
            origin_component_name="component_name",
            origin_component_version="component_version",
        )
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_component_name_version = "component_name:component_version"
        before_observation.fix_available = False

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_component_name(self):
        before_observation = Observation(title="empty", origin_component_name="component_name")
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_component_name_version = "component_name"
        before_observation.fix_available = False

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    # --- origin component ---

    def test_normalize_observation_fields_creates_origin_component(self):
        observation = Observation(title="empty", origin_component_name_version="component_name:component_version")

        normalize_observation_fields(observation)

        component = Component.objects.get(name_version="component_name:component_version")
        self.assertEqual(component, observation.origin_component)
        self.assertEqual("component_name", component.name)
        self.assertEqual("component_version", component.version)

    def test_normalize_observation_fields_keeps_existing_origin_component(self):
        component = Component.objects.create(
            identity_hash="identity_hash",
            name="component_name",
            version="component_version",
            name_version="component_name:component_version",
        )
        observation = Observation(
            title="empty",
            origin_component_name_version="component_name:component_version",
            origin_component=component,
        )
        components_before = Component.objects.count()

        normalize_observation_fields(observation)

        self.assertEqual(component, observation.origin_component)
        self.assertEqual(components_before, Component.objects.count())

    def test_normalize_observation_fields_existing_origin_component_not_loaded(self):
        component = Component.objects.create(
            identity_hash="identity_hash",
            name="component_name",
            version="component_version",
            name_version="component_name:component_version",
        )
        # Read from the database, an observation has only the id of its component
        observation = Observation(
            title="empty",
            origin_component_name_version="component_name:component_version",
            origin_component_id=component.pk,
        )

        with self.assertNumQueries(0):
            normalize_observation_fields(observation)

        self.assertEqual(component.pk, observation.origin_component_id)

    def test_normalize_observation_fields_without_origin_component(self):
        observation = Observation(title="empty")
        components_before = Component.objects.count()

        normalize_observation_fields(observation)

        self.assertIsNone(observation.origin_component)
        self.assertEqual(components_before, Component.objects.count())

    def test_normalize_observation_fields_origin_docker_image_name_tag_1(self):
        before_observation = Observation(title="empty", origin_docker_image_name_tag="docker_image_name")
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_docker_image_name = "docker_image_name"
        before_observation.origin_docker_image_tag = ""
        before_observation.origin_docker_image_name_tag_short = "docker_image_name"
        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_docker_image_name_tag_2(self):
        before_observation = Observation(
            title="empty",
            origin_docker_image_name_tag="docker_image_name:docker_image_tag",
        )
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_docker_image_name = "docker_image_name"
        before_observation.origin_docker_image_tag = "docker_image_tag"
        before_observation.origin_docker_image_name_tag_short = "docker_image_name:docker_image_tag"

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_docker_image_name_docker_image_tag(
        self,
    ):
        before_observation = Observation(
            title="empty",
            origin_docker_image_name="docker_image_name",
            origin_docker_image_tag="docker_image_tag",
        )
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_docker_image_name_tag = "docker_image_name:docker_image_tag"
        before_observation.origin_docker_image_name_tag_short = "docker_image_name:docker_image_tag"

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_docker_image_name(self):
        before_observation = Observation(title="empty", origin_docker_image_name="docker_image_name")
        after_observation = deepcopy(before_observation)

        before_observation.current_severity = Severity.SEVERITY_UNKNOWN
        before_observation.numerical_severity = 6
        before_observation.current_status = Status.STATUS_OPEN
        before_observation.origin_docker_image_name_tag = "docker_image_name"
        before_observation.origin_docker_image_name_tag_short = "docker_image_name"

        normalize_observation_fields(after_observation)
        self.assertEqual(before_observation, after_observation)

    def test_normalize_observation_fields_origin_docker_image_split(self):
        digest = "sha256:abc"
        for name_tag, name, tag, expected_digest in (
            ("registry:5000/app:1.2", "registry:5000/app", "1.2", ""),
            ("registry:5000/app", "registry:5000/app", "", ""),
            ("registry:5000/app:1.2@sha256:abc", "registry:5000/app", "1.2", digest),
            ("registry/team/app:1.2", "registry/team/app", "1.2", ""),
            ("app:1.2@sha256:abc", "app", "1.2", digest),
            ("app@sha256:abc", "app", "", digest),
            ("app:sha256:abc", "app", "sha256:abc", ""),
        ):
            origins = [{"origin_docker_image_name_tag": name_tag}, {"origin_docker_image_name": name_tag}]
            if not expected_digest:
                origins.append({"origin_docker_image_name": name, "origin_docker_image_tag": tag})
            for origin in origins:
                with self.subTest(**origin):
                    observation = Observation(title="docker", **origin)
                    # Saving normalizes an imported observation again, which must not change the identity hash
                    for _ in range(2):
                        normalize_observation_fields(observation)
                        self.assertEqual(name, observation.origin_docker_image_name)
                        self.assertEqual(tag, observation.origin_docker_image_tag)
                        self.assertEqual(expected_digest, observation.origin_docker_image_digest)
                        self.assertEqual(name_tag, observation.origin_docker_image_name_tag)
                        self.assertEqual(name_tag.split("/")[-1], observation.origin_docker_image_name_tag_short)

    def test_normalize_observation_fields_origin_docker_image_long_name(self):
        name = "registry:5000/" + "a" * 250
        observation = Observation(title="docker", origin_docker_image_name_tag=name)

        normalize_observation_fields(observation)

        self.assertEqual(name[:255], observation.origin_docker_image_name)
        self.assertEqual(name, observation.origin_docker_image_name_tag)

    def test_normalize_observation_fields_origin_docker_image_long_tag_and_digest(self):
        observation = Observation(title="docker", origin_docker_image_name_tag=f"app:{'a' * 256}@{'b' * 256}")

        normalize_observation_fields(observation)

        self.assertEqual("app", observation.origin_docker_image_name)
        self.assertEqual("a" * 255, observation.origin_docker_image_tag)
        self.assertEqual("b" * 255, observation.origin_docker_image_digest)

    def test_normalize_observation_fields_origin_docker_image_digest_in_name_with_tag(self):
        observation = Observation(
            title="docker", origin_docker_image_name="registry:5000/app@sha256:abc", origin_docker_image_tag="1.2"
        )

        for _ in range(2):
            normalize_observation_fields(observation)
            self.assertEqual("registry:5000/app", observation.origin_docker_image_name)
            self.assertEqual("1.2", observation.origin_docker_image_tag)
            self.assertEqual("sha256:abc", observation.origin_docker_image_digest)
            self.assertEqual("registry:5000/app:1.2@sha256:abc", observation.origin_docker_image_name_tag)

    def test_normalize_observation_fields_origin_docker_image_digest_of_parser(self):
        observation = Observation(
            title="docker", origin_docker_image_name="app", origin_docker_image_digest="sha256:abc"
        )

        normalize_observation_fields(observation)

        self.assertEqual("sha256:abc", observation.origin_docker_image_digest)

    def test_normalize_observation_fields_origin_endpoint_invalid_port(self):
        observation = Observation(title="invalid_port", origin_endpoint_url="https://host:99999/x")

        normalize_observation_fields(observation)

        self.assertEqual("https://host:99999/x", observation.origin_endpoint_url)
        self.assertEqual("https", observation.origin_endpoint_scheme)
        self.assertEqual("host", observation.origin_endpoint_hostname)
        self.assertIsNone(observation.origin_endpoint_port)
        self.assertEqual("/x", observation.origin_endpoint_path)

    def test_normalize_observation_fields_origin_endpoint_invalid_url(self):
        observation = Observation(title="invalid_url", origin_endpoint_url="https://[::1/x")

        normalize_observation_fields(observation)

        self.assertEqual("https://[::1/x", observation.origin_endpoint_url)
        self.assertEqual("", observation.origin_endpoint_hostname)
        self.assertIsNone(observation.origin_endpoint_port)

    def test_normalize_observation_fields_origin_endpoint_without_host(self):
        for url in ("host:8080", "/x"):
            with self.subTest(url=url):
                observation = Observation(title="without_host", origin_endpoint_url=url)

                normalize_observation_fields(observation)

                self.assertEqual(url, observation.origin_endpoint_url)
                self.assertEqual("", observation.origin_endpoint_hostname)

    def test_normalize_observation_fields_long_values(self):
        """Test that saving, which normalizes again, doesn't restore values clipped by the import"""
        for values in (
            {"origin_endpoint_url": f"https://{'a' * 300}/x"},
            {"origin_endpoint_url": f"{'a' * 300}:x"},
            {"origin_component_name": "a" * 300, "origin_component_version": "1.0"},
            {"origin_component_name": "a", "origin_component_version": "1" * 300},
            {"origin_component_name": "a", "origin_component_purl": f"pkg:{'a' * 20}/x@1.0"},
        ):
            with self.subTest(values=values):
                observation = Observation(title="long_values", **values)

                normalize_observation_fields(observation)
                clip_fields("core", "Observation", observation)
                normalize_observation_fields(observation)

                # SQLite doesn't enforce the length
                for instance in filter(None, (observation, observation.origin_component)):
                    for field in instance._meta.concrete_fields:
                        if isinstance(field, CharField):
                            self.assertLessEqual(len(getattr(instance, field.name)), field.max_length, field.name)

    # --- update_impact_score and fix_available ---

    def test_no_origin_component_name(self):
        """Test when origin_component_name is None or empty"""
        self.observation.origin_component_name = None
        self.observation.recommendation = "Upgrade to version 2.0.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertIsNone(self.observation.fix_available)
        self.assertIsNone(self.observation.update_impact_score)

    def test_fix_available_false_no_recommendation(self):
        """Test when there's no recommendation"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = None
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertFalse(self.observation.fix_available)
        self.assertIsNone(self.observation.update_impact_score)

    def test_fix_available_false_no_component_version(self):
        """Test when there's no component version"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 2.0.0"
        self.observation.origin_component_version = None

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertIsNone(self.observation.update_impact_score)

    def test_fix_available_true_with_simple_recommendation(self):
        """Test when there's a simple recommendation with version"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 2.0.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 100)  # 1 major version diff

    def test_fix_available_true_with_complex_recommendation(self):
        """Test when there's a complex recommendation with number in component name"""
        self.observation.origin_component_name = "test-component1"
        self.observation.recommendation = "Upgrade test-component1 to version 2.0.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 100)  # 1 major version diff

    def test_fix_available_true_minor_version_diff(self):
        """Test when there's a minor version difference"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 1.5.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 50)  # 5 minor version diff

    def test_fix_available_true_patch_version_diff(self):
        """Test when there's a patch version difference"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 1.0.5"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 5)  # 5 patch version diff

    def test_fix_available_true_no_version_diff(self):
        """Test when there's no version difference"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 1.0.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 0)  # No diff

    def test_fix_available_true_with_complex_version_numbers(self):
        """Test with complex version numbers"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 10.5.2"
        self.observation.origin_component_version = "2.1.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 800)  # 8 major versions diff

    def test_fix_available_true_with_version_numbers_with_chars(self):
        """Test with a version number containing characters"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade package protobuf to version 32.dev0 or above."
        self.observation.origin_component_version = "30..dev0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 200)  # 8 major versions diff

    def test_fix_available_true_with_regex_characters_in_component_name(self):
        """Test when the component name is not a valid regular expression"""
        self.observation.origin_component_name = "Foo (x64"
        self.observation.recommendation = "Upgrade Foo (x64 to version 1.2.0 or 2.0.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 20)  # 2 minor versions diff

    def test_fix_available_true_with_plus_in_component_name(self):
        """Test when the component name is a valid regular expression, which doesn't match itself"""
        self.observation.origin_component_name = "libstdc++"
        self.observation.recommendation = "Upgrade libstdc++ to version 1.2.0 or 2.0.0"
        self.observation.origin_component_version = "1.0.0"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 20)  # 2 minor versions diff

    def test_fix_available_true_with_date_based_version(self):
        """Test that the score is limited to the maximum of the field"""
        self.observation.origin_component_name = "test-component"
        self.observation.recommendation = "Upgrade to version 1.0.20240115100000"
        self.observation.origin_component_version = "1.0.1"

        _normalize_update_impact_score_and_fix_available(self.observation)

        self.assertTrue(self.observation.fix_available)
        self.assertEqual(self.observation.update_impact_score, 999999)


def _observation_equal(expected_observation, actual_observation, msg=None):
    for key in dir(expected_observation):
        if key not in _get_excludes() and not callable(getattr(expected_observation, key)) and not key.startswith("_"):
            expected_value = expected_observation.__dict__.get(key)
            actual_value = actual_observation.__dict__.get(key)
            if expected_value != actual_value:
                raise AssertionError(f"Key {key}: expected: {expected_value}, actual: {actual_value}")


def _get_excludes():
    return [
        "pk",
        "objects",
        "unsaved_references",
        "unsaved_evidences",
        "NUMERICAL_SEVERITIES",
        "SEVERITY_CHOICES",
        "SEVERITY_CRITICAL",
        "SEVERITY_HIGH",
        "SEVERITY_LOW",
        "SEVERITY_MEDIUM",
        "SEVERITY_NONE",
        "SEVERITY_UNKNOWN",
        "STATUS_CHOICES",
        "STATUS_DUPLICATE",
        "STATUS_FALSE_POSITIVE",
        "STATUS_IN_REVIEW",
        "STATUS_NOT_AFFECTED",
        "STATUS_OPEN",
        "STATUS_RESOLVED",
        "STATUS_RISK_ACCEPTED",
        "parser",
        "product",
        "origin_component",
        "origin_component_id",
        "identity_hash",
        "observation_notified",
    ]


class TestSaveChangedFields(BaseTestCase):
    @classmethod
    def setUpTestData(cls):
        with patch("application.core.signals.get_current_user", return_value=None):
            call_command("loaddata", "unittests/fixtures/unittests_fixtures.json", verbosity=0)

    def test_unchanged_float_cvss_score_not_saved(self):
        observation = Observation.objects.get(id=1)
        observation.cvss3_score = Decimal("9.8")
        observation.cvss3_vector = ""
        observation.save()

        observation = Observation.objects.get(id=1)
        values_before = get_field_values(observation)
        # Parsers deliver the score as float, e.g. from JSON
        observation.cvss3_score = 9.8

        with CaptureQueriesContext(connection) as context:
            save_changed_fields(observation, values_before)

        observation_updates = [
            query["sql"] for query in context.captured_queries if query["sql"].startswith('UPDATE "core_observation"')
        ]
        self.assertEqual([], observation_updates)
        self.assertEqual(Decimal("9.8"), observation.cvss3_score)

    def test_unchanged_cvss4_vector_not_saved(self):
        observation = Observation.objects.get(id=1)
        observation.cvss4_vector = "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"
        observation.save()

        observation = Observation.objects.get(id=1)
        values_before = get_field_values(observation)
        # Calculates the score from the vector, like _process_current_observation does
        get_current_severity(observation)

        with CaptureQueriesContext(connection) as context:
            save_changed_fields(observation, values_before)

        observation_updates = [
            query["sql"] for query in context.captured_queries if query["sql"].startswith('UPDATE "core_observation"')
        ]
        self.assertEqual([], observation_updates)
        self.assertEqual(Decimal("9.3"), observation.cvss4_score)
