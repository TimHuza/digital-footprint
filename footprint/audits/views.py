from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe, require_http_methods

from .advice import ADVICE, default_advice_ids, summarize_findings
from .forms import AuditForm, DecisionForm, RegistrationForm
from .models import ProfileDecision, ProviderOutcome, Report, User
from .services import report_findings, run_audit


@login_required
@require_safe
def home(request):
    query = request.GET.get("q", "").strip()
    reports = Report.objects.filter(owner=request.user)
    if query:
        reports = reports.filter(name__icontains=query)
    else:
        reports = reports[:6]
    return render(request, "audits/home.html", {"reports": reports, "query": query})


@require_http_methods(["GET", "HEAD", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("audits:home")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save()
        return redirect("audits:login")
    return render(request, "audits/register.html", {"form": form})


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def check(request):
    form = AuditForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        report = run_audit(request.user, **form.cleaned_data)
        return redirect("audits:report", pk=report.pk)
    return render(request, "audits/check.html", {"form": form, "tab": "check"})


@login_required
@require_safe
def reports(request):
    return render(request, "audits/reports.html", {
        "reports": Report.objects.filter(owner=request.user).order_by("-pinned", "-checked_at", "-pk"),
        "tab": "reports",
    })


@login_required
@require_POST
def pin_report(request, pk):
    pinned = request.POST.get("pinned")
    if pinned not in {"true", "false"}:
        return HttpResponseBadRequest("Choose whether to pin the report.")
    updated = Report.objects.filter(pk=pk, owner=request.user).update(pinned=pinned == "true")
    if not updated:
        raise Http404("Report not found.")
    return redirect("audits:reports")


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def delete_report(request, pk):
    owned_reports = Report.objects.filter(owner=request.user)
    if request.method == "POST":
        with transaction.atomic():
            # Keep deletion ordered with new audits that read this account's comparison history.
            User.objects.select_for_update().get(pk=request.user.pk)
            saved_report = get_object_or_404(owned_reports, pk=pk)
            saved_report.delete()
        return redirect("audits:reports")

    return render(request, "audits/delete_report.html", {
        "report": get_object_or_404(owned_reports, pk=pk),
        "tab": "reports",
    })


@login_required
@require_safe
def report(request, pk):
    saved_report = get_object_or_404(Report, pk=pk, owner=request.user)
    outcomes = list(saved_report.outcomes.order_by("pk"))
    profiles, breaches = report_findings(saved_report, outcomes)
    advice_order = saved_report.advice_order or default_advice_ids(summarize_findings(outcomes))
    return render(request, "audits/report.html", {
        "report": saved_report,
        "outcomes": outcomes,
        "profiles": profiles,
        "breaches": breaches,
        "advice": [ADVICE[item] for item in advice_order if item in ADVICE],
        "email_outcome": next(
            (item for item in outcomes if item.source == ProviderOutcome.Source.XPOSEDORNOT), None,
        ),
        "choices": ProfileDecision.Choice.choices,
        "tab": "reports",
    })


@login_required
@require_POST
def save_decision(request, pk):
    saved_report = get_object_or_404(Report, pk=pk, owner=request.user)
    form = DecisionForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest("Choose a valid profile and decision.")

    url = form.cleaned_data["profile_url"]
    outcomes = saved_report.outcomes.exclude(
        source=ProviderOutcome.Source.XPOSEDORNOT,
    ).exclude(
        status=ProviderOutcome.Status.UNAVAILABLE,
    )
    if not any(finding["id"] == url for outcome in outcomes for finding in outcome.findings):
        raise Http404("Profile not found in this report.")
    ProfileDecision.objects.update_or_create(
        owner=request.user, checked_username=saved_report.checked_username, profile_url=url,
        defaults={"choice": form.cleaned_data["choice"]},
    )
    return redirect("audits:report", pk=pk)
