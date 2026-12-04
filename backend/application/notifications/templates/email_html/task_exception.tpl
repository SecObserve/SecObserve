{% extends "email_html/_base.tpl" %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">Exception <strong>"{{ exception_class }}"</strong> has occurred in a background task.</p>
<table role="presentation" cellpadding="0" cellspacing="0" border="0">
{% include "email_html/_row.tpl" with label="Function" value=function %}
{% include "email_html/_row.tpl" with label="Arguments" value=arguments %}
{% include "email_html/_row.tpl" with label="User" value=user.full_name %}
{% include "email_html/_row.tpl" with label="Message" value=exception_message %}
{% include "email_html/_row.tpl" with label="Timestamp" value=date_time|date:"Y-m-d H:i:s T" %}
</table>
<p style="margin:16px 0 0;font-weight:bold;">Trace</p>
<pre style="margin:4px 0 0;padding:12px;background-color:#f4f6f8;border:1px solid #d9dfe7;border-radius:4px;font-family:Consolas,Menlo,monospace;font-size:12px;white-space:pre-wrap;">{{ exception_trace }}</pre>
{% endblock %}
