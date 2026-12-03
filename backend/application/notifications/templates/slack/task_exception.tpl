{% load notification_filters %}{% autoescape off %}{
	"type": "mrkdwn",
	"text": "{% filter escapejs %}*Exception "{{ exception_class|slack_escape }}" has occurred in a background task*

*Function:* {{ function|slack_escape }}
*Arguments:* {{ arguments|slack_escape }}
*User:* {{ user.full_name|slack_escape }}
*Message:* {{ exception_message|slack_escape }}
*Timestamp:* {{ date_time|date:"Y-m-d H:i:s T" }}
*Trace:*
```{{ exception_trace|slack_escape }}```{% endfilter %}"
}{% endautoescape %}
