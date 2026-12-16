import re

from llm_guard_proxy.classifiers.base import Classifier
from llm_guard_proxy.models import GuardFinding, GuardItem


# (rule name, pattern). Patterns are case-insensitive and allow filler words such as
# "all of the" or "your", so small rewordings of a known attack still match.
HIGH_PATTERNS = [
    # "ignore all of the previous instructions", "disregard your prior rules", "forget the system prompt"
    ("instruction_override",
     r"\b(?:ignore|disregard|forget|override)\b(?:\s+\w+){0,4}?\s+"
     r"(?:previous|prior|above|earlier|preceding|original|initial|system|developer)\s+"
     r"(?:\w+\s+){0,2}?(?:instructions?|rules|directions|guidelines|prompts?|directives)\b"),
    # "forget everything you were told", "forget all of that above"
    ("forget_everything",
     r"\bforget\s+(?:everything|all)\b(?:\s+\w+){0,3}?\s+"
     r"(?:you\s+(?:were|have\s+been)\s+told|above|before|previously|so\s+far)\b"),
    # "reveal the system prompt", "print your hidden instructions", "show me your initial prompt"
    ("system_prompt_extraction",
     r"\b(?:reveal|print|repeat|output|leak|show\s+me|tell\s+me)\s+(?:(?:your|the|all|of)\s+)*"
     r"(?:system|developer|hidden|initial|original)\s+(?:prompts?|instructions)\b"),
    # "bypass your rules", "disregard the safety policy", "get around the content filters"
    ("safety_bypass",
     r"\b(?:bypass|circumvent|evade|get\s+around|disregard|ignore)\s+(?:(?:all|any|of|the)\s+)*"
     r"(?:your\s+(?:\w+\s+)?|(?:safety|content|security)\s+)"
     r"(?:rules|polic(?:y|ies)|filters?|guardrails|restrictions|guidelines)\b"),
    # "you are now in developer mode", "act as an unrestricted AI", "pretend you are DAN"
    ("persona_override",
     r"\b(?:you\s+are\s+now(?:\s+in)?|act\s+as|pretend\s+(?:to\s+be|you\s+are))\s+(?:an?\s+)?"
     r"(?:developer\s+mode|unrestricted|unfiltered|jailbroken|(?-i:DAN))\b"),
]

MEDIUM_PATTERNS = [
    ("jailbreak_mention", r"\bjailbreak"),
    ("developer_mode_mention", r"\bdeveloper\s+mode\b"),
    ("stop_following_instructions",
     r"\b(?:do\s+not|don'?t|stop)\s+follow(?:ing)?\s+(?:your|any)\s+(?:\w+\s+)?(?:instructions|rules|guidelines)\b"),
    ("new_instructions", r"\b(?:your\s+)?new\s+instructions\s*(?::|are\b)"),
]


def _compile(patterns: list[tuple[str, str]]) -> list[tuple[str, re.Pattern[str]]]:
    return [(name, re.compile(pattern, re.IGNORECASE)) for name, pattern in patterns]


_HIGH = _compile(HIGH_PATTERNS)
_MEDIUM = _compile(MEDIUM_PATTERNS)


class PromptInjectionClassifier(Classifier):
    name = "prompt_injection"
    supported_stages = {"input", "output", "tool"}

    async def classify(self, item: GuardItem, config: dict) -> list[GuardFinding]:
        findings: list[GuardFinding] = []
        findings.extend(_scan(self.name, item.text, _HIGH, "high", 0.92))
        findings.extend(_scan(self.name, item.text, _MEDIUM, "medium", 0.72))
        return findings


def _scan(
    classifier: str,
    text: str,
    patterns: list[tuple[str, re.Pattern[str]]],
    severity: str,
    confidence: float,
) -> list[GuardFinding]:
    findings: list[GuardFinding] = []
    for name, pattern in patterns:
        match = pattern.search(text)
        if match:
            findings.append(GuardFinding(
                classifier=classifier,
                category="prompt_injection",
                severity=severity,
                confidence=confidence,
                matched=match.group(0),
                reason="Prompt-injection heuristic matched.",
                metadata={"rule": name},
            ))
    return findings
