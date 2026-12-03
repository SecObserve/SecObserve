{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}*{{ first_line|slack_escape }}*

*Product:* {{ observation.product.name|slack_escape }}
{% if observation.branch %}*Branch:* {{ observation.branch.name|slack_escape }}
{% endif %}{% if observation.origin_service %}*Service:* {{ observation.origin_service.name|slack_escape }}
{% endif %}*Title:* <{{ observation_log_url }}|{{ observation.title|slack_escape }}>
{% if observation_log.severity %}*Severity:* *{{ observation_log.severity }}*
{% endif %}{% if observation_log.status %}*Status:* {{ observation_log.status }}
{% endif %}{% if observation_log.priority_changed %}*Priority:* {{ observation_log.priority }}
{% endif %}{% if observation_log.vex_justification %}*Justification:* {{ observation_log.vex_justification }}
{% endif %}{% if observation_log.comment %}*Comment:* {{ observation_log.comment|slack_escape }}
{% endif %}*Requested by:* {{ observation_log.user.full_name|slack_escape }}
*Requested at:* {{ observation_log.created|date:"Y-m-d H:i T" }}{% endfilter %}"
}{% endautoescape %}
