{% extends "email_html/_base.tpl" %}
{% load notification_filters %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">{{ first_line|bold_quoted }}.</p>
<table role="presentation" cellpadding="0" cellspacing="0" border="0">
{% include "email_html/_row.tpl" with label="Product" value=observation.product.name %}
{% if observation.branch %}{% include "email_html/_row.tpl" with label="Branch" value=observation.branch.name %}{% endif %}
{% if observation.origin_service %}{% include "email_html/_row.tpl" with label="Service" value=observation.origin_service.name %}{% endif %}
{% include "email_html/_row.tpl" with label="Title" value=observation.title link=observation_url %}
{% if observation.description %}{% include "email_html/_row.tpl" with label="Description" value=observation.description|truncatechars:300 %}{% endif %}
{% if observation.vulnerability_id %}{% include "email_html/_row.tpl" with label="Vulnerability ID" value=observation.vulnerability_id %}{% endif %}
{% if observation.origin_component_name_version %}{% include "email_html/_row.tpl" with label="Component" value=observation.origin_component_name_version %}{% endif %}
{% include "email_html/_row.tpl" with label="Severity" value=observation.current_severity strong=True %}
{% if observation.cvss4_score %}{% include "email_html/_row.tpl" with label="CVSS 4 score" value=observation.cvss4_score %}{% endif %}
{% if observation.cvss3_score %}{% include "email_html/_row.tpl" with label="CVSS 3 score" value=observation.cvss3_score %}{% endif %}
{% if observation.epss_score %}{% include "email_html/_row.tpl" with label="EPSS score (%)" value=observation.epss_score %}{% endif %}
{% include "email_html/_row.tpl" with label="Status" value=observation.current_status %}
{% if observation.current_priority %}{% include "email_html/_row.tpl" with label="Priority" value=observation.current_priority %}{% endif %}
{% if observation.scanner %}{% include "email_html/_row.tpl" with label="Scanner" value=observation.scanner %}{% endif %}
{% include "email_html/_row.tpl" with label="Created" value=observation.created|date:"Y-m-d H:i T" %}
{% include "email_html/_row.tpl" with label="Last changed" value=observation.last_observation_log|date:"Y-m-d H:i T" %}
</table>
{% endblock %}
