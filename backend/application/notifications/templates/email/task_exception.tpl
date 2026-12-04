{% autoescape off %}
Hello{{ first_name }},

Exception "{{ exception_class }}" has occurred in a background task.

Function:  {{ function }}
Arguments: {{ arguments }}
User:      {{ user.full_name }}
Message:   {{ exception_message }}
Timestamp: {{ date_time|date:"Y-m-d H:i:s T" }}

Trace:
{{ exception_trace }}

Regards,
SecObserve
{% endautoescape %}
