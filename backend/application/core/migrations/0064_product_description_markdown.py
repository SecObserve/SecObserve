from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        (
            "core",
            "0063_observation_origin_source_file_link",
        ),
    ]

    # The HTML to Markdown conversion of product descriptions has been removed
    # together with html-to-markdown, see upgrading.md (release 1.68.0).
    operations: list = []
