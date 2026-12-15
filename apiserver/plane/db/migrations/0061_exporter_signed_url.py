from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("db", "0060_cycle_progress_snapshot")]
    operations = [
        migrations.AlterField(
            model_name="exporterhistory",
            name="url",
            field=models.TextField(blank=True, null=True),
        ),
    ]
