{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}*{{ first_line|slack_escape }}*

*Title:* <{{ url }}|{{ observation.title|slack_escape }}>
*Severity:* *{{ observation.current_severity }}*
*Status:* {{ observation.current_status }}
{% if observation.current_priority %}*Priority:* {{ observation.current_priority }}
{% endif %}*Created:* {{ observation.created|date:"Y-m-d H:i T" }}
*Last changed:* {{ observation.last_observation_log|date:"Y-m-d H:i T" }}{% endfilter %}"
}{% endautoescape %}
