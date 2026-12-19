from .models import ProviderOutcome


ADVICE = {
    "change_exposed_passwords": "If a breach exposed a password you still use, change it anywhere you used it.",
    "review_profile_leads": "Review the profile leads and mark any you recognize.",
    "watch_for_phishing": "Be cautious with unexpected messages that use information exposed in a breach.",
    "retry_unavailable_checks": "Run the audit again later to retry incomplete checks.",
    "enable_two_factor_authentication": "Enable two-factor authentication on important accounts when available.",
}

EXPOSURE_CATEGORIES = {
    "password": "passwords",
    "passwords": "passwords",
    "password hashes": "passwords",
    "hashed passwords": "passwords",
    "email address": "email_addresses",
    "email addresses": "email_addresses",
    "username": "usernames",
    "usernames": "usernames",
    "phone number": "phone_numbers",
    "phone numbers": "phone_numbers",
}


def summarize_findings(outcomes):
    profiles = set()
    breaches = []
    incomplete = 0
    for outcome in outcomes:
        if outcome.status != ProviderOutcome.Status.SUCCESS:
            incomplete += 1
        if outcome.status == ProviderOutcome.Status.UNAVAILABLE:
            continue
        if outcome.source == ProviderOutcome.Source.XPOSEDORNOT:
            breaches.extend(outcome.findings)
        else:
            profiles.update(finding["id"] for finding in outcome.findings)

    categories = {
        EXPOSURE_CATEGORIES[value]
        for breach in breaches
        for label in breach.get("exposed", [])
        if (value := label.strip().casefold()) in EXPOSURE_CATEGORIES
    }
    return {
        "profile_count": len(profiles),
        "breach_count": len(breaches),
        "incomplete_check_count": incomplete,
        "exposure_categories": sorted(categories),
    }


def default_advice_ids(summary):
    advice = []
    if "passwords" in summary["exposure_categories"]:
        advice.append("change_exposed_passwords")
    if summary["profile_count"]:
        advice.append("review_profile_leads")
    if summary["breach_count"]:
        advice.append("watch_for_phishing")
    if summary["incomplete_check_count"]:
        advice.append("retry_unavailable_checks")
    advice.append("enable_two_factor_authentication")
    return advice
