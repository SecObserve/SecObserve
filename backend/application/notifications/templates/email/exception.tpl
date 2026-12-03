{% autoescape off %}
Hello{{ first_name }},

Exception "{{ exception_class }}" has occurred.

Message:   {{ exception_message }}
Timestamp: {{ date_time|date:"Y-m-d H:i:s T" }}

Trace:
{{ exception_trace }}

Regards,
SecObserve
{% endautoescape %}
