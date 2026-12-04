{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}The security gate of product <{{ product_url }}|{{ product.name|slack_escape }}> changed to *{{ security_gate_status }}*{% endfilter %}"
}{% endautoescape %}
