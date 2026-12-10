from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("corpus", "0005_secciones_de_anexos"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="media",
            field=models.CharField(blank=True, help_text="Medio al que se refiere: Prensa, Radio y televisión, Medios digitales…",
                                   max_length=60, verbose_name="tipo de medio"),
        ),
    ]
