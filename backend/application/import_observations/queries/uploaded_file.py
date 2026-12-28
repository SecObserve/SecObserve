from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_product_ids
from application.import_observations.models import Uploaded_File


def get_uploaded_files() -> QuerySet[Uploaded_File]:
    user = get_current_user()

    if user is None:
        return Uploaded_File.objects.none()

    uploaded_files = Uploaded_File.objects.all().order_by("-created", "-id")

    # Superusers also see the files of deleted products
    if not user.is_superuser:
        uploaded_files = uploaded_files.filter(product_id__in=get_product_ids())

    return uploaded_files
