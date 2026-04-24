from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("school_portal", "0002_specialization_program_notes"),
    ]

    operations = [
        migrations.CreateModel(
            name="QuarterlyGrade",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("academic_year", models.PositiveIntegerField(verbose_name="Учебный год")),
                ("quarter", models.CharField(choices=[("I", "I"), ("II", "II"), ("III", "III"), ("IV", "IV")], max_length=4, verbose_name="Четверть")),
                ("grade", models.CharField(blank=True, default="", max_length=8, verbose_name="Оценка")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Создано")),
                ("specialization", models.ForeignKey(on_delete=models.deletion.CASCADE, related_name="quarterly_grades", to="school_portal.specialization", verbose_name="Привязка")),
            ],
            options={
                "verbose_name": "Оценка за четверть",
                "verbose_name_plural": "Оценки за четверть",
                "ordering": ["academic_year", "quarter", "id"],
                "unique_together": {("specialization", "academic_year", "quarter")},
            },
        ),
    ]
