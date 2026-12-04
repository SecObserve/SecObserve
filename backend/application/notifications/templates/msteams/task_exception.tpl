{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "title": "Exception \"{{ exception_class|escapejs }}\" has occurred in a background task",
    "summary": "Exception {{ exception_class|escapejs }} has occurred",
    "sections": [{
        "facts": [{
            "name": "Function:",
            "value": "{{ function|escapejs }}"
        }, {
            "name": "Arguments:",
            "value": "{{ arguments|escapejs }}"
        }, {
            "name": "User:",
            "value": "{{ user.full_name|escapejs }}"
        }, {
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
