{% extends "email_html/_base.tpl" %}
{% load notification_filters %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">{{ first_line|bold_quoted }}.</p>
<table role="presentation" cellpadding="0" cellspacing="0" border="0">
{% include "email_html/_row.tpl" with label="Title" value=observation.title link=url %}
{% include "email_html/_row.tpl" with label="Severity" value=observation.current_severity strong=True %}
{% include "email_html/_row.tpl" with label="Status" value=observation.current_status %}
{% if observation.current_priority %}{% include "email_html/_row.tpl" with label="Priority" value=observation.current_priority %}{% endif %}
{% include "email_html/_row.tpl" with label="Created" value=observation.created|date:"Y-m-d H:i T" %}
{% include "email_html/_row.tpl" with label="Last changed" value=observation.last_observation_log|date:"Y-m-d H:i T" %}
</table>
{% endblock %}
