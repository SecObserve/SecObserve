{% extends "email_html/_base.tpl" %}
{% block content %}<p style="margin:0 0 16px;">Hello,</p>
<p style="margin:0 0 16px;">{% if invited_by %}{{ invited_by }} invited you{% else %}You are invited{% endif %} to the {{ product_kind }} <a href="{{ url }}" style="color:#1f5fa8;">{{ product_name }}</a> as <strong>{{ role_name }}</strong>.</p>
<p style="margin:0 0 16px;">{% if oidc_enabled %}You become a member when you log in to SecObserve for the first time.{% else %}Contact your SecObserve administrator to get a user account for this email address.<br>You become a member as soon as the account exists.{% endif %}<br>The invitation is valid until {{ expires_at|date:"Y-m-d H:i T" }}.</p>
{% endblock %}
