from dataclasses import dataclass

from .models import ProviderOutcome


@dataclass(frozen=True)
class ProviderResult:
    source: ProviderOutcome.Source
    status: ProviderOutcome.Status
    findings: list[dict]
