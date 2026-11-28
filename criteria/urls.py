from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("cuenta/", include("accounts.urls")),
    path("corpus/", include("corpus.urls")),
    path("", include("chat.urls")),
]

# Errores con el mismo formato JSON en la API; las páginas conservan las de Django (chat/api.py).
handler400 = "chat.api.bad_request"
handler403 = "chat.api.permission_denied"
handler404 = "chat.api.not_found"
handler500 = "chat.api.server_error"
