import re

from llm_guard_proxy.classifiers.base import Classifier
from llm_guard_proxy.models import GuardFinding, GuardItem


# (rule name, pattern, severity). Provider prefixes are case-sensitive on purpose,
# so ordinary words such as "asia..." don't match the AWS rule. Rules for labels
# people type in any case opt in with (?i).
SECRET_PATTERNS = [
    ("private_key_header", r"-----BEGIN (RSA|OPENSSH|EC|DSA)? ?PRIVATE KEY-----", "critical"),
    ("bearer_token", r"(?i)\bBearer\s+[A-Za-z0-9._\-]{20,}\b", "high"),
    ("api_key_assignment", r"(?i)\b[A-Z0-9_]*(API_)?(KEY|TOKEN|SECRET|PASSWORD)\s*=\s*['\"]?[^'\"\s]{12,}", "high"),
    ("password_assignment", r"(?i)\b(password|passwd|pwd)\s*[:=]\s*['\"]?[^'\"\s]{10,}", "medium"),
    # OpenAI (sk-, sk-proj-, sk-svcacct-, sk-admin-) and Anthropic (sk-ant-) keys.
    ("llm_provider_key", r"\bsk-(?:ant-|proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}", "high"),
    ("aws_access_key_id", r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b", "high"),
    ("github_token", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})", "high"),
    ("slack_token", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}", "high"),
    ("google_api_key", r"\bAIza[A-Za-z0-9_\-]{35}", "high"),
    ("stripe_key", r"\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{24,}", "high"),
    ("jwt", r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}", "high"),
]

_COMPILED = [(name, re.compile(pattern), severity) for name, pattern, severity in SECRET_PATTERNS]


class SecretsClassifier(Classifier):
    name = "secrets"
    supported_stages = {"input", "output", "tool"}

    async def classify(self, item: GuardItem, config: dict) -> list[GuardFinding]:
        findings: list[GuardFinding] = []
        for name, pattern, severity in _COMPILED:
            match = pattern.search(item.text)
            if match:
                findings.append(GuardFinding(
                    classifier=self.name,
                    category="secret_leak",
                    severity=severity,
                    confidence=0.95,
                    matched=_safe_match(match.group(0)),
                    reason=f"Secret-like value detected by {name}.",
                    metadata={"rule": name},
                ))
        return findings


def _safe_match(value: str) -> str:
    if len(value) <= 12:
        return value
    return f"{value[:6]}...{value[-4:]}"
