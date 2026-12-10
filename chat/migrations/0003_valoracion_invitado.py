from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("chat", "0002_seccion_de_la_cita"),
    ]

    operations = [
        migrations.AddField(
            model_name="pipelinemetric",
            name="feedback",
            field=models.SmallIntegerField(blank=True, null=True),
        ),
    ]
