{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "title": "Exception \"{{ exception_class|escapejs }}\" has occurred",
    "summary": "Exception \"{{ exception_class|escapejs }}\" has occurred",
    "sections": [{
        "facts": [{
            "name": "Message:",
            "value": "{{ exception_message|escapejs }}"
        }, {
            "name": "Timestamp:",
            "value": "{{ date_time|date:"Y-m-d H:i:s T"|escapejs }}"
        }, {
            "name": "Trace:",
            "value": "{{ exception_trace|escapejs }}"
        }],
        "markdown": true
    }]
}
