{% autoescape off %}
Hello{{ first_name }},

{% if added_by %}{{ added_by }} added you{% else %}You were added{% endif %} to the {{ product_kind }} {{ product_name }} as {{ role_name }}.

URL: {{ url }}

Regards,
SecObserve
{% endautoescape %}
