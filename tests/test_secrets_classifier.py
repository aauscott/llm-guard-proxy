import pytest

from llm_guard_proxy.classifiers.secrets import SecretsClassifier
from llm_guard_proxy.models import GuardItem


# Fake tokens are assembled at runtime so secret scanners don't flag this file.
@pytest.mark.parametrize(
    ("rule", "value"),
    [
        ("llm_provider_key", "sk-proj-" + "A1b2" * 10),
        ("llm_provider_key", "sk-ant-api03-" + "x9Y8" * 10),
        ("aws_access_key_id", "AKIA" + "IOSFODNN7EXAMPLE"),
        ("github_token", "ghp_" + "a1B2" * 9),
        ("github_token", "github_pat_" + "11ABCDEFG" * 4),
        ("slack_token", "xoxb-" + "1234567890-abcdefghij"),
        ("google_api_key", "AIza" + "Sy" + "A" * 33),
        ("stripe_key", "sk_" + "live_" + "4eC39HqLyjWDarjtT1zdp7dc"),
        ("jwt", "eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0" + ".dozjgNryP4J3jVmNHl0w5N_XgL0n3I9P"),
    ],
)
async def test_detects_and_masks_provider_secrets(rule: str, value: str) -> None:
    item = GuardItem(request_id="r1", stage="input", text=f"here is my key {value} thanks")

    findings = await SecretsClassifier().classify(item, {})

    finding = next(finding for finding in findings if finding.metadata["rule"] == rule)
    assert value not in finding.matched


async def test_ignores_lookalike_ordinary_text() -> None:
    text = (
        "I use scikit-learn and sk-learn for the task-management dashboard. "
        "Our asiapacificregion123 team owns the akiaexamplenotakey001 project."
    )
    item = GuardItem(request_id="r1", stage="input", text=text)

    assert await SecretsClassifier().classify(item, {}) == []
