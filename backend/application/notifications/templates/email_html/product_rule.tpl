{% extends "email_html/_base.tpl" %}
{% load notification_filters %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">{{ first_line|bold_quoted }}.</p>
<table role="presentation" cellpadding="0" cellspacing="0" border="0">
{% include "email_html/_row.tpl" with label="Product" value=rule.product.name %}
{% include "email_html/_row.tpl" with label="Rule" value=rule.name link=rule_url %}
{% if rule.description %}{% include "email_html/_row.tpl" with label="Description" value=rule.description|truncatechars:300 %}{% endif %}
{% include "email_html/_row.tpl" with label="Type" value=rule.type %}
{% if rule.new_severity %}{% include "email_html/_row.tpl" with label="New severity" value=rule.new_severity strong=True %}{% endif %}
{% if rule.new_status %}{% include "email_html/_row.tpl" with label="New status" value=rule.new_status %}{% endif %}
{% if rule.user %}{% include "email_html/_row.tpl" with label="Requested by" value=rule.user.full_name %}{% endif %}
</table>
{% endblock %}
