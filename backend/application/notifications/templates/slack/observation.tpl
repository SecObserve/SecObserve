{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}*{{ first_line|slack_escape }}*

*Product:* {{ observation.product.name|slack_escape }}
{% if observation.branch %}*Branch:* {{ observation.branch.name|slack_escape }}
{% endif %}{% if observation.origin_service %}*Service:* {{ observation.origin_service.name|slack_escape }}
{% endif %}*Title:* <{{ observation_url }}|{{ observation.title|slack_escape }}>
{% if observation.description %}*Description:* {{ observation.description|truncatechars:300|slack_escape }}
{% endif %}{% if observation.vulnerability_id %}*Vulnerability ID:* {{ observation.vulnerability_id|slack_escape }}
{% endif %}{% if observation.origin_component_name_version %}*Component:* {{ observation.origin_component_name_version|slack_escape }}
{% endif %}*Severity:* *{{ observation.current_severity }}*
{% if observation.cvss4_score %}*CVSS 4 score:* {{ observation.cvss4_score }}
{% endif %}{% if observation.cvss3_score %}*CVSS 3 score:* {{ observation.cvss3_score }}
{% endif %}{% if observation.epss_score %}*EPSS score (%):* {{ observation.epss_score }}
{% endif %}*Status:* {{ observation.current_status }}
{% if observation.current_priority %}*Priority:* {{ observation.current_priority }}
{% endif %}{% if observation.scanner %}*Scanner:* {{ observation.scanner|slack_escape }}
{% endif %}*Created:* {{ observation.created|date:"Y-m-d H:i T" }}
*Last changed:* {{ observation.last_observation_log|date:"Y-m-d H:i T" }}{% endfilter %}"
}{% endautoescape %}
