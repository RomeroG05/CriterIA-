"""Índices de las colecciones que no son modelos de Django: cache (TTL), embedding_cache (TTL) y corpus_state."""
from django.db import migrations


def create_indexes(apps, schema_editor):
    from criteria import mongo

    mongo.ensure_indexes()
    mongo.collection(mongo.CORPUS_STATE).update_one({"_id": "chunks"}, {"$setOnInsert": {"version": 0}}, upsert=True)


class Migration(migrations.Migration):
    dependencies = [("corpus", "0001_initial")]
    operations = [migrations.RunPython(create_indexes, migrations.RunPython.noop)]
