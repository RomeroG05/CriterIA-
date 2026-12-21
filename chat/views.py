import hmac
import json
import logging
import re
import tempfile
import uuid
from collections import OrderedDict
from datetime import date, timedelta

import ollama
from bson import ObjectId
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db.models import Q
from django.http import FileResponse, HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from corpus import catalog
from corpus.models import Chunk, Document
from criteria import mongo

from . import export, media, metrics, pipeline, speech, texts, visuals
from .api import api_login_required, json_error, parse_json
from .models import Citation, Conversation, GeneratedAsset, Message, Mode, PipelineMetric

log = logging.getLogger(__name__)
MAX_MESSAGE = 2000
MAX_AUDIO_BYTES = 15 * 1024 * 1024
S = Message.Status
# Mensajes recientes que llegan al flujo (pregunta y respuesta cuentan por separado). Cada llamada al modelo toma
# de ellos lo que cabe en su presupuesto de tokens y resume lo anterior (chat/memory.py); además sirven para
# encontrar la pregunta original tras una cadena de pedidos («en inglés», «más simple», «en español»…).
HISTORY_MESSAGES = 60
# Respuestas que aportan contexto a la conversación: las fundamentadas y la charla (para seguir el hilo de un chiste).
_CONTEXT_STATUSES = {S.ANSWER, S.SOCIAL}
_OBJECT_ID = re.compile(r"^[0-9a-f]{24}$")


def client_ip(request) -> str:
    """IP del cliente. Detrás de un proxy, la de la cabecera TRUSTED_PROXY_HEADER: su última dirección es la que
    añadió nuestro proxy; las anteriores las envía el propio cliente y podría inventarlas para saltarse el límite."""
    if settings.TRUSTED_PROXY_HEADER:
        forwarded = [part.strip() for part in request.META.get(settings.TRUSTED_PROXY_HEADER, "").split(",")]
        if forwarded[-1]:
            return forwarded[-1]
    return request.META.get("REMOTE_ADDR", "?")


def _allowed(request, scope: str, limit: int, window: int = 600) -> bool:
    who = request.user.pk if request.user.is_authenticated else client_ip(request)
    key = f"rl:{scope}:{who}"
    cache.add(key, 0, window)
    try:
        return cache.incr(key) <= limit
    except ValueError:  # la clave expiró entre add e incr
        return True


def _ui_language() -> str:
    code = (get_language() or "es")[:2]
    return code if code in {"es", "en", "pt"} else "es"


def js_strings() -> dict:
    return {
        "modeA": _("Conceptos"),
        "modeB": _("Casos"),
        "modeC": _("Dilemas"),
        "placeholderA": _("Pregunta por un concepto, principio o término…"),
        "placeholderB": _("Escribe una temática o busca un caso…"),
        "placeholderC": _("Describe la situación o plantea el dilema…"),
        "analyzing": _("Analizando tu consulta…"),
        "searching": _("Buscando en los documentos…"),
        "writing": _("Redactando la respuesta…"),
        "translating": _("Traduciendo la respuesta…"),
        "sources": _("Fuentes"),
        "page": _("p."),
        "similarity": _("similitud"),
        "copy": _("Copiar"),
        "removeAsset": _("Eliminar"),
        "copied": _("Copiado"),
        "useful": _("Útil"),
        "notUseful": _("No útil"),
        "audio": _("Generar audio"),
        "image": _("Generar recurso visual"),
        "visualInfographic": _("Infografía"),
        "visualConceptMap": _("Mapa conceptual"),
        "visualIshikawa": _("Diagrama de Ishikawa"),
        "visualComparison": _("Cuadro comparativo"),
        "visualPrompt": _("¿Qué quieres generar?"),
        "notEnough": _("Esta respuesta no tiene suficiente contenido para ese tipo de recurso. Prueba con otro."),
        "generating": _("Generando…"),
        "registerToGenerate": _("Regístrate para generar imagen y audio"),
        "voiceMissing": _("Faltan las voces locales: ejecuta python manage.py descargar_voces"),
        "genError": _("No se pudo generar el recurso. Inténtalo nuevamente."),
        "chatError": _("No pude enviar tu consulta. Inténtalo de nuevo en unos segundos."),
        "sessionExpired": _("Tu sesión caducó. Recarga la página para seguir conversando."),
        "offline": _("Sin conexión a internet. Revisa tu red y pulsa «Reintentar»."),
        "timeout": _("El servidor dejó de responder. Pulsa «Reintentar» para volver a intentarlo."),
        "answerReady": _("Respuesta lista."),
        "answerSources": _("Fuentes citadas: %(count)s."),
        "retry": _("Reintentar"),
        "stopped": _("Respuesta detenida."),
        "languageDetected": _("Idioma detectado"),
        "recording": _("Grabando… pulsa para terminar"),
        "transcribing": _("Transcribiendo…"),
        "micDenied": _("No se pudo acceder al micrófono"),
        "voiceError": _("No se pudo transcribir el audio"),
        "voiceSilent": _("No llegó sonido del micrófono. Revisa qué micrófono usa el navegador y su volumen."),
        "voiceShort": _("La grabación fue muy corta. Pulsa el micrófono, habla y vuelve a pulsarlo al terminar."),
        "voiceNoSpeech": _("No se entendieron palabras. Habla más cerca del micrófono e inténtalo de nuevo."),
        "voiceGuest": _("Regístrate para usar el modo voz"),
        "voiceListening": _("Te escucho…"),
        "voiceSpeaking": _("Respondiendo…"),
        "voicePaused": _("Micrófono en pausa"),
        "voicePause": _("Pausar micrófono"),
        "voiceResume": _("Activar micrófono"),
        "voiceInterrupt": _("Habla o toca al cuy para interrumpir"),
        "voiceHint": _("Habla con naturalidad: te respondo en voz alta con lo que dicen los documentos."),
        "voiceRetry": _("No te entendí bien. ¿Puedes repetirlo?"),
        "voiceFailed": _("No pude responder en este momento. Inténtalo otra vez."),
        "aiOnline": _("IA local activa"),
        "aiOffline": _("IA local sin conexión"),
        "noInternet": _("Sin conexión a internet"),
        "documents": _("documentos"),
        "confirmDelete": _("¿Eliminar esta conversación?"),
        "rename": _("Nuevo nombre de la conversación"),
        "today": _("Hoy"),
        "cite": _("Citar"),
        "incompleteCitation": _("Faltan datos de autor o año en este documento: completa la referencia antes de usarla."),
        "inText": _("Cita en el texto"),
        "conceptPrinciple": _("Explícame el principio de %(name)s en el periodismo con IA"),
        "casePrinciple": _("Busca casos relacionados con %(name)s en comunicación y periodismo"),
        "dilemmaPrinciple": _("Plantea los dilemas éticos relacionados con %(name)s en una redacción que usa IA"),
    }


def _asset_dict(asset: GeneratedAsset) -> dict:
    return {"kind": asset.kind, "url": reverse("chat:asset", args=[asset.id]), "delete_url": reverse("chat:asset_delete", args=[asset.id])}


def _citation_dict(c: Citation, sources: dict | None = None) -> dict:
    """`sources`: metadatos de cada documento por título (catalog.sources_by_title), para situar la fuente en la
    interfaz. La cita guarda el título, no el tipo ni el país: si el documento ya no está, se muestra sin ellos."""
    data = {"number": c.number, "chunk_id": str(c.chunk_id) if c.chunk_id else None, "title": c.title, "page": c.page,
            "section": c.section, "similarity": c.similarity, "quote": c.quote}
    return {**data, **sources[c.title]} if sources and c.title in sources else data


def _serialize_message(message: Message, latest: bool = False, sources: dict | None = None) -> dict:
    data = {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
        "status": message.status,
        "mode": message.mode,
        "language": message.language,
        "feedback": message.feedback,
        "citations": [_citation_dict(c, sources) for c in message.citations.all()],
        "assets": [_asset_dict(a) for a in message.assets.all()],
    }
    if latest and message.role == "assistant" and message.status == S.ANSWER:
        data["suggestions"] = texts.suggestions(message.mode, message.language, data["citations"])
    return data


def _history_groups(user) -> list[dict]:
    today = timezone.localdate()
    labels = OrderedDict([("today", _("Hoy")), ("yesterday", _("Ayer")), ("week", _("Últimos 7 días")), ("older", _("Anteriores"))])
    groups: dict[str, list] = {key: [] for key in labels}
    for conversation in Conversation.objects.filter(user=user).only("id", "title", "updated_at")[:200]:
        day = timezone.localdate(conversation.updated_at)
        key = "today" if day == today else "yesterday" if day == today - timedelta(days=1) else "week" if day > today - timedelta(days=7) else "older"
        groups[key].append(conversation)
    return [{"label": labels[key], "items": items} for key, items in groups.items() if items]


def _render_app(request, conversation=None):
    messages = []
    if conversation:
        rows = list(conversation.messages.prefetch_related("citations", "assets"))
        sources = catalog.sources_by_title() if any(m.citations.all() for m in rows) else None
        messages = [_serialize_message(m, latest=i == len(rows) - 1, sources=sources) for i, m in enumerate(rows)]
    bootstrap = {
        "authenticated": request.user.is_authenticated,
        "conversationId": str(conversation.id) if conversation else None,
        "title": conversation.title if conversation else "",
        "mode": conversation.mode if conversation else Mode.CONCEPTS,
        "messages": messages,
        "uiLanguage": _ui_language(),
        "i18n": js_strings(),
        # Silencio máximo de /api/chat/ antes de darlo por colgado: más que la espera de cada llamada a Ollama, que
        # ya acaba en un evento de error; así el navegador solo corta cuando el servidor dejó de responder del todo.
        "streamIdleMs": (settings.OLLAMA_TIMEOUT + 30) * 1000,
    }
    principles = [_("Veracidad"), _("Transparencia"), _("Autoría"), _("Privacidad"), _("Independencia"), _("Pluralismo"), _("Responsabilidad")]
    groups = _history_groups(request.user) if request.user.is_authenticated else []
    return render(request, "chat/app.html", {"bootstrap": bootstrap, "groups": groups, "principles": principles,
                                             "conversation": conversation, "corpus": catalog.summary()})


# La presentación (/inicio/) se ve una vez: la primera vez que un invitado entra, `/` lo lleva allí, y la
# presentación deja esta cookie para que las siguientes visitas vayan directo al chat. Con sesión iniciada nunca
# se redirige. La cookie no identifica a nadie: solo recuerda que ya se vio (guía › Privacidad y límites).
SEEN_LANDING_COOKIE = "criteria_inicio"
SEEN_LANDING_MAX_AGE = 365 * 24 * 3600


def _remember_seen_landing(request, response):
    response.set_cookie(SEEN_LANDING_COOKIE, "1", max_age=SEEN_LANDING_MAX_AGE, samesite="Lax", httponly=True, secure=request.is_secure())
    return response


@require_GET
def home(request):
    seen = SEEN_LANDING_COOKIE in request.COOKIES
    if not request.user.is_authenticated:
        return _render_app(request) if seen else redirect("chat:landing")
    # Quien ya usó la app con su cuenta tampoco ve la presentación al cerrar sesión en este navegador.
    response = _render_app(request)
    return response if seen else _remember_seen_landing(request, response)


@login_required
@require_GET
def conversation_detail(request, pk):
    return _render_app(request, get_object_or_404(Conversation, pk=pk, user=request.user))


@require_GET
def landing(request):
    """Presentación del asistente (frontend/src/pages/landing): qué es, cómo responde y el botón para empezar."""
    return _remember_seen_landing(request, render(request, "pages/landing.html", {"corpus": catalog.summary()}))


@require_GET
def guide(request):
    corpus = catalog.summary()
    updated = date.fromisoformat(corpus["updated"]) if corpus["updated"] else None
    language = _ui_language()
    countries = corpus["categories"]["countries"]
    # «Argentina», «Argentina y Ecuador», «Argentina, Chile y Ecuador»: los países salen del corpus, no de la plantilla.
    listed = ", ".join(countries[:-1]) + texts.AND[language] + countries[-1] if len(countries) > 1 else "".join(countries)
    return render(request, f"pages/guide_{language}.html", {"corpus": corpus, "corpus_updated": updated,
                                                            "countries": listed, "several_countries": len(countries) > 1})


@require_GET
def api_status(request):
    online, model_ready = False, False
    try:
        names = [m["model"] for m in ollama.Client(host=settings.OLLAMA_HOST, timeout=3).list()["models"]]
        online = True
        model_ready = settings.OLLAMA_CHAT_MODEL in names
    except Exception:  # cualquier fallo de conexión equivale a "sin conexión"
        pass
    return JsonResponse(
        {
            "online": online and model_ready,
            "documents": Document.objects.filter(status=Document.Status.READY).count(),
            "chunks": Chunk.objects.count(),
        }
    )


def guest_turn_signature(content: str, status: str) -> str:
    """Firma de una respuesta enviada a un invitado. Su historial viaja en el navegador; sin firma, cualquiera podría
    reenviar respuestas «del asistente» que nunca dio para orientar la conversación."""
    return salted_hmac("criteria.guest-turn", f"{status}\x1f{content}").hexdigest()


def _parse_guest_history(raw) -> list[pipeline.Turn]:
    """El invitado envía su contexto reciente: en el servidor no se guarda nada suyo. Sus preguntas se aceptan tal
    cual (son suyas); una respuesta del asistente solo si lleva la firma con que se le envió. Si no, se descarta con
    la pregunta que respondía, para que el contexto no quede con una pregunta sin respuesta."""
    turns = []
    if isinstance(raw, list):
        for item in raw[-HISTORY_MESSAGES:]:
            if not (isinstance(item, dict) and item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str)):
                continue
            status = item.get("status") if item.get("status") in _CONTEXT_STATUSES else ""
            if item["role"] == "assistant":
                signature = item.get("signature")
                if not (isinstance(signature, str) and hmac.compare_digest(signature, guest_turn_signature(item["content"], status))):
                    if turns and turns[-1].role == "user":
                        turns.pop()
                    continue
            turns.append(pipeline.Turn(item["role"], item["content"][:4000], _guest_citations(item.get("citations")), status))
    return turns


_GUEST_SOURCE_META = (("document", 24), ("kind", 40), ("kind_code", 20), ("country", 80), ("publisher", 300))


def _guest_citations(raw) -> list[dict]:
    """Fuentes de una respuesta anterior del invitado, saneadas: solo sirven para volver a mostrarlas."""
    citations = []
    for item in raw[:12] if isinstance(raw, list) else []:
        try:
            number, page = int(item["number"]), int(item["page"])
            chunk = str(item.get("chunk_id") or "")
            citations.append({"number": number, "chunk_id": chunk if _OBJECT_ID.match(chunk) else None, "title": str(item["title"])[:300],
                              "page": page, "section": str(item.get("section") or "")[:60], "similarity": float(item.get("similarity", 0)), "quote": str(item.get("quote", ""))[:400],
                              **{key: str(item.get(key) or "")[:size] for key, size in _GUEST_SOURCE_META}})
        except (KeyError, TypeError, ValueError):
            continue
    return [c for c in citations if 1 <= c["number"] <= 20]


def _user_history(conversation: Conversation) -> list[pipeline.Turn]:
    """Conversación guardada en orden cronológico: pares de pregunta y respuesta fundamentada o de charla.
    Las limitaciones (sin evidencia, fuera de dominio…) son textos fijos que no aportan al hilo."""
    rows = list(conversation.messages.prefetch_related("citations").order_by("-created_at", "-id")[:HISTORY_MESSAGES])[::-1]
    turns, pending = [], None
    for row in rows:
        if row.role == "user":
            pending = row
        elif pending is not None and row.status in _CONTEXT_STATUSES:
            citations = [_citation_dict(c) for c in row.citations.all()]
            turns += [pipeline.Turn("user", pending.content), pipeline.Turn("assistant", row.content, citations, row.status)]
            pending = None
    return turns


def _save_answer(conversation, final, timings: dict) -> Message:
    message = Message.objects.create(
        conversation=conversation,
        role=Message.Role.ASSISTANT,
        content=final["content"],
        status=final["status"],
        mode=final["mode"],
        language=final["language"],
        model_name=final.get("model", ""),
        latency_ms=timings["total_ms"],
        timings=timings,
    )
    wanted = [c["chunk_id"] for c in final["citations"] if c["chunk_id"] and _OBJECT_ID.match(str(c["chunk_id"]))]
    existing = {str(pk) for pk in Chunk.objects.filter(id__in=wanted).values_list("id", flat=True)} if wanted else set()
    Citation.objects.bulk_create(
        [
            Citation(message=message, chunk_id=c["chunk_id"] if str(c["chunk_id"]) in existing else None, number=c["number"],
                     title=c["title"], page=c["page"], section=c.get("section", ""), similarity=c["similarity"], quote=c["quote"])
            for c in final["citations"]
        ]
    )
    conversation.language = final["language"]
    conversation.mode = final["mode"]
    conversation.save(update_fields=["language", "mode", "updated_at"])
    return message


def _still_saved(question: Message) -> bool:
    """Si el usuario detiene una consulta antes de ver texto, el navegador borra ese turno (o la conversación, si
    acababa de nacer). El borrado puede llegar mientras esta petición termina de guardar: sin la pregunta, la
    respuesta no se guarda, para que no quede huérfana."""
    return Message.objects.filter(pk=question.pk).exists()


def _line(event: dict) -> bytes:
    return (json.dumps(event, ensure_ascii=False) + "\n").encode()


@require_POST
def api_chat(request):
    if not _allowed(request, "chat", settings.CHAT_RATE_USER if request.user.is_authenticated else settings.CHAT_RATE_GUEST):
        return json_error(_("Demasiadas consultas. Espera unos minutos."), 429)
    payload = parse_json(request)
    if payload is None:
        return json_error(_("No pude leer tu consulta. Recarga la página e inténtalo de nuevo."), 400)
    raw = payload.get("message")
    text = raw.strip() if isinstance(raw, str) else ""  # null, números o listas no son un mensaje («None» no es una consulta)
    mode = payload.get("mode") if payload.get("mode") in Mode.values else Mode.CONCEPTS
    if not text or len(text) > MAX_MESSAGE:
        return json_error(_("El mensaje debe tener entre 1 y 2000 caracteres."), 400)

    conversation, history = None, []
    fallback = _ui_language()
    if request.user.is_authenticated:
        if payload.get("conversation_id"):
            try:
                conversation_id = uuid.UUID(str(payload["conversation_id"]))
            except ValueError:
                conversation_id = None
            conversation = Conversation.objects.filter(pk=conversation_id, user=request.user).first() if conversation_id else None
            if conversation is None:
                return json_error(_("Esa conversación ya no existe. Empieza una nueva con «Nueva consulta»."), 404)
            history = _user_history(conversation)
            fallback = conversation.language
        else:
            conversation = Conversation.objects.create(user=request.user, title=text[:80], mode=mode, language=fallback)
        user_message = Message.objects.create(conversation=conversation, role=Message.Role.USER, content=text, mode=mode, language=fallback)
    else:
        user_message = None
        history = _parse_guest_history(payload.get("history"))
        if isinstance(payload.get("language"), str) and payload["language"] in {"es", "en", "pt"}:
            fallback = payload["language"]

    is_new = bool(conversation) and not payload.get("conversation_id")
    voice = bool(payload.get("voice")) and request.user.is_authenticated  # el modo voz es solo para registrados

    def stream():
        clock = metrics.Stopwatch()
        timings: dict = {}
        partial, language, finished = [], fallback, False
        events = pipeline.run(text, mode, history, fallback, voice=voice, timings=timings)

        def measure(status: str, message_id=None, model_name: str = "", pk=None) -> None:
            timings.setdefault("total_ms", clock.ms())  # en una respuesta ya se fijó al guardarla
            metrics.record(timings, status=status, mode=mode, language=language, model_name=model_name,
                           authenticated=bool(conversation), message_id=message_id, hits=timings.get("hits", 0),
                           best_similarity=timings.get("best_similarity"), pk=pk)

        try:  # desde el primer evento: si el usuario corta ahí, el finally limpia lo que quedó a medias
            if conversation:
                yield _line({"type": "conversation", "id": str(conversation.id), "title": conversation.title, "new": is_new,
                             "url": reverse("chat:conversation", args=[conversation.id]), "turn": str(user_message.pk)})
            for event in events:
                kind = event["type"]
                if kind == "language":
                    language = event["language"]
                    if user_message:  # no hace falta para responder: no frena el streaming
                        mongo.in_background(Message.objects.filter(pk=user_message.pk).update, language=language)
                elif kind == "token":
                    if not partial:
                        timings["first_token_ms"] = clock.ms()
                    partial.append(event["text"])
                elif kind == "error":
                    finished = True
                    measure("error")
                    if conversation:  # un error no deja rastro: el usuario puede reintentar limpiamente
                        user_message.delete()
                        if not conversation.messages.exists():
                            conversation.delete()
                            event["conversation_removed"] = True
                elif kind == "final":
                    finished = True
                    timings["total_ms"] = clock.ms()
                    saved = conversation and _still_saved(user_message)
                    message_id = _save_answer(conversation, event, timings).id if saved else None
                    metric_id = None
                    if message_id:
                        event["message_id"] = str(message_id)
                    elif event["status"] == S.ANSWER:  # el invitado valora sobre la métrica anónima de su consulta
                        metric_id = ObjectId()
                        event["rating_id"] = str(metric_id)
                    if not conversation and event["status"] in _CONTEXT_STATUSES:  # vuelve en su historial
                        event["signature"] = guest_turn_signature(event["content"], event["status"])
                    event["timings"] = timings
                    measure(event["status"], message_id, event.get("model", ""), pk=metric_id)
                yield _line(event)
        finally:
            events.close()
            if not finished:  # el usuario pulsó «detener»
                measure(S.STOPPED)
            if conversation and not finished:
                content = "".join(partial).strip()
                if content and _still_saved(user_message):
                    Message.objects.create(conversation=conversation, role=Message.Role.ASSISTANT, content=content,
                                           status=S.STOPPED, mode=mode, language=language,
                                           latency_ms=timings["total_ms"], timings=timings)
                else:  # detenida antes de escribir nada: como un error, sin rastro
                    user_message.delete()
                    if is_new and not conversation.messages.exists():
                        conversation.delete()

    response = StreamingHttpResponse(stream(), content_type="application/x-ndjson; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@require_POST
def api_transcribe(request):
    if not _allowed(request, "voice", 120 if request.user.is_authenticated else 30):
        return json_error("rate", 429)
    upload = request.FILES.get("audio")
    if upload is None or upload.size > MAX_AUDIO_BYTES:
        return json_error("audio", 400)
    # Se cierra antes de transcribir: en Windows un archivo temporal abierto no se puede volver a abrir.
    # Se borra igual al salir del bloque.
    with tempfile.NamedTemporaryFile(suffix=".webm", delete_on_close=False) as handle:
        for block in upload.chunks():
            handle.write(block)
        handle.close()
        try:
            text, language = speech.transcribe(handle.name)
        except speech.TooShort:
            return json_error("too_short", 422)
        except speech.SilentAudio:
            return json_error("silent", 422)
        except speech.NoSpeech:
            return json_error("no_speech", 422)
        except Exception:
            log.exception("Fallo de transcripción")
            return json_error("transcribe", 500)
    return JsonResponse({"text": text, "language": language})


@require_POST
def api_speak(request):
    """Convierte en voz una frase de la respuesta mientras llega, para el modo voz."""
    if not request.user.is_authenticated:
        return json_error("auth", 401)
    if not _allowed(request, "speak", 600):
        return json_error("rate", 429)
    payload = parse_json(request)
    if payload is None:
        return json_error("json", 400)
    text = media.plain_text(str(payload.get("text", "")))[: media.MAX_SPEECH_CHARS]
    language = payload.get("language")
    if not any(c.isalnum() for c in text) or language not in {"es", "en", "pt"}:
        return json_error("text", 400)
    try:
        data = media.speak(text, language)
    except media.VoiceUnavailable:
        return json_error("voice_missing", 503)
    except Exception:
        log.exception("Fallo al sintetizar la voz")
        return json_error("speak", 500)
    response = HttpResponse(data, content_type="audio/wav")
    response["Cache-Control"] = "no-store"
    return response


def _owned_message(request, pk) -> Message:
    return get_object_or_404(Message, pk=pk, role=Message.Role.ASSISTANT, conversation__user=request.user)


@api_login_required
@require_POST
def api_discard_turn(request, pk):
    """Turno que el usuario detuvo antes de ver texto: la interfaz ya lo quitó del hilo; aquí se borran su pregunta
    y lo que el servidor alcanzó a guardar de la respuesta, que nunca llegó a verse. Solo el último turno: si ya hay
    otra pregunta después, se deja como está."""
    question = get_object_or_404(Message, pk=pk, role=Message.Role.USER, conversation__user=request.user)
    # Mismo orden que el hilo (created_at, id): dos mensajes pueden caer en el mismo milisegundo.
    later = question.conversation.messages.filter(Q(created_at__gt=question.created_at) | Q(created_at=question.created_at, id__gt=question.pk))
    if later.filter(role=Message.Role.USER).exists():
        return json_error("conflict", 409)
    later.delete()
    question.delete()
    return JsonResponse({"discarded": True})


@api_login_required
@require_POST
def api_feedback(request, pk):
    message = _owned_message(request, pk)
    payload = parse_json(request)
    try:
        value = int(payload.get("value", 0)) if payload is not None else None
    except (ValueError, TypeError):
        value = None
    if value is None:
        return json_error("valor", 400)
    message.feedback = max(-1, min(1, value))
    message.save(update_fields=["feedback"])
    return JsonResponse({"feedback": message.feedback})


@require_POST
def api_guest_feedback(request, pk):
    """Valoración de un invitado: solo cambia el número de la métrica de su consulta (sin texto ni identidad)."""
    if not _allowed(request, "feedback", 120):
        return json_error(_("Demasiadas consultas. Espera unos minutos."), 429)
    payload = parse_json(request)
    try:
        value = int(payload.get("value", 0)) if payload is not None else None
    except (ValueError, TypeError):
        value = None
    if value is None:
        return json_error("valor", 400)
    value = max(-1, min(1, value))
    recent = timezone.now() - timedelta(days=1)
    updated = PipelineMetric.objects.filter(pk=pk, authenticated=False, message__isnull=True, status=S.ANSWER,
                                            created_at__gte=recent).update(feedback=value or None)
    if not updated:
        return json_error("not_found", 404)
    return JsonResponse({"feedback": value})


@api_login_required
@require_POST
def api_generate(request, pk, kind):
    if kind not in GeneratedAsset.Kind.values:
        return json_error("tipo", 400)
    message = _owned_message(request, pk)
    if message.status != S.ANSWER:
        return json_error("not_answer", 400)
    try:
        asset = media.generate(message, kind)
    except media.VoiceUnavailable:
        return json_error("voice_missing", 503)
    except visuals.NotEnoughContent:
        return json_error("not_enough", 422)
    except Exception:
        log.exception("Fallo al generar %s", kind)
        return json_error("generation", 502)
    return JsonResponse(_asset_dict(asset))


@login_required
@require_GET
def asset_file(request, pk):
    asset = get_object_or_404(GeneratedAsset, pk=pk, message__conversation__user=request.user)
    extension = asset.file.name.rsplit(".", 1)[-1].lower()
    content_type = {"wav": "audio/wav", "png": "image/png", "jpg": "image/jpeg"}.get(extension, "application/octet-stream")
    return FileResponse(asset.file.open("rb"), content_type=content_type)


@api_login_required
@require_POST
def asset_delete(request, pk):
    get_object_or_404(GeneratedAsset, pk=pk, message__conversation__user=request.user).delete()
    return JsonResponse({"deleted": True})


@api_login_required
@require_POST
def conversation_rename(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk, user=request.user)
    payload = parse_json(request) or {}
    title = str(payload.get("title", "")).strip()[:120]
    if not title:
        return json_error("title", 400)
    conversation.title = title
    conversation.save(update_fields=["title"])  # sin tocar updated_at: renombrar no la sube en el historial
    return JsonResponse({"title": title})


@api_login_required
@require_POST
def conversation_delete(request, pk):
    get_object_or_404(Conversation, pk=pk, user=request.user).delete()
    return JsonResponse({"deleted": True})


@login_required
@require_GET
def conversation_export(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk, user=request.user)
    pdf = export.conversation_pdf(conversation, {"you": request.user.display_name})
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="criteria-{str(conversation.id)[:8]}.pdf"'
    return response
