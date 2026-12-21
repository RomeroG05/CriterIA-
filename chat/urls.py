from django.urls import path

from . import views

app_name = "chat"
urlpatterns = [
    # `/` es siempre la presentación; el chat vive en /chat/ (al que lleva «Empezar a usar CriterIA»).
    path("", views.root, name="root"),
    path("chat/", views.home, name="home"),
    path("inicio/", views.landing, name="landing"),
    path("guia/", views.guide, name="guide"),
    path("c/<uuid:pk>/", views.conversation_detail, name="conversation"),
    path("c/<uuid:pk>/renombrar/", views.conversation_rename, name="rename"),
    path("c/<uuid:pk>/eliminar/", views.conversation_delete, name="delete"),
    path("c/<uuid:pk>/exportar.pdf", views.conversation_export, name="export"),
    path("recurso/<uuid:pk>/", views.asset_file, name="asset"),
    path("recurso/<uuid:pk>/eliminar/", views.asset_delete, name="asset_delete"),
    path("api/estado/", views.api_status, name="status"),
    path("api/chat/", views.api_chat, name="api_chat"),
    path("api/voz/", views.api_transcribe, name="transcribe"),
    path("api/voz/hablar/", views.api_speak, name="speak"),
    path("api/mensajes/<object_id:pk>/descartar/", views.api_discard_turn, name="discard"),
    path("api/mensajes/<object_id:pk>/valorar/", views.api_feedback, name="feedback"),
    path("api/valorar/<object_id:pk>/", views.api_guest_feedback, name="guest_feedback"),
    path("api/mensajes/<object_id:pk>/generar/<str:kind>/", views.api_generate, name="generate"),
]
