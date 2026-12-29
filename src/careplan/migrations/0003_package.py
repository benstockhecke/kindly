from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("careplan", "0002_training")]

    operations = [
        migrations.AlterField(
            model_name="task",
            name="kind",
            field=models.CharField(
                max_length=20,
                choices=[
                    ("homework", "Task"),
                    ("measure", "Measuring"),
                    ("questionnaire", "Questionnaire"),
                    ("training", "Training plan"),
                    ("package", "Package of modules"),
                ],
            ),
        ),
    ]
