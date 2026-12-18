from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("audits", "0002_report_mode_alter_provideroutcome_status"),
    ]

    operations = [
        migrations.AlterField(
            model_name="report",
            name="mode",
            field=models.CharField(
                choices=[("offline", "Offline demo"), ("live", "Live check")],
                default="live",
                max_length=7,
            ),
        ),
    ]
