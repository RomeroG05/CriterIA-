from django.urls import path

from . import views

app_name = "corpus"
urlpatterns = [
    path("", views.library, name="library"),
    path("<object_id:pk>/archivo/", views.document_file, name="file"),
    path("<object_id:pk>/pagina/<int:page>.jpg", views.page_image, name="page"),
    path("fuente/<object_id:chunk_id>/", views.source_detail, name="source"),
]
