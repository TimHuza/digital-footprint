import re

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import ProfileDecision, User


class RegistrationForm(UserCreationForm):
    display_name = forms.CharField(max_length=1000)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("display_name", "username")


class AuditForm(forms.Form):
    username = forms.CharField(
        label="Username to check", max_length=150,
        help_text=(
            "Sherlock and WhatsMyName send this username to public sites, including adult sites. "
            "Check your own username."
        ),
    )
    email = forms.EmailField(
        label="Email to check", help_text="Live checks send this address to XposedOrNot.",
    )
    report_name = forms.CharField(max_length=1000)
    description = forms.CharField(
        label="Short description", max_length=280, widget=forms.Textarea(attrs={"rows": 2}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"]
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", username):
            raise forms.ValidationError(
                "Use letters, numbers, underscores, periods, or hyphens. "
                "Begin with a letter, number, or underscore."
            )
        return username


class DecisionForm(forms.Form):
    profile_url = forms.URLField(max_length=500, assume_scheme="https")
    choice = forms.ChoiceField(choices=ProfileDecision.Choice)
