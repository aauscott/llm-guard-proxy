import pytest

from llm_guard_proxy.classifiers.terms import TermsClassifier
from llm_guard_proxy.models import GuardItem


async def test_terms_matches_assigned_severity_case_insensitively() -> None:
    classifier = TermsClassifier()
    item = GuardItem(request_id="r1", stage="input", text="This has EXAMPLE blocked TERM.")

    findings = await classifier.classify(item, {"terms": {"high": ["example blocked term"], "medium": []}})

    assert len(findings) == 1
    assert findings[0].severity == "high"


@pytest.mark.parametrize(
    ("term", "text", "matches"),
    [
        ("class", "This file is classified.", False),
        ("class", "Skip class today.", True),
        ("internal only", "Marked INTERNAL\nonly by legal.", True),
        ("c++", "Rewrite this in C++ please.", True),
        ("", "Any text at all.", False),
    ],
)
async def test_terms_match_whole_words_and_phrases(term: str, text: str, matches: bool) -> None:
    item = GuardItem(request_id="r1", stage="input", text=text)

    findings = await TermsClassifier().classify(item, {"terms": {"medium": [term]}})

    assert bool(findings) is matches


async def test_terms_ignores_unrelated_text() -> None:
    classifier = TermsClassifier()
    item = GuardItem(request_id="r1", stage="input", text="hello there")

    findings = await classifier.classify(item, {"terms": {"high": ["blocked"], "medium": []}})

    assert findings == []
