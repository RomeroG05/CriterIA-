"""Caché de Django en una colección de MongoDB, compartida por todos los procesos.

Cada entrada es {_id: clave, num | blob, expires_at}. Los enteros se guardan tal cual para que `incr` sea atómico
($inc, sirve a los límites de uso); el resto va serializado con pickle. Un índice TTL sobre `expires_at` borra lo
caducado (criteria/mongo.py); mientras tanto, las lecturas lo ignoran.
"""
import pickle
from datetime import datetime, timedelta, timezone

from bson.binary import Binary
from django.core.cache.backends.base import DEFAULT_TIMEOUT, BaseCache
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from . import mongo


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _alive(now: datetime) -> dict:
    return {"$or": [{"expires_at": None}, {"expires_at": {"$gt": now}}]}


class MongoCache(BaseCache):
    def __init__(self, location, params):
        super().__init__(params)
        self._name = location or mongo.CACHE

    @property
    def _collection(self):
        return mongo.collection(self._name)

    def _expiry(self, timeout) -> datetime | None:
        """Fecha de caducidad. None = nunca; 0 o negativo = ya caducada (como en el resto de cachés de Django)."""
        if timeout is DEFAULT_TIMEOUT:
            timeout = self.default_timeout
        return None if timeout is None else _now() + timedelta(seconds=max(timeout, 0))

    @staticmethod
    def _encode(value) -> dict:
        if type(value) is int:
            return {"num": value, "blob": None}
        return {"num": None, "blob": Binary(pickle.dumps(value, pickle.HIGHEST_PROTOCOL))}

    @staticmethod
    def _decode(document):
        return document["num"] if document.get("num") is not None else pickle.loads(document["blob"])

    def get(self, key, default=None, version=None):
        key = self.make_and_validate_key(key, version=version)
        document = self._collection.find_one({"_id": key, **_alive(_now())})
        return default if document is None else self._decode(document)

    def set(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        key = self.make_and_validate_key(key, version=version)
        self._collection.replace_one({"_id": key}, {**self._encode(value), "expires_at": self._expiry(timeout)}, upsert=True)

    def add(self, key, value, timeout=DEFAULT_TIMEOUT, version=None):
        """Solo escribe si la clave no existe o ya caducó. Atómico: si otra entrada viva la tiene, falla el upsert."""
        key = self.make_and_validate_key(key, version=version)
        try:
            self._collection.update_one(
                {"_id": key, "expires_at": {"$lte": _now()}},
                {"$set": {**self._encode(value), "expires_at": self._expiry(timeout)}},
                upsert=True,
            )
            return True
        except DuplicateKeyError:
            return False

    def touch(self, key, timeout=DEFAULT_TIMEOUT, version=None):
        key = self.make_and_validate_key(key, version=version)
        result = self._collection.update_one({"_id": key, **_alive(_now())}, {"$set": {"expires_at": self._expiry(timeout)}})
        return result.matched_count == 1

    def delete(self, key, version=None):
        key = self.make_and_validate_key(key, version=version)
        return self._collection.delete_one({"_id": key}).deleted_count == 1

    def has_key(self, key, version=None):
        key = self.make_and_validate_key(key, version=version)
        return self._collection.count_documents({"_id": key, **_alive(_now())}, limit=1) == 1

    def incr(self, key, delta=1, version=None):
        key = self.make_and_validate_key(key, version=version)
        document = self._collection.find_one_and_update(
            {"_id": key, "num": {"$type": "number"}, **_alive(_now())},
            {"$inc": {"num": delta}},
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            raise ValueError(f"Key '{key}' not found")
        return document["num"]

    def clear(self):
        self._collection.delete_many({})
