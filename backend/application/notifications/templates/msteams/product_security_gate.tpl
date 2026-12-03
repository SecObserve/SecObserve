{
    "@type": "MessageCard",
    "@context": "https://schema.org/extensions",
    "themeColor": "{% if security_gate_status == "Failed" %}D13438{% elif security_gate_status == "Passed" %}107C10{% else %}8A8886{% endif %}",
    "title": "The security gate of product {{ product.name|escapejs }} changed to {{ security_gate_status|escapejs }}",
    "summary": "The security gate of product {{ product.name|escapejs }} changed to {{ security_gate_status|escapejs }}",
    "potentialAction": [
        {
            "@type": "OpenUri",
            "name": "Open product",
            "targets": [
                {
                    "os": "default",
                    "uri": "{{ product_url|escapejs }}"
                }
            ]
        }
    ]
}
