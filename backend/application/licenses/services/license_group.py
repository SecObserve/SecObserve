from json import loads

import requests

from application.commons.services.offline_data import get_offline_data_path
from application.licenses.models import License, License_Group, License_Group_Member
from application.licenses.services.license_scancode import enrich_licenses_from_scancode


def copy_license_group(source_license_group: License_Group, name: str) -> License_Group:
    new_license_group = License_Group.objects.create(
        name=name, description=source_license_group.description, is_public=source_license_group.is_public
    )

    new_license_group.licenses.set(source_license_group.licenses.all())

    members = License_Group_Member.objects.filter(license_group=source_license_group)
    for member in members:
        License_Group_Member.objects.update_or_create(
            license_group=new_license_group, user=member.user, is_manager=member.is_manager
        )

    return new_license_group


def import_scancode_licensedb(enrich_licenses: bool = True) -> str:
    category_licenses: dict[str, list[License]] = {}

    path = get_offline_data_path("scancode-licensedb/index.json")
    if path:
        content = path.read_bytes()
    else:
        response = requests.get("https://scancode-licensedb.aboutcode.org/index.json", timeout=60, stream=True)
        response.raise_for_status()
        content = response.content
    data = loads(content)

    for db_license in data:
        category = db_license.get("category")
        spdx_license_key = db_license.get("spdx_license_key")
        other_spdx_license_keys = db_license.get("other_spdx_license_keys", [])

        if category and spdx_license_key:
            for license_key in [spdx_license_key] + other_spdx_license_keys:
                spdx_license = License.objects.filter(spdx_id=license_key).first()
                if spdx_license:
                    category_licenses.setdefault(category, []).append(spdx_license)

    for category, licenses in category_licenses.items():
        license_group, _ = License_Group.objects.get_or_create(
            name=f"{category} (ScanCode LicenseDB)",
            defaults={
                "description": "**Do not edit!** "
                + "Imported from [ScanCode LicenseDB](https://scancode-licensedb.aboutcode.org/) "
                + "under the CC-BY-4.0 license and updated every 24 hours.",
                "is_public": True,
            },
        )
        # Only the differences are written, so that the audit trail records only licenses that changed their group
        license_group.licenses.set(licenses)

    message = "License Groups from ScanCode LicenseDB imported"
    if enrich_licenses:
        message += "\n" + enrich_licenses_from_scancode(data)
    return message
