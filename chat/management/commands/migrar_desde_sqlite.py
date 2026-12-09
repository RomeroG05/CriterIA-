"""Copia a MongoDB los datos de una instalación anterior con SQLite (db.sqlite3).

Usuarios (con su contraseña cifrada tal cual), documentos con sus fragmentos y embeddings, conversaciones,
mensajes, citas y recursos generados. Los enteros de SQLite pasan a ObjectId; las conversaciones y los recursos
conservan su UUID, así sus enlaces siguen funcionando. Se puede repetir: lo que ya existe se salta.
No copia sesiones (hay que volver a entrar) ni permisos o grupos del admin.
"""
import sqlite3
import uuid
from datetime import timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.models import User
from chat.models import Citation, Conversation, GeneratedAsset, Message
from corpus import retrieval
from corpus.models import Chunk, Document
from criteria import mongo


def _when(value):
    """Django guarda en SQLite las fechas en UTC y sin zona: se marcan como UTC."""
    moment = parse_datetime(value) if isinstance(value, str) else value
    if moment is not None and timezone.is_naive(moment):
        moment = timezone.make_aware(moment, dt_timezone.utc)
    return moment


def _uuid(value) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


class Command(BaseCommand):
    help = "Copia usuarios, PDF indexados y conversaciones de un db.sqlite3 anterior a MongoDB."

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default=str(Path(settings.BASE_DIR) / "db.sqlite3"))

    def handle(self, *args, path, **options):
        if not Path(path).exists():
            raise CommandError(f"No existe {path}")
        self.db = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row
        users = self._users()
        documents, chunks = self._corpus()
        messages = self._conversations(users)
        self._citations(messages, chunks)
        self._assets(messages)
        mongo.bump_corpus_version()
        retrieval.invalidate()
        self.stdout.write(self.style.SUCCESS("Migración terminada."))

    def _rows(self, table: str):
        try:
            return self.db.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608 (nombres fijos)
        except sqlite3.OperationalError:
            self.stdout.write(self.style.WARNING(f"- {table}: no existe en el SQLite, se omite"))
            return []

    def _users(self) -> dict:
        mapping, created = {}, 0
        for row in self._rows("accounts_user"):
            user = User.objects.filter(email=row["email"]).first()
            if user is None:
                user = User(
                    email=row["email"], password=row["password"], first_name=row["first_name"], last_name=row["last_name"],
                    institution=row["institution"], role=row["role"], preferred_language=row["preferred_language"],
                    is_active=bool(row["is_active"]), is_staff=bool(row["is_staff"]), is_superuser=bool(row["is_superuser"]),
                    date_joined=_when(row["date_joined"]), last_login=_when(row["last_login"]),
                )
                user.save()
                created += 1
            mapping[row["id"]] = user.pk
        self.stdout.write(f"+ usuarios: {created} nuevos, {len(mapping) - created} ya existían")
        return mapping

    def _corpus(self) -> tuple[dict, dict]:
        documents, chunks, created = {}, {}, 0
        for row in self._rows("corpus_document"):
            document = Document.objects.filter(sha256=row["sha256"]).first()
            if document is None:
                document = Document(
                    title=row["title"], authors=row["authors"], year=row["year"], publisher=row["publisher"], url=row["url"],
                    doi=row["doi"], file=row["file"], sha256=row["sha256"], pages=row["pages"], status=row["status"],
                    error=row["error"], indexed_at=_when(row["indexed_at"]),
                )
                document.save()
                created += 1
                rows = self.db.execute("SELECT * FROM corpus_chunk WHERE document_id = ? ORDER BY id", (row["id"],)).fetchall()
                objects = Chunk.objects.bulk_create(
                    [Chunk(document=document, page=c["page"], order=c["order"], text=c["text"], bboxes=_json(c["bboxes"]),
                           embedding=bytes(c["embedding"])) for c in rows],
                    batch_size=500,
                )
                chunks.update({old["id"]: new.pk for old, new in zip(rows, objects)})
            else:  # ya migrado: se enlazan las citas por documento y orden
                existing = dict(document.chunks.values_list("order", "id"))
                for c in self.db.execute("SELECT id, \"order\" FROM corpus_chunk WHERE document_id = ?", (row["id"],)):
                    if c["order"] in existing:
                        chunks[c["id"]] = existing[c["order"]]
            documents[row["id"]] = document.pk
        self.stdout.write(f"+ documentos: {created} nuevos, {len(documents) - created} ya existían; {len(chunks)} fragmentos enlazados")
        return documents, chunks

    def _conversations(self, users: dict) -> dict:
        messages, created = {}, 0
        for row in self._rows("chat_conversation"):
            pk = _uuid(row["id"])
            if row["user_id"] not in users:
                continue
            if not Conversation.objects.filter(pk=pk).exists():
                conversation = Conversation.objects.create(id=pk, user_id=users[row["user_id"]], title=row["title"],
                                                           mode=row["mode"], language=row["language"])
                created += 1
                rows = self.db.execute("SELECT * FROM chat_message WHERE conversation_id = ? ORDER BY id", (row["id"],)).fetchall()
                for m in rows:
                    latency = m["latency_ms"]
                    message = Message.objects.create(
                        conversation=conversation, role=m["role"], content=m["content"], status=m["status"], mode=m["mode"],
                        language=m["language"], model_name=m["model_name"], latency_ms=latency, feedback=m["feedback"],
                        timings={"total_ms": latency, "migrated": True} if latency is not None else {"migrated": True},
                    )
                    messages[m["id"]] = message.pk
                    Message.objects.filter(pk=message.pk).update(created_at=_when(m["created_at"]))
                # auto_now: las fechas originales se restauran al final
                Conversation.objects.filter(pk=pk).update(created_at=_when(row["created_at"]), updated_at=_when(row["updated_at"]))
        self.stdout.write(f"+ conversaciones: {created} nuevas; {len(messages)} mensajes")
        return messages

    def _citations(self, messages: dict, chunks: dict) -> None:
        citations = [
            Citation(message_id=messages[c["message_id"]], chunk_id=chunks.get(c["chunk_id"]), number=c["number"], title=c["title"],
                     page=c["page"], similarity=c["similarity"], quote=c["quote"])
            for c in self._rows("chat_citation") if c["message_id"] in messages
        ]
        Citation.objects.bulk_create(citations, batch_size=500)
        self.stdout.write(f"+ citas: {len(citations)}")

    def _assets(self, messages: dict) -> None:
        created = 0
        for a in self._rows("chat_generatedasset"):
            if a["message_id"] in messages and not GeneratedAsset.objects.filter(pk=_uuid(a["id"])).exists():
                GeneratedAsset.objects.create(id=_uuid(a["id"]), message_id=messages[a["message_id"]], kind=a["kind"],
                                              file=a["file"], model_name=a["model_name"])
                created += 1
        self.stdout.write(f"+ recursos generados: {created}")


def _json(value):
    import json

    return json.loads(value) if isinstance(value, str) else value or []
