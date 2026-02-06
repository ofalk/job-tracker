from django.urls import path
from .views import (
    JobListView,
    JobCreateView,
    JobUpdateView,
    JobDeleteView,
    ParseUrlView,
    ParseStatusView,
    JobImportView,
    JobBulkDeleteView,
    JobCompareView,
)

app_name = "jobs"

urlpatterns = [
    path("", JobListView.as_view(), name="list"),
    path("add/", JobCreateView.as_view(), name="create"),
    path("import/", JobImportView.as_view(), name="import"),
    path("<int:pk>/edit/", JobUpdateView.as_view(), name="update"),
    path("<int:pk>/compare/", JobCompareView.as_view(), name="compare"),
    path("<int:pk>/delete/", JobDeleteView.as_view(), name="delete"),
    path("parse-url/", ParseUrlView.as_view(), name="parse_url"),
    path("parse-status/<str:task_id>/", ParseStatusView.as_view(), name="parse_status"),
    path("bulk-delete/", JobBulkDeleteView.as_view(), name="bulk_delete"),
]
