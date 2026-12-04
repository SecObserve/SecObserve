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
                        "text": "Exception \"{{ exception_class|escapejs }}\" has occurred",
                        "weight": "bolder",
                        "size": "medium",
                        "wrap": true
                    },
                    {
                        "type": "FactSet",
                        "facts": [
                            {
                                "title": "Message:",
                                "value": "{{ exception_message|escapejs }}"
                            },
                            {
                                "title": "Timestamp:",
                                "value": "{{ date_time|date:"Y-m-d H:i:s T"|escapejs }}"
                            },
                            {
                                "title": "Trace:",
                                "value": "{{ exception_trace|escapejs }}"
                            }
                        ]
                    }
                ]
            }
        }
    ]
}
