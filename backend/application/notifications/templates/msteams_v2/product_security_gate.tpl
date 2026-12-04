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
                        "text": "The security gate of product {{ product.name|escapejs }} changed to {{ security_gate_status|escapejs }}",
                        "weight": "bolder",
                        "size": "medium",
                        "color": "{% if security_gate_status == "Failed" %}attention{% elif security_gate_status == "Passed" %}good{% else %}default{% endif %}",
                        "wrap": true
                    }
                ],
                "actions": [
                    {
                        "type": "Action.OpenUrl",
                        "title": "Open product",
                        "url": "{{ product_url|escapejs }}"
                    }
                ]
            }
        }
    ]
}
