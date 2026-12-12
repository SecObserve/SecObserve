{% autoescape off %}
Hello,

{% if invited_by %}{{ invited_by }} invited you{% else %}You are invited{% endif %} to the {{ product_kind }} {{ product_name }} as {{ role_name }}.
{% if oidc_enabled %}You become a member when you log in to SecObserve for the first time.{% else %}Contact your SecObserve administrator to get a user account for this email address.
You become a member as soon as the account exists.{% endif %}
The invitation is valid until {{ expires_at|date:"Y-m-d H:i T" }}.

URL: {{ url }}

Regards,
SecObserve
{% endautoescape %}
