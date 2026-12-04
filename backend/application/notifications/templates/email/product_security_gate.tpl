{% autoescape off %}
Hello{{ first_name }},

The security gate of product {{ product.name }} changed to {{ security_gate_status }}.

URL: {{ product_url }}

Regards,
SecObserve
{% endautoescape %}
