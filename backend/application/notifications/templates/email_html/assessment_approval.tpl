{% extends "email_html/_base.tpl" %}
{% load notification_filters %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">{{ first_line|bold_quoted }}.</p>
<table role="presentation" cellpadding="0" cellspacing="0" border="0">
{% include "email_html/_row.tpl" with label="Product" value=observation.product.name %}
{% if observation.branch %}{% include "email_html/_row.tpl" with label="Branch" value=observation.branch.name %}{% endif %}
{% if observation.origin_service %}{% include "email_html/_row.tpl" with label="Service" value=observation.origin_service.name %}{% endif %}
{% include "email_html/_row.tpl" with label="Title" value=observation.title link=observation_log_url %}
{% if observation_log.severity %}{% include "email_html/_row.tpl" with label="Severity" value=observation_log.severity strong=True %}{% endif %}
{% if observation_log.status %}{% include "email_html/_row.tpl" with label="Status" value=observation_log.status %}{% endif %}
{% if observation_log.priority_changed %}{% include "email_html/_row.tpl" with label="Priority" value=observation_log.priority %}{% endif %}
{% if observation_log.vex_justification %}{% include "email_html/_row.tpl" with label="Justification" value=observation_log.vex_justification %}{% endif %}
{% if observation_log.comment %}{% include "email_html/_row.tpl" with label="Comment" value=observation_log.comment %}{% endif %}
{% include "email_html/_row.tpl" with label="Requested by" value=observation_log.user.full_name %}
{% include "email_html/_row.tpl" with label="Requested at" value=observation_log.created|date:"Y-m-d H:i T" %}
</table>
{% endblock %}
