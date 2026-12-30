from datetime import datetime, timezone
from unittest.mock import patch

from django.test import override_settings
from rest_framework.exceptions import ValidationError

from application.commons.models import Settings
from application.commons.services.functions import (
    clip_fields,
    get_base_url_frontend,
    get_start_of_day,
    validate_vex_remediations,
)
from application.core.models import Evidence, Observation
from unittests.base_test_case import BaseTestCase


class TestClipFields(BaseTestCase):
    def test_clip_fields_null_characters(self):
        observation = Observation(title="a\0b\0", description="description", recommendation=None)

        clip_fields("core", "Observation", observation)

        self.assertEqual("aREDACTED_NULLbREDACTED_NULL", observation.title)
        self.assertEqual("description", observation.description)
        self.assertIsNone(observation.recommendation)

    def test_clip_fields_null_characters_without_max_length(self):
        evidence = Evidence(name="name", evidence="a\0b")

        clip_fields("core", "Evidence", evidence)

        self.assertEqual("aREDACTED_NULLb", evidence.evidence)

    def test_clip_fields_null_characters_replaced_before_clipping(self):
        observation = Observation(title="\0" + "a" * 254)

        clip_fields("core", "Observation", observation)

        self.assertEqual("REDACTED_NULL" + "a" * 238 + " ...", observation.title)
        self.assertEqual(255, len(observation.title))


class TestValidateVexRemediations(BaseTestCase):
    def test_validate_vex_remediations_null_value(self):
        result = validate_vex_remediations(None)
        self.assertIsNone(result)

    def test_validate_vex_remediations_empty_list(self):
        result = validate_vex_remediations([])
        self.assertIsNone(result)

    def test_validate_vex_remediations_empty_item(self):
        result = validate_vex_remediations([{}])
        self.assertIsNone(result)

    def test_validate_vex_remediations_valid_single_item(self):
        value = [{"category": "fixed", "text": "This issue is fixed."}]
        result = validate_vex_remediations(value)
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "fixed")
        self.assertEqual(result[0]["text"], "This issue is fixed.")

    def test_validate_vex_remediations_valid_multiple_items(self):
        value = [
            {"category": "fixed", "text": "This issue is fixed."},
            {"category": "mitigated", "text": "This issue is mitigated."},
        ]
        result = validate_vex_remediations(value)
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 2)

    def test_validate_vex_remediations_non_list_string(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations("invalid")
        self.assertIn("must be a list", str(context.exception))

    def test_validate_vex_remediations_non_list_dict(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations({"category": "fixed"})
        self.assertIn("must be a list", str(context.exception))

    def test_validate_vex_remediations_non_list_int(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations(123)
        self.assertIn("must be a list", str(context.exception))

    def test_validate_vex_remediations_item_not_dict(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations(["not a dict"])
        self.assertIn("must be a dictionary", str(context.exception))

    def test_validate_vex_remediations_item_missing_category_field(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations([{"text": "some text"}])
        self.assertIn("must contain the fields", str(context.exception))

    def test_validate_vex_remediations_item_missing_text_field(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations([{"category": "fixed"}])
        self.assertIn("must contain the fields", str(context.exception))

    def test_validate_vex_remediations_item_category_not_string(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations([{"category": 123, "text": "some text"}])
        self.assertIn("category", str(context.exception))

    def test_validate_vex_remediations_item_text_not_string(self):
        with self.assertRaises(ValidationError) as context:
            validate_vex_remediations([{"category": "fixed", "text": 123}])
        self.assertIn("text", str(context.exception))

    def test_validate_vex_remediations_item_with_extra_fields(self):
        value = [{"category": "fixed", "text": "This is fixed.", "extra_field": "ignored"}]
        result = validate_vex_remediations(value)
        self.assertIsNotNone(result)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "fixed")

    def test_validate_vex_remediations_mixed_valid_and_invalid_items(self):
        with self.assertRaises(ValidationError):
            validate_vex_remediations(
                [
                    {"category": "fixed", "text": "Valid item."},
                    {"category": 123, "text": "Invalid category."},
                ]
            )


class TestGetBaseUrlFrontend(BaseTestCase):
    @patch("application.commons.models.Settings.load")
    def test_get_base_url_frontend_without_slash(self, mock_settings_load):
        settings = Settings()
        settings.base_url_frontend = "https://www.example.com"
        mock_settings_load.return_value = settings

        self.assertEqual("https://www.example.com/", get_base_url_frontend())

    @patch("application.commons.models.Settings.load")
    def test_get_base_url_frontend_with_slash(self, mock_settings_load):
        settings = Settings()
        settings.base_url_frontend = "https://www.example.com/"
        mock_settings_load.return_value = settings

        self.assertEqual("https://www.example.com/", get_base_url_frontend())


@override_settings(TIME_ZONE="Asia/Ho_Chi_Minh")
class TestGetStartOfDay(BaseTestCase):
    @patch("django.utils.timezone.now")
    def test_get_start_of_day_today(self, mock_now):
        # 2026-03-11 03:00 in TIME_ZONE, but still 2026-03-10 in UTC
        mock_now.return_value = datetime(2026, 3, 10, 20, 0, tzinfo=timezone.utc)

        self.assertEqual(datetime(2026, 3, 10, 17, 0, tzinfo=timezone.utc), get_start_of_day(0))

    @patch("django.utils.timezone.now")
    def test_get_start_of_day_days_ago(self, mock_now):
        mock_now.return_value = datetime(2026, 3, 10, 20, 0, tzinfo=timezone.utc)

        self.assertEqual(datetime(2026, 3, 3, 17, 0, tzinfo=timezone.utc), get_start_of_day(7))
