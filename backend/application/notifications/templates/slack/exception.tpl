{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}*Exception "{{ exception_class|slack_escape }}" has occurred*

*Message:* {{ exception_message|slack_escape }}
*Timestamp:* {{ date_time|date:"Y-m-d H:i:s T" }}
*Trace:*
```{{ exception_trace|slack_escape }}```{% endfilter %}"
}{% endautoescape %}
