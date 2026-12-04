{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "title": "{{ first_line|escapejs }}",
    "summary": "{{ first_line|escapejs }}",
    "sections": [{
        "facts": [{
            "name": "Product:",
            "value": "{{ rule.product.name|escapejs }}"
        }, {
            "name": "Rule:",
            "value": "{{ rule.name|escapejs }}"
        }{% if rule.description %}, {
            "name": "Description:",
            "value": "{{ rule.description|truncatechars:300|escapejs }}"
        }{% endif %}, {
            "name": "Type:",
            "value": "{{ rule.type|escapejs }}"
        }{% if rule.new_severity %}, {
            "name": "New severity:",
            "value": "**{{ rule.new_severity|escapejs }}**"
        }{% endif %}{% if rule.new_status %}, {
            "name": "New status:",
            "value": "{{ rule.new_status|escapejs }}"
        }{% endif %}{% if rule.user %}, {
            "name": "Requested by:",
            "value": "{{ rule.user.full_name|escapejs }}"
        }{% endif %}],
        "markdown": true
    }],
    "potentialAction": [
        {
            "@type": "OpenUri",
            "name": "Open rule",
            "targets": [
                {
                    "os": "default",
                    "uri": "{{ rule_url|escapejs }}"
                }
            ]
        }
    ]
}
