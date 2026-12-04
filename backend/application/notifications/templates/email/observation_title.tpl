{% autoescape off %}
Hello{{ first_name }},

{{ first_line }}.

Title:        {{ observation.title }}
Severity:     {{ observation.current_severity }}
Status:       {{ observation.current_status }}
{% if observation.current_priority %}Priority:     {{ observation.current_priority }}
{% endif %}Created:      {{ observation.created|date:"Y-m-d H:i T" }}
Last changed: {{ observation.last_observation_log|date:"Y-m-d H:i T" }}
URL:          {{ url }}

Regards,
SecObserve
{% endautoescape %}
