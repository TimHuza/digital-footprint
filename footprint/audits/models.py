from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    display_name = models.TextField()


class Report(models.Model):
    class Mode(models.TextChoices):
        OFFLINE = "offline", "Offline demo"
        LIVE = "live", "Live check"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    mode = models.CharField(max_length=7, choices=Mode, default=Mode.LIVE)
    pinned = models.BooleanField(default=False)
    name = models.TextField()
    description = models.CharField(max_length=280)
    checked_username = models.CharField(max_length=150)
    checked_email = models.EmailField()
    checked_at = models.DateTimeField(auto_now_add=True)
    advice_order = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-checked_at", "-pk"]
        indexes = [
            models.Index(fields=["owner", "checked_username", "-checked_at"]),
            models.Index(fields=["owner", "checked_email", "-checked_at"]),
        ]


class ProviderOutcome(models.Model):
    class Source(models.TextChoices):
        SHERLOCK = "sherlock", "Sherlock"
        WHATSMYNAME = "whatsmyname", "WhatsMyName"
        XPOSEDORNOT = "xposedornot", "XposedOrNot"

    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        PARTIAL = "partial", "Partial"
        UNAVAILABLE = "unavailable", "Unavailable"

    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="outcomes")
    source = models.CharField(max_length=20, choices=Source)
    status = models.CharField(max_length=16, choices=Status)
    findings = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["report", "source"], name="one_outcome_per_source"),
        ]


class ProfileDecision(models.Model):
    class Choice(models.TextChoices):
        MINE = "mine", "Mine"
        NOT_MINE = "not_mine", "Not mine"
        UNDECIDED = "undecided", "Undecided"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    checked_username = models.CharField(max_length=150)
    profile_url = models.URLField(max_length=500)
    choice = models.CharField(max_length=10, choices=Choice, default=Choice.UNDECIDED)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "checked_username", "profile_url"],
                name="one_decision_per_checked_profile",
            ),
        ]
