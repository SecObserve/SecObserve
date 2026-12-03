import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from requests import ConnectionError as RequestsConnectionError
from requests import ConnectTimeout, HTTPError, Request, Response
from urllib3.exceptions import (
    ConnectTimeoutError,
    MaxRetryError,
    NewConnectionError,
    ProtocolError,
)

import config.settings.base as settings_module
from application.access_control.models import User
from application.commons.models import Settings
from application.commons.services.functions import get_classname
from application.core.models import Observation, Observation_Log
from application.core.types import Severity, Status
from application.notifications.services.send_notifications_base import (
    _create_notification_message,
    _get_first_name,
    _get_notification_email_to,
    _get_notification_ms_teams_webhook,
    _get_notification_slack_webhook,
    _get_webhook_addresses,
    _is_msteams_v2,
    _PinnedHostAdapter,
    _post_webhook,
    send_email_notification,
    send_msteams_notification,
    send_slack_notification,
    send_user_notification,
)
from application.rules.models import Rule
from unittests.base_test_case import BaseTestCase


class TestPushNotifications(BaseTestCase):
    # --- send_email_notification ---

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.send_mail")
    def test_send_email_notification_empty_message(self, mock_send_email, mock_create_message):
        mock_create_message.return_value = None

        send_email_notification("test@example.com", "subject", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_send_email.assert_not_called()

    @patch("application.commons.models.Settings.load")
    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.send_mail")
    def test_send_email_notification_exception(
        self,
        mock_send_email,
        mock_create_message,
        mock_settings_load,
    ):
        settings = Settings()
        settings.email_from = "secobserve@example.com"
        mock_settings_load.return_value = settings
        mock_create_message.return_value = "test_message"
        exception = Exception("test_exception")
        mock_send_email.side_effect = exception

        with patch.dict(
            "os.environ",
            {
                "EMAIL_HOST": "mail.example.com",
            },
        ):
            # The exception is not swallowed, so that the background task calling this
            # function is marked as failed
            with self.assertRaises(Exception) as context:
                send_email_notification("test@example.com", "subject", "test_template")
            self.assertEqual(exception, context.exception)

        mock_create_message.assert_called_with("test_template")
        mock_send_email.assert_called_with(
            subject="[SecObserve] subject",
            message="test_message",
            html_message=None,
            from_email="secobserve@example.com",
            recipient_list=["test@example.com"],
            fail_silently=False,
        )

    @patch("application.commons.models.Settings.load")
    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.send_mail")
    @patch.dict(os.environ, {"EMAIL_HOST": "email.example.org"})
    def test_send_email_notification_with_html(self, mock_send_email, mock_create_message, mock_settings_load):
        settings = Settings()
        settings.email_from = "secobserve@example.com"
        mock_settings_load.return_value = settings
        mock_create_message.side_effect = lambda template, **kwargs: f"rendered {template}"

        send_email_notification("test@example.com", "subject", "email/observation.tpl")

        mock_send_email.assert_called_with(
            subject="[SecObserve] subject",
            message="rendered email/observation.tpl",
            html_message="rendered email_html/observation.tpl",
            from_email="secobserve@example.com",
            recipient_list=["test@example.com"],
            fail_silently=False,
        )

    @patch("application.commons.models.Settings.load")
    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.send_mail")
    @patch.dict(os.environ, {"EMAIL_HOST": "email.example.org"})
    def test_send_email_notification_success(
        self,
        mock_send_email,
        mock_create_message,
        mock_settings_load,
    ):
        settings = Settings()
        settings.email_from = "secobserve@example.com"
        mock_settings_load.return_value = settings
        mock_create_message.return_value = "test_message"

        send_email_notification("test@example.com", "subject", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_send_email.assert_called_with(
            subject="[SecObserve] subject",
            message="test_message",
            html_message=None,
            from_email="secobserve@example.com",
            recipient_list=["test@example.com"],
            fail_silently=False,
        )

    # --- send_msteams_notification ---

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_internal_host_blocked(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("127.0.0.1", 443))]

        send_msteams_notification("https://localhost/webhook", "test_template")

        mock_create_message.assert_not_called()
        mock_request.assert_not_called()

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_empty_message(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = None

        send_msteams_notification("https://hooks.example.org/webhook", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_not_called()

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_exception(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        exception = Exception("test_exception")
        mock_request.side_effect = exception

        # The exception is not swallowed, so that the background task calling this
        # function is marked as failed
        with self.assertRaises(Exception) as context:
            send_msteams_notification("https://tenant.webhook.office.com/webhookb2/test", "test_template")
        self.assertEqual(exception, context.exception)

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhookb2/test",
            data="test_message",
            allow_redirects=False,
            headers={"Host": "tenant.webhook.office.com"},
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_not_ok(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        response = Response()
        response.status_code = 400
        mock_request.return_value = response

        with self.assertRaises(HTTPError):
            send_msteams_notification("https://tenant.webhook.office.com/webhookb2/test", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhookb2/test",
            data="test_message",
            headers={"Host": "tenant.webhook.office.com"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_success(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        response = Response()
        response.status_code = 200
        mock_request.return_value = response

        send_msteams_notification("https://tenant.webhook.office.com/webhookb2/test", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhookb2/test",
            data="test_message",
            allow_redirects=False,
            headers={"Host": "tenant.webhook.office.com"},
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_v2_format_exception(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        exception = Exception("test_exception")
        mock_request.side_effect = exception

        with self.assertRaises(Exception) as context:
            send_msteams_notification("https://hooks.example.org/webhook", "test_template")
        self.assertEqual(exception, context.exception)

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhook",
            data="test_message",
            headers={"Content-Type": "application/json", "Host": "hooks.example.org"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_msteams_notification_v2_format_success(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        response = Response()
        response.status_code = 200
        mock_request.return_value = response

        send_msteams_notification("https://hooks.example.org/webhook", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhook",
            data="test_message",
            headers={"Content-Type": "application/json", "Host": "hooks.example.org"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    # --- send_slack_notification ---

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_slack_notification_empty_message(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = None

        send_slack_notification("https://hooks.example.org/webhook", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_not_called()

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_slack_notification_exception(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        exception = Exception("test_exception")
        mock_request.side_effect = exception

        # The exception is not swallowed, so that the background task calling this
        # function is marked as failed
        with self.assertRaises(Exception) as context:
            send_slack_notification("https://hooks.example.org/webhook", "test_template")
        self.assertEqual(exception, context.exception)

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhook",
            data="test_message",
            headers={"Host": "hooks.example.org"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_slack_notification_not_ok(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        response = Response()
        response.status_code = 400
        mock_request.return_value = response

        with self.assertRaises(HTTPError):
            send_slack_notification("https://hooks.example.org/webhook", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhook",
            data="test_message",
            headers={"Host": "hooks.example.org"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_slack_notification_success(self, mock_getaddrinfo, mock_request, mock_create_message):
        mock_getaddrinfo.return_value = [(2, 1, 6, "", ("1.2.3.4", 443))]
        mock_create_message.return_value = "test_message"
        response = Response()
        response.status_code = 200
        mock_request.return_value = response

        send_slack_notification("https://hooks.example.org/webhook", "test_template")

        mock_create_message.assert_called_with("test_template")
        mock_request.assert_called_with(
            method="POST",
            url="https://1.2.3.4/webhook",
            data="test_message",
            headers={"Host": "hooks.example.org"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base._create_notification_message")
    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_send_slack_notification_dns_rebinding(self, mock_getaddrinfo, mock_request, mock_create_message):
        # A rebinding name answers the check with a public address and a later lookup with an internal one
        mock_getaddrinfo.side_effect = [
            [(2, 1, 6, "", ("1.2.3.4", 443))],
            [(2, 1, 6, "", ("127.0.0.1", 443))],
        ]
        mock_create_message.return_value = "test_message"
        response = Response()
        response.status_code = 200
        mock_request.return_value = response

        send_slack_notification("https://rebind.example.org/webhook", "test_template")

        mock_getaddrinfo.assert_called_once()
        self.assertEqual("https://1.2.3.4/webhook", mock_request.call_args.kwargs["url"])
        self.assertEqual({"Host": "rebind.example.org"}, mock_request.call_args.kwargs["headers"])

    # --- _get_webhook_addresses ---

    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_get_webhook_addresses_checks_the_host_requests_connects_to(self, mock_getaddrinfo):
        addresses = {"hooks.example.org": "1.2.3.4", "127.0.0.1": "127.0.0.1", "internal.example.org": "10.0.0.5"}
        mock_getaddrinfo.side_effect = lambda host, port, **kwargs: [(2, 1, 6, "", (addresses[host], port))]

        # urllib3 ends the host at the backslash, urlsplit() takes the host after the @
        for webhook, host in [
            ("https://127.0.0.1:8080\\@hooks.example.org/", "127.0.0.1"),
            ("https://127.0.0.1:8080\\@hooks.example.org:8443/", "127.0.0.1"),
            ("https://internal.example.org\\@hooks.example.org/../../admin", "internal.example.org"),
        ]:
            with self.subTest(webhook=webhook):
                self.assertEqual([], _get_webhook_addresses(webhook))
                self.assertEqual(host, mock_getaddrinfo.call_args.args[0])

    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_get_webhook_addresses_rejects_user_info(self, mock_getaddrinfo):
        self.assertEqual([], _get_webhook_addresses("https://user:password@hooks.example.org/webhook"))
        mock_getaddrinfo.assert_not_called()

    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_get_webhook_addresses_rejects_non_public_addresses(self, mock_getaddrinfo):
        for address in [
            "100.64.0.1",
            "127.0.0.1",
            "10.0.0.1",
            "169.254.169.254",
            "0.0.0.0",
            "224.0.0.1",
            "::1",
            "::ffff:127.0.0.1",
            "::ffff:10.0.0.1",
            "fd00::1",
            "64:ff9b::7f00:1",
        ]:
            with self.subTest(address=address):
                mock_getaddrinfo.return_value = [
                    (2, 1, 6, "", ("1.2.3.4", 443)),
                    (2, 1, 6, "", (address, 443)),
                ]
                self.assertEqual([], _get_webhook_addresses("https://hooks.example.org/webhook"))

    @patch("application.notifications.services.send_notifications_base.socket.getaddrinfo")
    def test_get_webhook_addresses_returns_all_public_addresses(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [
            (10, 1, 6, "", ("2606:4700:4700::1111", 443, 0, 0)),
            (2, 1, 6, "", ("1.2.3.4", 443)),
        ]

        self.assertEqual(
            ["2606:4700:4700::1111", "1.2.3.4"], _get_webhook_addresses("https://hooks.example.org:443/webhook")
        )
        mock_getaddrinfo.assert_called_with("hooks.example.org", 443, proto=6)

    # --- _post_webhook ---

    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    def test_post_webhook_keeps_port_path_query_and_brackets_ipv6(self, mock_request):
        _post_webhook(
            "https://hooks.example.org:8443/path?x=1", ["2001:db8::1"], "data", {"Content-Type": "text/plain"}
        )

        mock_request.assert_called_with(
            method="POST",
            url="https://[2001:db8::1]:8443/path?x=1",
            data="data",
            headers={"Content-Type": "text/plain", "Host": "hooks.example.org:8443"},
            allow_redirects=False,
            timeout=60,
            stream=False,
        )

    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    def test_post_webhook_tries_the_next_address_if_the_connection_fails(self, mock_request):
        response = Response()
        response.status_code = 200
        mock_request.side_effect = [
            RequestsConnectionError(MaxRetryError(None, "/", NewConnectionError(None, "refused"))),
            ConnectTimeout(MaxRetryError(None, "/", ConnectTimeoutError("timeout"))),
            response,
        ]

        self.assertEqual(
            response, _post_webhook("https://hooks.example.org/webhook", ["1.2.3.4", "1.2.3.5", "1.2.3.6"], "data", {})
        )
        self.assertEqual(
            ["https://1.2.3.4/webhook", "https://1.2.3.5/webhook", "https://1.2.3.6/webhook"],
            [call.kwargs["url"] for call in mock_request.call_args_list],
        )

    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    def test_post_webhook_does_not_send_twice(self, mock_request):
        mock_request.side_effect = RequestsConnectionError(ProtocolError("Connection aborted."))

        with self.assertRaises(RequestsConnectionError):
            _post_webhook("https://hooks.example.org/webhook", ["1.2.3.4", "1.2.3.5"], "data", {})
        mock_request.assert_called_once()

    @patch("application.notifications.services.send_notifications_base.requests.Session.request")
    def test_post_webhook_raises_the_last_connection_error(self, mock_request):
        mock_request.side_effect = RequestsConnectionError(
            MaxRetryError(None, "/", NewConnectionError(None, "refused"))
        )

        with self.assertRaises(RequestsConnectionError):
            _post_webhook("https://hooks.example.org/webhook", ["1.2.3.4", "1.2.3.5"], "data", {})
        self.assertEqual(2, mock_request.call_count)

    def test_pinned_host_adapter_verifies_the_host_name(self):
        adapter = _PinnedHostAdapter("hooks.example.org")

        request = Request("POST", "https://1.2.3.4/webhook").prepare()
        host_params, pool_kwargs = adapter.build_connection_pool_key_attributes(request, True)
        self.assertEqual("1.2.3.4", host_params["host"])
        self.assertEqual("hooks.example.org", pool_kwargs["server_hostname"])
        self.assertEqual("hooks.example.org", pool_kwargs["assert_hostname"])

        request = Request("POST", "http://1.2.3.4/webhook").prepare()
        _, pool_kwargs = adapter.build_connection_pool_key_attributes(request, True)
        self.assertNotIn("server_hostname", pool_kwargs)
        self.assertNotIn("assert_hostname", pool_kwargs)

    # --- _create_notification_message ---

    @patch("application.notifications.services.send_notifications_base.logger.error")
    @patch("application.notifications.services.send_notifications_base.format_log_message")
    def test_create_notification_message_not_found(self, mock_format, mock_logging):
        message = _create_notification_message("invalid_template_name.tpl")
        self.assertIsNone(message)
        mock_logging.assert_called_once()
        mock_format.assert_called_once()

    def test_create_notification_message_security_gate(self):
        message = _create_notification_message(
            "msteams/product_security_gate.tpl",
            product=self.product_1,
            security_gate_status="Failed",
            product_url="product_url",
        )

        expected_message = """{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "themeColor": "D13438",
    "title": "The security gate of product product_1 changed to Failed",
    "summary": "The security gate of product product_1 changed to Failed",
    "potentialAction": [
        {
            "@type": "OpenUri",
            "name": "Open product",
            "targets": [
                {
                    "os": "default",
                    "uri": "product_url"
                }
            ]
        }
    ]
}
"""
        self.assertEqual(expected_message, message)

    def test_create_notification_message_exception(self):
        exception = Exception("test_exception")
        message = _create_notification_message(
            "msteams/exception.tpl",
            exception_class=get_classname(exception),
            exception_message=str(exception),
            date_time=datetime(2022, 12, 31, 22, 59, 59, tzinfo=UTC),
        )

        expected_message = """{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "title": "Exception \\"builtins.Exception\\" has occurred",
    "summary": "Exception \\"builtins.Exception\\" has occurred",
    "sections": [{
        "facts": [{
            "name": "Message:",
            "value": "test_exception"
        }, {
            "name": "Timestamp:",
            "value": "2022\\u002D12\\u002D31 23:59:59 CET"
        }, {
            "name": "Trace:",
            "value": ""
        }],
        "markdown": true
    }]
}
"""
        self.assertEqual(expected_message, message)

    def test_create_notification_message_new_security_gate(self):
        message = _create_notification_message(
            "msteams_v2/product_security_gate.tpl",
            product=self.product_1,
            security_gate_status="Passed",
            product_url="product_url",
        )

        expected_message = """{
    "type": "message",
    "attachments": [
        {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "contentUrl": null,
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.2",
                "body": [
                    {
                        "type": "TextBlock",
                        "text": "The security gate of product product_1 changed to Passed",
                        "weight": "bolder",
                        "size": "medium",
                        "color": "good",
                        "wrap": true
                    }
                ],
                "actions": [
                    {
                        "type": "Action.OpenUrl",
                        "title": "Open product",
                        "url": "product_url"
                    }
                ]
            }
        }
    ]
}
"""
        self.assertEqual(expected_message, message)

    def test_create_notification_message_new_exception(self):
        exception = Exception("test_exception")
        message = _create_notification_message(
            "msteams_v2/exception.tpl",
            exception_class=get_classname(exception),
            exception_message=str(exception),
            date_time=datetime(2022, 12, 31, 22, 59, 59, tzinfo=UTC),
        )

        expected_message = """{
    "type": "message",
    "attachments": [
        {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "contentUrl": null,
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.2",
                "body": [
                    {
                        "type": "TextBlock",
                        "text": "Exception \\"builtins.Exception\\" has occurred",
                        "weight": "bolder",
                        "size": "medium",
                        "wrap": true
                    },
                    {
                        "type": "FactSet",
                        "facts": [
                            {
                                "title": "Message:",
                                "value": "test_exception"
                            },
                            {
                                "title": "Timestamp:",
                                "value": "2022\\u002D12\\u002D31 23:59:59 CET"
                            },
                            {
                                "title": "Trace:",
                                "value": ""
                            }
                        ]
                    }
                ]
            }
        }
    ]
}
"""

        self.assertEqual(expected_message, message)

    def test_create_notification_message_observation_email_minimal(self):
        self.observation_1.current_severity = Severity.SEVERITY_HIGH
        self.observation_1.current_status = Status.STATUS_OPEN

        self.observation_1.created = datetime(2022, 12, 30, 8, 0, tzinfo=UTC)
        self.observation_1.last_observation_log = datetime(2022, 12, 31, 22, 59, tzinfo=UTC)

        message = _create_notification_message(
            "email/observation.tpl",
            observation=self.observation_1,
            observation_url="observation_url",
            first_line="first_line",
            first_name=" Jane",
        )

        expected_message = """
Hello Jane,

first_line.

Product:           product_1
Branch:            branch_1
Title:             observation_1
Severity:          High
Status:            Open
Created:           2022-12-30 09:00 CET
Last changed:      2022-12-31 23:59 CET
URL:               observation_url

Regards,
SecObserve

"""
        self.assertEqual(expected_message, message)

    def test_create_notification_message_observation_email_all_fields(self):
        self.observation_1.current_severity = Severity.SEVERITY_HIGH
        self.observation_1.current_status = Status.STATUS_OPEN
        self.observation_1.current_priority = 3
        self.observation_1.origin_service = self.service_1
        self.observation_1.vulnerability_id = "CVE-2024-12345"
        self.observation_1.origin_component_name_version = "component_1:1.0.0"
        self.observation_1.cvss3_score = Decimal("7.5")
        self.observation_1.cvss4_score = Decimal("8.7")
        self.observation_1.epss_score = Decimal("12.345")
        self.observation_1.scanner = "scanner_1 / 1.0.0"

        self.observation_1.created = datetime(2022, 12, 30, 8, 0, tzinfo=UTC)
        self.observation_1.last_observation_log = datetime(2022, 12, 31, 22, 59, tzinfo=UTC)

        message = _create_notification_message(
            "email/observation.tpl",
            observation=self.observation_1,
            observation_url="observation_url",
            first_line="first_line",
            first_name=" Jane",
        )

        expected_message = """
Hello Jane,

first_line.

Product:           product_1
Branch:            branch_1
Service:           service_1
Title:             observation_1
Vulnerability ID:  CVE-2024-12345
Component:         component_1:1.0.0
Severity:          High
CVSS 4 score:      8.7
CVSS 3 score:      7.5
EPSS score (%):    12.345
Status:            Open
Priority:          3
Scanner:           scanner_1 / 1.0.0
Created:           2022-12-30 09:00 CET
Last changed:      2022-12-31 23:59 CET
URL:               observation_url

Regards,
SecObserve

"""
        self.assertEqual(expected_message, message)

    def test_create_notification_message_backslash_breakout(self):
        # A backslash in an import-derived title must not break JSON string
        # parity in the hand-built Slack/Teams payloads (template-injection f013).
        self.observation_1.title = 'evil\\", "extra": "x'
        message = _create_notification_message(
            "msteams/observation.tpl",
            observation=self.observation_1,
            observation_url="observation_url",
            first_line='New notification for observation "evil\\", "extra": "x"',
        )
        # Before the fix the rendered payload is not valid JSON because the
        # trailing backslash escapes the closing quote; after the fix it parses.
        parsed = json.loads(message)
        facts = {fact["name"]: fact["value"] for fact in parsed["sections"][0]["facts"]}
        self.assertEqual(self.observation_1.title, facts["Title:"])
        self.assertNotIn("extra", parsed)

    def test_create_notification_message_backslash_breakout_msteams_v2(self):
        # The adaptive cards for Power Automate are hand-built JSON as well, so they need
        # the same escaping as the MessageCard and Slack templates
        self.observation_1.title = 'evil\\", "extra": "x'
        message = _create_notification_message(
            "msteams_v2/observation.tpl",
            observation=self.observation_1,
            observation_url="observation_url",
            first_line='New notification for observation "evil\\", "extra": "x"',
        )

        parsed = json.loads(message)
        card = parsed["attachments"][0]["content"]
        facts = {fact["title"]: fact["value"] for fact in card["body"][1]["facts"]}
        self.assertEqual(self.observation_1.title, facts["Title:"])
        self.assertNotIn("extra", card)

    # --- is_msteams_v2 ---

    def testis_msteams_v2_office_com_is_v1(self):
        self.assertFalse(_is_msteams_v2("https://tenant.webhook.office.com/webhookb2/abc123"))

    def testis_msteams_v2_subdomain_office_com_is_v1(self):
        self.assertFalse(_is_msteams_v2("https://contoso.webhook.office.com/webhookb2/xyz"))

    def testis_msteams_v2_bare_webhook_office_com_is_v1(self):
        self.assertFalse(_is_msteams_v2("https://webhook.office.com/webhookb2/test"))

    def testis_msteams_v2_power_automate_is_v2(self):
        self.assertTrue(
            _is_msteams_v2("https://prod-42.westeurope.logic.azure.com/workflows/abc/triggers/manual/paths/invoke")
        )

    def testis_msteams_v2_generic_https_is_v2(self):
        self.assertTrue(_is_msteams_v2("https://hooks.example.org/webhook"))

    def testis_msteams_v2_empty_string_is_v2(self):
        self.assertTrue(_is_msteams_v2(""))

    def testis_msteams_v2_invalid_url_is_v2(self):
        self.assertTrue(_is_msteams_v2("not-a-url"))

    # --- _get_first_name ---

    @patch("application.notifications.services.send_notifications_base.get_user_by_email")
    def test_get_user_first_name_no_user(self, mock_get_user):
        mock_get_user.return_value = None
        self.assertEqual("", _get_first_name("test@example.com"))
        mock_get_user.assert_called_once_with("test@example.com")

    @patch("application.notifications.services.send_notifications_base.get_user_by_email")
    def test_get_user_first_name_no_first_name(self, mock_get_user):
        mock_get_user.return_value = self.user_internal
        self.assertEqual("", _get_first_name("test@example.com"))
        mock_get_user.assert_called_once_with("test@example.com")

    @patch("application.notifications.services.send_notifications_base.get_user_by_email")
    def test_get_user_first_name_success(self, mock_get_user):
        mock_get_user.return_value = self.user_internal
        self.user_internal.first_name = "first_name"
        self.assertEqual(" first_name", _get_first_name("test@example.com"))
        mock_get_user.assert_called_once_with("test@example.com")

    # --- _get_notification_email_to ---

    def test_notification_email_to_product_email_to(self):
        self.product_1.notification_email_to = "test@example.com"
        self.assertEqual("test@example.com", _get_notification_email_to(self.product_1))

    def test_notification_email_to_product_group_email_to(self):
        self.product_group_1.notification_email_to = "test@example.com"
        self.product_1.product_group = self.product_group_1
        self.assertEqual("test@example.com", _get_notification_email_to(self.product_1))

    def test_notification_email_to_product_group_email_to_empty(self):
        self.product_1.product_group = self.product_group_1
        self.assertEqual(None, _get_notification_email_to(self.product_1))

    def test_notification_email_to_product_email_to_empty(self):
        self.assertEqual(None, _get_notification_email_to(self.product_1))

    # --- _get_notification_ms_teams_webhook ---

    def test_get_notification_ms_teams_webhook_product_webhook(self):
        self.product_1.notification_ms_teams_webhook = "test@example.com"
        self.assertEqual("test@example.com", _get_notification_ms_teams_webhook(self.product_1))

    def test_get_notification_ms_teams_webhook_product_group_webhook(self):
        self.product_group_1.notification_ms_teams_webhook = "test@example.com"
        self.product_1.product_group = self.product_group_1
        self.assertEqual("test@example.com", _get_notification_ms_teams_webhook(self.product_1))

    def test_get_notification_ms_teams_webhook_product_group_webhook_empty(self):
        self.product_1.product_group = self.product_group_1
        self.assertEqual(None, _get_notification_ms_teams_webhook(self.product_1))

    def test_get_notification_ms_teams_webhook_product_webhook_empty(self):
        self.assertEqual(None, _get_notification_ms_teams_webhook(self.product_1))

    # --- _get_notification_slack_webhook ---

    def test_get_notification_slack_webhook_product_webhook(self):
        self.product_1.notification_slack_webhook = "test@example.com"
        self.assertEqual("test@example.com", _get_notification_slack_webhook(self.product_1))

    def test_get_notification_slack_webhook_product_group_webhook(self):
        self.product_group_1.notification_slack_webhook = "test@example.com"
        self.product_1.product_group = self.product_group_1
        self.assertEqual("test@example.com", _get_notification_slack_webhook(self.product_1))

    def test_get_notification_slack_webhook_product_group_webhook_empty(self):
        self.product_1.product_group = self.product_group_1
        self.assertEqual(None, _get_notification_slack_webhook(self.product_1))

    def test_get_notification_slack_webhook_product_webhook_empty(self):
        self.assertEqual(None, _get_notification_slack_webhook(self.product_1))

    # --- templates of the user specific notifications ---

    def test_create_notification_message_assessment_approval_webhooks(self):
        """The rendered message is posted as the raw body of the request, so it has to be valid JSON."""
        self.observation_1.title = 'observation "1"'
        self.observation_log_1.comment = 'back\\slash and "quotes"'

        for template in (
            "msteams/assessment_approval.tpl",
            "msteams_v2/assessment_approval.tpl",
            "slack/assessment_approval.tpl",
        ):
            with self.subTest(template=template):
                message = _create_notification_message(
                    template,
                    observation=self.observation_1,
                    observation_log=self.observation_log_1,
                    observation_log_url="observation_log_url",
                    first_line="Assessment needs approval",
                )

                self.assertIsNotNone(message)
                json.loads(message)
                self.assertIn("Assessment needs approval", message)
                self.assertIn("observation_log_url", message)

    def test_create_notification_message_product_rule_webhooks(self):
        self.product_rule_1.new_severity = Severity.SEVERITY_HIGH
        self.product_rule_1.new_status = Status.STATUS_OPEN

        for template in (
            "msteams/product_rule.tpl",
            "msteams_v2/product_rule.tpl",
            "slack/product_rule.tpl",
        ):
            with self.subTest(template=template):
                message = _create_notification_message(
                    template,
                    rule=self.product_rule_1,
                    rule_url="rule_url",
                    first_line="Product rule needs approval",
                )

                self.assertIsNotNone(message)
                json.loads(message)
                self.assertIn("Product rule needs approval", message)
                self.assertIn("rule_url", message)
                self.assertIn("rule_1", message)

    # --- send_user_notification ---

    def _get_user(self, **kwargs) -> User:
        return User(id=10, username="jane@example.com", email="jane@example.com", full_name="Jane Doe", **kwargs)

    def _get_settings(self, email_from: str = "secobserve@example.com") -> Settings:
        settings = Settings()
        settings.email_from = email_from
        return settings

    @patch("application.notifications.services.send_notifications_base.send_slack_notification")
    @patch("application.notifications.services.send_notifications_base.send_msteams_notification")
    @patch("application.notifications.services.send_notifications_base.send_email_notification")
    def test_send_user_notification_email_only(self, mock_email, mock_msteams, mock_slack):
        send_user_notification(self._get_user(), self._get_settings(), "subject", "observation", key="value")

        mock_email.assert_called_once_with("jane@example.com", "subject", "email/observation.tpl", key="value")
        mock_msteams.assert_not_called()
        mock_slack.assert_not_called()

    @patch("application.notifications.services.send_notifications_base.send_email_notification")
    def test_send_user_notification_without_email_from(self, mock_email):
        send_user_notification(self._get_user(), self._get_settings(email_from=""), "subject", "observation")

        mock_email.assert_not_called()

    @patch("application.notifications.services.send_notifications_base.send_email_notification")
    def test_send_user_notification_email_already_notified(self, mock_email):
        send_user_notification(
            self._get_user(),
            self._get_settings(),
            "subject",
            "observation",
            notified_email_addresses={"jane@example.com"},
        )

        mock_email.assert_not_called()

    @patch("application.notifications.services.send_notifications_base.send_slack_notification")
    def test_send_user_notification_slack_already_notified(self, mock_slack):
        user = self._get_user(notification_slack_active=True, notification_slack_webhook="https://example.com/slack")

        send_user_notification(
            user,
            self._get_settings(email_from=""),
            "subject",
            "observation",
            notified_webhooks={"https://example.com/slack"},
        )

        mock_slack.assert_not_called()

    @patch("application.notifications.services.send_notifications_base.logger.error")
    @patch("application.notifications.services.send_notifications_base.send_slack_notification")
    def test_send_user_notification_webhook_exception_is_logged(self, mock_slack, mock_logging):
        """One broken webhook must not stop the notifications of the other users."""
        mock_slack.side_effect = Exception("webhook is broken")
        user = self._get_user(notification_slack_active=True, notification_slack_webhook="https://example.com/slack")

        send_user_notification(user, self._get_settings(email_from=""), "subject", "observation")

        mock_slack.assert_called_once()
        mock_logging.assert_called_once()

    # --- every webhook template has to render as valid JSON ---

    def _get_template_contexts(self) -> dict:
        """A full and a sparse context per event. The sparse ones leave every optional field empty,
        which is what the conditional commas in the JSON templates have to survive."""
        self.observation_1.product = self.product_1
        self.observation_1.branch = self.branch_1
        self.observation_1.origin_service = self.service_1
        self.observation_1.vulnerability_id = "CVE-2024-1234"
        self.observation_1.origin_component_name_version = "django:5.1.8"
        self.observation_1.current_severity = Severity.SEVERITY_HIGH
        self.observation_1.current_status = Status.STATUS_OPEN
        self.observation_1.current_priority = 3
        self.observation_1.cvss4_score = Decimal("8.1")
        self.observation_1.cvss3_score = Decimal("7.5")
        self.observation_1.epss_score = Decimal("12.34")
        self.observation_1.scanner = "trivy"

        self.observation_log_1.priority_changed = True
        self.observation_log_1.vex_justification = "component_not_present"
        self.observation_log_1.comment = "looks fine"

        sparse_observation = Observation(
            title="observation_sparse",
            product=self.product_1,
            current_severity=Severity.SEVERITY_HIGH,
            current_status=Status.STATUS_OPEN,
        )
        sparse_log = Observation_Log(observation=sparse_observation)
        sparse_rule = Rule(name="rule_sparse", product=self.product_1)

        exception_context = {
            "exception_class": "builtins.Exception",
            "exception_message": "test_exception",
            "date_time": datetime(2022, 12, 31, 23, 59, 59),
            "exception_trace": "trace",
        }

        return {
            "observation": [
                {"observation": self.observation_1, "observation_url": "url", "first_line": "first line"},
                {"observation": sparse_observation, "observation_url": "url", "first_line": "first line"},
            ],
            "observation_title": [
                {"observation": self.observation_1, "url": "url", "first_line": "first line"},
                {"observation": sparse_observation, "url": "url", "first_line": "first line"},
            ],
            "assessment_approval": [
                {
                    "observation": self.observation_1,
                    "observation_log": self.observation_log_1,
                    "observation_log_url": "url",
                    "first_line": "first line",
                },
                {
                    "observation": sparse_observation,
                    "observation_log": sparse_log,
                    "observation_log_url": "url",
                    "first_line": "first line",
                },
            ],
            "product_rule": [
                {"rule": self.product_rule_1, "rule_url": "url", "first_line": "first line"},
                {"rule": sparse_rule, "rule_url": "url", "first_line": "first line"},
            ],
            "product_security_gate": [
                {"product": self.product_1, "security_gate_status": "Passed", "product_url": "url"},
            ],
            "exception": [exception_context],
            "task_exception": [
                {**exception_context, "function": "function", "arguments": "arguments", "user": self.user_internal},
            ],
            "test": [{}],
        }

    def test_all_webhook_templates_render_valid_json(self):
        templates = Path(settings_module.__file__).parent.parent.parent / "application/notifications/templates"
        contexts = self._get_template_contexts()
        checked = 0

        for channel in ("msteams", "msteams_v2", "slack"):
            for template in sorted((templates / channel).glob("*.tpl")):
                for context in contexts[template.stem]:
                    with self.subTest(template=f"{channel}/{template.stem}", context=context.get("observation")):
                        message = _create_notification_message(f"{channel}/{template.stem}.tpl", **context)
                        self.assertIsNotNone(message)
                        json.loads(message)
                        checked += 1

        # 3 channels * 8 templates, with a second context for the 4 templates that have optional fields
        self.assertEqual(36, checked)
