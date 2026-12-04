{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}*{{ first_line|slack_escape }}*

*Product:* {{ rule.product.name|slack_escape }}
*Rule:* <{{ rule_url }}|{{ rule.name|slack_escape }}>
{% if rule.description %}*Description:* {{ rule.description|truncatechars:300|slack_escape }}
{% endif %}*Type:* {{ rule.type }}
{% if rule.new_severity %}*New severity:* *{{ rule.new_severity }}*
{% endif %}{% if rule.new_status %}*New status:* {{ rule.new_status }}
{% endif %}{% if rule.user %}*Requested by:* {{ rule.user.full_name|slack_escape }}{% endif %}{% endfilter %}"
}{% endautoescape %}
