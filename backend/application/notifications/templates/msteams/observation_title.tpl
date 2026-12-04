{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "title": "{{ first_line|escapejs }}",
    "summary": "{{ first_line|escapejs }}",
    "sections": [{
        "facts": [{
            "name": "Title:",
            "value": "{{ observation.title|escapejs }}"
        }, {
            "name": "Severity:",
            "value": "**{{ observation.current_severity|escapejs }}**"
        }, {
            "name": "Status:",
            "value": "{{ observation.current_status|escapejs }}"
        }{% if observation.current_priority %}, {
            "name": "Priority:",
            "value": "{{ observation.current_priority|escapejs }}"
        }{% endif %}, {
            "name": "Created:",
            "value": "{{ observation.created|date:"Y-m-d H:i T"|escapejs }}"
        }, {
            "name": "Last changed:",
            "value": "{{ observation.last_observation_log|date:"Y-m-d H:i T"|escapejs }}"
        }],
        "markdown": true
    }],
    "potentialAction": [
        {
            "@type": "OpenUri",
            "name": "Open observation",
            "targets": [
                {
                    "os": "default",
                    "uri": "{{ url|escapejs }}"
                }
            ]
        }
    ]
}
