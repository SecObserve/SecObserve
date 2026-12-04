{
    "type": "message",
    "attachments": [
        {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "contentUrl": null,
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.2",
                "body": [
                    {
                        "type": "TextBlock",
                        "text": "{{ first_line|escapejs }}",
                        "weight": "bolder",
                        "size": "medium",
                        "wrap": true
                    },
                    {
                        "type": "FactSet",
                        "facts": [
                            {
                                "title": "Product:",
                                "value": "{{ rule.product.name|escapejs }}"
                            },
                            {
                                "title": "Rule:",
                                "value": "{{ rule.name|escapejs }}"
                            }{% if rule.description %},
                            {
                                "title": "Description:",
                                "value": "{{ rule.description|truncatechars:300|escapejs }}"
                            }{% endif %},
                            {
                                "title": "Type:",
                                "value": "{{ rule.type|escapejs }}"
                            }{% if rule.new_severity %},
                            {
                                "title": "New severity:",
                                "value": "**{{ rule.new_severity|escapejs }}**"
                            }{% endif %}{% if rule.new_status %},
                            {
                                "title": "New status:",
                                "value": "{{ rule.new_status|escapejs }}"
                            }{% endif %}{% if rule.user %},
                            {
                                "title": "Requested by:",
                                "value": "{{ rule.user.full_name|escapejs }}"
                            }{% endif %}
                        ]
                    }
                ],
                "actions": [
                    {
                        "type": "Action.OpenUrl",
                        "title": "Open rule",
                        "url": "{{ rule_url|escapejs }}"
                    }
                ]
            }
        }
    ]
}
