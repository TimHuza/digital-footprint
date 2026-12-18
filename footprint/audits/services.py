from django.db import transaction

from .models import ProfileDecision, ProviderOutcome, Report, User
from .live_providers import live_results


def run_audit(owner, username, email, report_name, description):
    # Finish network requests before taking the account lock.
    email = email.lower()
    results = live_results(username, email)
    return save_audit(owner, username, email, report_name, description, results)


@transaction.atomic
def save_audit(owner, username, email, report_name, description, results):
    # Serialize baseline reads and report writes for overlapping checks by this account.
    User.objects.select_for_update().get(pk=owner.pk)
    successes = ProviderOutcome.objects.filter(
        report__owner=owner, report__mode=Report.Mode.LIVE, status=ProviderOutcome.Status.SUCCESS,
    ).order_by("-report__checked_at", "-report_id")
    baselines = {}
    for source in ProviderOutcome.Source:
        if source == ProviderOutcome.Source.XPOSEDORNOT:
            baseline = successes.filter(source=source, report__checked_email=email).first()
        else:
            baseline = successes.filter(source=source, report__checked_username=username).first()
        if baseline is not None:
            baselines[source] = {finding["id"] for finding in baseline.findings}

    report = Report.objects.create(
        owner=owner, mode=Report.Mode.LIVE, name=report_name, description=description,
        checked_username=username, checked_email=email,
    )
    for result in results:
        previous_ids = baselines.get(result.source)
        findings = [
            {**finding, "is_new": previous_ids is not None and finding["id"] not in previous_ids}
            for finding in result.findings
        ] if result.status != ProviderOutcome.Status.UNAVAILABLE else []
        ProviderOutcome.objects.create(
            report=report, source=result.source, status=result.status, findings=findings,
        )
    return report


def report_findings(report, outcomes):
    profiles = {}
    breaches = []
    for outcome in outcomes:
        if outcome.source == ProviderOutcome.Source.XPOSEDORNOT:
            breaches = outcome.findings
            continue
        for finding in outcome.findings:
            url = finding["id"]
            profile = profiles.setdefault(
                url, {"url": url, "name": finding["name"], "sources": [], "is_new": False},
            )
            profile["sources"].append(outcome.get_source_display())
            profile["is_new"] = profile["is_new"] or finding["is_new"]

    decisions = dict(ProfileDecision.objects.filter(
        owner=report.owner_id, checked_username=report.checked_username, profile_url__in=profiles,
    ).values_list("profile_url", "choice"))
    for url, profile in profiles.items():
        profile["choice"] = decisions.get(url, ProfileDecision.Choice.UNDECIDED)
    return profiles.values(), breaches
