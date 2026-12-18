from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("audits", "0003_alter_report_mode"),
    ]

    operations = [
        migrations.AddField(
            model_name="report",
            name="pinned",
            field=models.BooleanField(default=False),
        ),
    ]
