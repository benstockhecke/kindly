from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("careplan", "0001_initial")]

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
                ],
            ),
        ),
    ]
