import time

from django.core.cache import cache
from django.test import TestCase

from . import mongo


class MongoCacheTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_set_get_delete_any_value(self):
        cache.set("resumen", {"texto": "- habló de deepfakes"}, 60)
        self.assertEqual(cache.get("resumen"), {"texto": "- habló de deepfakes"})
        self.assertTrue(cache.delete("resumen"))
        self.assertIsNone(cache.get("resumen"))

    def test_add_and_atomic_incr_for_rate_limits(self):
        self.assertTrue(cache.add("rl:chat:1", 0, 60))
        self.assertFalse(cache.add("rl:chat:1", 0, 60))  # ya existe y sigue vivo
        self.assertEqual([cache.incr("rl:chat:1") for _ in range(3)], [1, 2, 3])
        with self.assertRaises(ValueError):
            cache.incr("no-existe")

    def test_expired_entries_are_ignored_and_can_be_added_again(self):
        cache.set("efimera", "x", 1)
        time.sleep(1.1)
        self.assertIsNone(cache.get("efimera"))  # el índice TTL la borrará; mientras tanto, no se ve
        self.assertTrue(cache.add("efimera", "y", 60))
        self.assertEqual(cache.get("efimera"), "y")

    def test_entries_live_in_the_cache_collection_with_ttl_index(self):
        cache.set("clave", 1, 60)
        self.assertEqual(mongo.collection(mongo.CACHE).count_documents({}), 1)
        indexes = {i["name"]: i for i in mongo.collection(mongo.CACHE).list_indexes()}
        self.assertEqual(indexes["cache_ttl"]["expireAfterSeconds"], 0)


class CorpusVersionTests(TestCase):
    def test_version_increments(self):
        before = mongo.corpus_version()
        mongo.bump_corpus_version()
        self.assertEqual(mongo.corpus_version(), before + 1)
