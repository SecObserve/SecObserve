{% extends "email_html/_base.tpl" %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">The security gate of product <a href="{{ product_url }}" style="color:#1f5fa8;">{{ product.name }}</a> changed to <strong style="color:{% if security_gate_status == "Failed" %}#b42318{% elif security_gate_status == "Passed" %}#1d7a4a{% else %}#18202b{% endif %};">{{ security_gate_status }}</strong>.</p>
{% endblock %}
