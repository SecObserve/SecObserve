from application.notifications.templatetags.notification_filters import (
    bold_quoted,
    slack_escape,
)
from unittests.base_test_case import BaseTestCase


class TestSlackEscape(BaseTestCase):
    def test_slack_escape(self):
        self.assertEqual("&lt;!channel&gt; R&amp;D", slack_escape("<!channel> R&D"))

    def test_slack_escape_non_string(self):
        self.assertEqual("3", slack_escape(3))


class TestBoldQuoted(BaseTestCase):
    def test_bold_quoted(self):
        self.assertEqual(
            "Observation <strong>&quot;Some observation&quot;</strong> changed",
            bold_quoted('Observation "Some observation" changed'),
        )

    def test_bold_quoted_escapes_html(self):
        self.assertEqual(
            "Observation <strong>&quot;&lt;b&gt;x&lt;/b&gt;&quot;</strong> &amp; more",
            bold_quoted('Observation "<b>x</b>" & more'),
        )

    def test_bold_quoted_without_quotes(self):
        self.assertEqual("Nothing to &lt;bold&gt;", bold_quoted("Nothing to <bold>"))
