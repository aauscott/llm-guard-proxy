import re

from llm_guard_proxy.classifiers.base import Classifier
from llm_guard_proxy.models import GuardFinding, GuardItem


class TermsClassifier(Classifier):
    name = "terms"
    supported_stages = {"input", "output", "tool"}

    async def classify(self, item: GuardItem, config: dict) -> list[GuardFinding]:
        findings: list[GuardFinding] = []
        terms = config.get("terms", {})
        for severity in ("critical", "high", "medium", "low"):
            for term in terms.get(severity, []):
                if term.strip() and _term_pattern(term).search(item.text):
                    findings.append(GuardFinding(
                        classifier=self.name,
                        category="policy_term",
                        severity=severity,
                        confidence=1.0,
                        matched=term,
                        reason="Policy term matched.",
                    ))
        return findings


def _term_pattern(term: str) -> re.Pattern[str]:
    """Match a term as a whole word or phrase, ignoring case and spacing between words.

    Lookarounds are used instead of \\b so terms that start or end with symbols,
    such as "c++", still match.
    """
    words = r"\s+".join(re.escape(word) for word in term.split())
    return re.compile(rf"(?<!\w){words}(?!\w)", re.IGNORECASE)
