from django.db.models import (
    CASCADE,
    CharField,
    DateTimeField,
    ForeignKey,
    JSONField,
    ManyToManyField,
    Model,
)

from application.access_control.models import Authorization_Group, User
from application.reports.types import Report_Entity, Report_Format


class Report(Model):
    user = ForeignKey(User, on_delete=CASCADE, related_name="+")
    name = CharField(max_length=255)
    entity = CharField(max_length=32, choices=Report_Entity.ENTITY_CHOICES)
    # Query string of the list, with filters and ordering, e.g. "current_status=Open&ordering=-numerical_severity"
    query = CharField(max_length=4096, blank=True)
    # Fields of the export columns, all columns when empty
    columns = JSONField(default=list, blank=True)
    format = CharField(max_length=8, choices=Report_Format.FORMAT_CHOICES, default=Report_Format.FORMAT_EXCEL)
    # Users who may see and run the report, only the owner may change it
    shared_with = ManyToManyField(User, related_name="+", blank=True)
    shared_with_authorization_groups = ManyToManyField(Authorization_Group, related_name="+", blank=True)
    created = DateTimeField(auto_now_add=True)
    modified = DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "name")

    def __str__(self) -> str:
        return self.name
