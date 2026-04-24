from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("school_portal", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="specialization",
            name="program_notes",
            field=models.TextField(blank=True, default="", verbose_name="Программа ученика"),
        ),
    ]
