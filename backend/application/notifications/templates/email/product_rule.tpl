{% autoescape off %}
Hello{{ first_name }},

{{ first_line }}.

Product:       {{ rule.product.name }}
Rule:          {{ rule.name }}
{% if rule.description %}Description:   {{ rule.description|truncatechars:300 }}
{% endif %}Type:          {{ rule.type }}
{% if rule.new_severity %}New severity:  {{ rule.new_severity }}
{% endif %}{% if rule.new_status %}New status:    {{ rule.new_status }}
{% endif %}{% if rule.user %}Requested by:  {{ rule.user.full_name }}
{% endif %}URL:           {{ rule_url }}

Regards,
SecObserve
{% endautoescape %}
