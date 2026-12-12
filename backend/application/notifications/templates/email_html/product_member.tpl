{% extends "email_html/_base.tpl" %}
{% block content %}<p style="margin:0 0 16px;">Hello{{ first_name }},</p>
<p style="margin:0 0 16px;">{% if added_by %}{{ added_by }} added you{% else %}You were added{% endif %} to the {{ product_kind }} <a href="{{ url }}" style="color:#1f5fa8;">{{ product_name }}</a> as <strong>{{ role_name }}</strong>.</p>
{% endblock %}
