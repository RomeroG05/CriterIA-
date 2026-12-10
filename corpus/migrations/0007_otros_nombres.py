from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("corpus", "0006_tipo_de_medio"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="aliases",
            field=models.TextField(
                blank=True,
                help_text="Cómo se nombra el documento en una pregunta, separados por «|»: «ley de medios|ley de servicios de "
                          "comunicación audiovisual». Deben nombrar el documento, no su tema.",
                verbose_name="otros nombres"),
        ),
    ]
