class Report_Entity:
    # Same names as the API resources, the frontend uses them for the column lists
    ENTITY_OBSERVATIONS = "observations"
    ENTITY_LICENSE_COMPONENTS = "license_components"

    ENTITY_CHOICES = [
        (ENTITY_OBSERVATIONS, "Observations"),
        (ENTITY_LICENSE_COMPONENTS, "License components"),
    ]


class Report_Format:
    FORMAT_CSV = "CSV"
    FORMAT_EXCEL = "Excel"

    FORMAT_CHOICES = [
        (FORMAT_CSV, FORMAT_CSV),
        (FORMAT_EXCEL, FORMAT_EXCEL),
    ]
