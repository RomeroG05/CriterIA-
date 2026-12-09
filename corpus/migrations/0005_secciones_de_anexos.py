from importlib import import_module

from django.db import migrations

# Mismo cálculo que en 0003, ahora con los anexos como sección propia: sin embeddings nuevos, en un solo bulk_write.
fill_sections = import_module("corpus.migrations.0003_metadatos_y_secciones").fill_sections


class Migration(migrations.Migration):

    dependencies = [
        ("corpus", "0004_tipos_norma_y_politica"),
    ]

    operations = [
        migrations.RunPython(fill_sections, migrations.RunPython.noop),
    ]
