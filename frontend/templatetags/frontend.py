"""Puente entre las plantillas de Django y la interfaz React.

Las vistas no cambian: cada plantilla monta React y este módulo serializa, a partir del contexto que la vista ya
entrega (formulario, historial, documentos, mensajes…), los datos que necesita la página.
"""
import json
from functools import lru_cache

from django import template
from django.conf import settings
from django.middleware.csrf import get_token
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.translation import get_language
from django.utils.translation import gettext as _

register = template.Library()

# Mismos caracteres que escapa json_script, más los separadores de línea de JavaScript. El JSON va sin ensure_ascii
# para que el HTML conserve los acentos tal cual.
_ESCAPES = {ord("<"): "\\u003C", ord(">"): "\\u003E", ord("&"): "\\u0026", 0x2028: "\\u2028", 0x2029: "\\u2029"}


def _json_script(element_id: str, data) -> str:
    payload = json.dumps(data, ensure_ascii=False, default=str).translate(_ESCAPES)
    return format_html('<script type="application/json" id="{}">{}</script>', element_id, mark_safe(payload))


# ---------- Recursos de Vite ----------

@lru_cache(maxsize=4)
def _manifest(mtime: float) -> dict:
    with open(settings.VITE_MANIFEST, encoding="utf-8") as handle:
        return json.load(handle)


def _load_manifest() -> dict:
    try:
        return _manifest(settings.VITE_MANIFEST.stat().st_mtime)
    except FileNotFoundError as error:
        raise template.TemplateSyntaxError("Falta static/dist: compila la interfaz con `cd frontend && npm run build`.") from error


@register.simple_tag
def vite_assets(entry: str = "src/main.tsx"):
    dev = settings.VITE_DEV_SERVER
    if dev:
        preamble = (
            f'<script type="module">import RefreshRuntime from "{dev}/@react-refresh";'
            "RefreshRuntime.injectIntoGlobalHook(window);window.$RefreshReg$=()=>{};"
            "window.$RefreshSig$=()=>(type)=>type;window.__vite_plugin_react_preamble_installed__=true;</script>"
        )
        return mark_safe(
            preamble
            + format_html('<script type="module" src="{}/@vite/client"></script>', dev)
            + format_html('<script type="module" src="{}/{}"></script>', dev, entry)
        )

    manifest = _load_manifest()
    chunk = manifest[entry]
    css, preloads, seen = list(chunk.get("css", [])), [], set()

    def walk(name):  # dependencias estáticas: se precargan para no encadenar descargas
        for dep in manifest[name].get("imports", []):
            if dep in seen:
                continue
            seen.add(dep)
            preloads.append(manifest[dep]["file"])
            css.extend(manifest[dep].get("css", []))
            walk(dep)

    walk(entry)
    url = lambda path: static(f"dist/{path}")  # noqa: E731
    return mark_safe(
        format_html_join("", '<link rel="stylesheet" href="{}">', ((url(path),) for path in dict.fromkeys(css)))
        + format_html_join("", '<link rel="modulepreload" href="{}">', ((url(path),) for path in preloads))
        + format_html('<script type="module" src="{}"></script>', url(chunk["file"]))
    )


# ---------- Textos de la interfaz ----------

def ui_strings() -> dict:
    """Textos fijos de la interfaz. Los msgid son los mismos que usaban las plantillas, así que sus traducciones siguen."""
    return {
        "skip": _("Saltar al contenido"),
        "menu": _("Menú"),
        "openMenu": _("Abrir menú"),
        "closeMenu": _("Cerrar menú"),
        "newChat": _("Nueva consulta"),
        "principles": _("Principios éticos"),
        "explore": _("Explorar el corpus"),
        "privacy": _("Privacidad y límites"),
        "registerPrivacy": _("Con una cuenta guardamos tu nombre, tu correo y tus conversaciones para mostrarte tu historial; puedes borrar cada conversación cuando quieras. Todo se procesa en el servidor del proyecto, sin servicios externos."),
        "byKind": _("Por tipo de documento"),
        "byMedia": _("Por tipo de medio"),
        "byCountry": _("Por país"),
        "cases": _("Casos documentados"),
        "kindPrompt": _("¿Qué dicen los documentos de tipo «%(name)s» sobre "),
        "mediaPrompt": _("¿Qué dicen los documentos sobre «%(name)s» acerca de "),
        "countryPrompt": _("¿Qué dicen los documentos de «%(name)s» sobre "),
        "casesPrompt": _("¿Qué casos documentados hay sobre "),
        "searchLibrary": _("Buscar por título o autor"),
        "libraryCount": _("%(shown)s de %(total)s documentos"),
        "corpusUpdated": _("Corpus actualizado el %(date)s"),
        "history": _("Historial"),
        "searchHistory": _("Buscar conversación"),
        "noResults": _("Sin resultados"),
        "guestTitle": _("Estás como invitado."),
        "guestBody": _("Crea una cuenta para guardar tu historial y generar imagen y audio."),
        "createAccount": _("Crear cuenta"),
        "login": _("Iniciar sesión"),
        "library": _("Biblioteca"),
        "guide": _("Guía de uso"),
        "logout": _("Cerrar sesión"),
        "theme": _("Cambiar tema"),
        "language": _("Idioma"),
        "defaultTitle": _("Dilemas éticos en IA y comunicación"),
        "export": _("Exportar"),
        "hello": _("¡Hola! Soy CriterIA"),
        "tagline": _("Tu asistente para explorar dilemas éticos en inteligencia artificial, comunicación y periodismo."),
        "ask": _("¿Qué te gustaría hacer hoy?"),
        "modeCardA": _("Consultar conceptos"),
        "modeCardAText": _("Definiciones y principios, con su fuente en los PDF."),
        "modeCardB": _("Explorar casos"),
        "modeCardBText": _("Casos documentados, con resumen y fuente."),
        "modeCardC": _("Analizar dilemas"),
        "modeCardCText": _("Principios en tensión, alternativas y consecuencias."),
        "inputLabel": _("Escribe tu consulta"),
        "mode": _("Modo"),
        "dictate": _("Dictar por voz"),
        "talk": _("Hablar con CriterIA"),
        "send": _("Enviar"),
        "stop": _("Detener respuesta"),
        "guestNotice": _("Modo invitado: esta conversación no se guarda."),
        "disclaimer": _("Responde solo con los PDF del corpus y puede equivocarse: verifica siempre la fuente."),
        "source": _("Fuente"),
        "sourceFound": _("Fuente localizada en el corpus"),
        "close": _("Cerrar"),
        "prevPage": _("Página anterior"),
        "nextPage": _("Página siguiente"),
        "zoomOut": _("Reducir"),
        "zoomIn": _("Ampliar"),
        "openPdf": _("Abrir PDF"),
        "pageUnavailable": _("Esta página no está disponible en el servidor."),
        "makeCitation": _("Generar cita"),
        "voiceMode": _("Modo voz"),
        "interrupt": _("Interrumpir"),
        "endVoice": _("Terminar modo voz"),
        "renameAction": _("Renombrar"),
        "deleteAction": _("Eliminar"),
        "cannotUndo": _("Esta acción no se puede deshacer."),
        "cancel": _("Cancelar"),
        "save": _("Guardar cambios"),
        "toBottom": _("Ir al final"),
        "regenerate": _("Regenerar"),
        "fragmentsFound": _("%(n)s fragmentos encontrados"),
        "help": _("Ayuda"),
        "code": _("Código"),
        "cuyMute": _("Silenciar al cuy"),
        "stickers": _("Stickers"),
        "react": _("Reaccionar"),
        "removeReaction": _("Quitar reacción"),
        "yourReaction": _("Tu reacción"),
        "botReaction": _("Reacción de CriterIA"),
        "stickerQuick": _("Rápidas"),
        "stickerJoy": _("Alegría"),
        "stickerLove": _("Cariño"),
        "stickerCalm": _("Calma"),
        "stickerStudy": _("Estudio"),
        "stickerAlert": _("Avisos"),
        "hideCaptions": _("Ocultar subtítulos"),
        "showCaptions": _("Mostrar subtítulos"),
        "backToWriting": _("Volver al chat escrito"),
        "cuyUnmute": _("Activar la voz del cuy"),
        "showAll": _("Mostrar todo"),
        "showLess": _("Mostrar menos"),
        "slowAnswer": _("La IA local está tardando un poco más de lo normal…"),
        "institutional": _("Asistente ético institucional"),
        "enter": _("Entrar"),
        "noAccount": _("¿No tienes cuenta?"),
        "signUp": _("Regístrate"),
        "asGuest": _("Continuar como invitado"),
        "changePassword": _("Cambiar contraseña"),
        "backToProfile": _("Volver al perfil"),
        "myProfile": _("Mi perfil"),
        "backToChat": _("Volver al chat"),
        "registerLead": _("Con una cuenta tus conversaciones se guardan en tu historial. Solo tú puedes verlas."),
        "haveAccount": _("¿Ya tienes cuenta?"),
        "signIn": _("Inicia sesión"),
        "libraryTitle": _("Biblioteca del corpus"),
        "libraryLead": _("Estos son los únicos documentos que el asistente utiliza para responder. No realiza búsquedas en internet."),
        "pages": _("páginas"),
        "noDocuments": _("Todavía no hay documentos indexados."),
    }


# ---------- Datos de la página ----------

def _form(form) -> dict:
    fields = []
    for bound in form:
        widget = bound.field.widget.get_context(bound.html_name, bound.value(), bound.build_widget_attrs({}))["widget"]
        attrs = {k: v for k, v in widget["attrs"].items() if v not in (False, None)}
        item = {
            "name": bound.html_name,
            "id": bound.id_for_label or bound.auto_id,
            "label": str(bound.label),
            "type": getattr(bound.field.widget, "input_type", None) or ("textarea" if widget.get("template_name", "").endswith("textarea.html") else "text"),
            "value": "" if widget.get("value") is None else str(widget["value"]),
            "required": bound.field.required,
            "errors": [str(e) for e in bound.errors],
            "help": str(bound.help_text or ""),  # HTML del propio Django (validadores de contraseña)
            "attrs": {k: (v if isinstance(v, (bool, int)) else str(v)) for k, v in attrs.items() if k != "id"},
        }
        if "optgroups" in widget:
            item["type"] = "select"
            item["options"] = [{"value": str(o["value"]), "label": str(o["label"]), "selected": bool(o["selected"])}
                               for _group, options, _i in widget["optgroups"] for o in options]
        fields.append(item)
    return {"fields": fields, "errors": [str(e) for e in form.non_field_errors()]}


@register.simple_tag(takes_context=True)
def page_props(context, page: str):
    request = context["request"]
    user = context.get("user") or request.user
    language = (get_language() or "es")[:2]
    props = {
        "page": page,
        "lang": language,
        "languages": [{"code": code, "name": name} for code, name in settings.LANGUAGES],
        "path": request.get_full_path(),
        "csrf": get_token(request),
        "static": static(""),
        "user": {
            "authenticated": user.is_authenticated,
            "name": user.display_name if user.is_authenticated else "",
            "initials": user.initials if user.is_authenticated else "",
            "email": user.email if user.is_authenticated else "",
        },
        "urls": {
            "home": reverse("chat:home"),
            "landing": reverse("chat:landing"),
            "guide": reverse("chat:guide"),
            "library": reverse("corpus:library"),
            "login": reverse("accounts:login"),
            "register": reverse("accounts:register"),
            "logout": reverse("accounts:logout"),
            "profile": reverse("accounts:profile"),
            "password": reverse("accounts:password_change"),
            "setLanguage": reverse("set_language"),
        },
        "flash": [str(m) for m in context.get("messages", [])],
        "t": ui_strings(),
    }
    if "groups" in context:
        props["history"] = [
            {"label": str(group["label"]),
             "items": [{"id": str(c.id), "title": c.title, "url": reverse("chat:conversation", args=[c.id])} for c in group["items"]]}
            for group in context["groups"]
        ]
        props["principles"] = [str(p) for p in context.get("principles", [])]
    if "corpus" in context:
        props["corpus"] = context["corpus"]  # documentos, fecha de actualización y categorías (corpus/catalog.py)
    if context.get("form") is not None:
        props["form"] = _form(context["form"])
        props["next"] = context.get("next", "")
    if "documents" in context:
        props["documents"] = [
            {"id": str(d.id), "title": d.title, "authors": d.authors, "year": d.year, "pages": d.pages,
             "url": reverse("corpus:file", args=[d.id]), "kind": d.get_kind_display() if d.kind else "",
             "country": d.country, "media": d.media, "publisher": d.publisher}
            for d in context["documents"]
        ]
    return _json_script("page-props", props)
