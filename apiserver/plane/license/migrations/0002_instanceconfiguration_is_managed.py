from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("license", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="instanceconfiguration",
            name="is_managed",
            field=models.BooleanField(default=False),
        )
    ]
