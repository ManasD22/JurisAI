from django.urls import path

from .views import (
    DownloadDraftDocxAPIView,
    DraftDetailAPIView,
    ExportDocxAPIView,
    ExportPDFAPIView,
    GenerateDocumentAPIView,
    RecentDraftsAPIView,
    TemplatesAPIView,
)

urlpatterns = [
    path("templates/", TemplatesAPIView.as_view()),
    path("generate/", GenerateDocumentAPIView.as_view()),
    path("drafts/", RecentDraftsAPIView.as_view()),
    path("drafts/<int:draft_id>/", DraftDetailAPIView.as_view()),                  # GET + PATCH
    path("drafts/<int:draft_id>/download/", DownloadDraftDocxAPIView.as_view()),   # DOCX
    path("export/", ExportPDFAPIView.as_view()),
    path("export/docx/", ExportDocxAPIView.as_view()),
]
