from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("audits", "0004_report_pinned"),
    ]

    operations = [
        migrations.AddField(
            model_name="report",
            name="advice_order",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
