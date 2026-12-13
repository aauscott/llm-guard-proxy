import json
import logging
from typing import Any

from llm_guard_proxy.guards.pipeline import GuardResult
from llm_guard_proxy.models import GuardFinding
from llm_guard_proxy.policy.engine import action_for_finding
from llm_guard_proxy.policy.schema import Policy


logger = logging.getLogger("llm_guard_proxy.audit")

# Metadata keys that identify the rule behind a finding, depending on the classifier:
# rule names (secrets, regex), hazard codes (Llama Guard), heuristic patterns
# (prompt injection), and exception types (classifier errors).
_RULE_KEYS = ("rule", "hazard_code", "pattern", "error_type")


def configure_logging(level: str) -> None:
    formatter = logging.Formatter(
        fmt="%(levelname)s: %(asctime)s.%(msecs)03d P:%(process)d T:%(thread)d %(filename)s:%(lineno)d %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    root_logger = logging.getLogger()
    root_logger.setLevel(level.upper())

    if root_logger.handlers:
        for handler in root_logger.handlers:
            handler.setFormatter(formatter)
            handler.setLevel(level.upper())
    else:
        handler = logging.StreamHandler()
        handler.setFormatter(formatter)
        handler.setLevel(level.upper())
        root_logger.addHandler(handler)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(logger_name)
        for handler in uvicorn_logger.handlers:
            handler.setFormatter(formatter)
            handler.setLevel(level.upper())


def audit_guard(
    *,
    request_id: str,
    stage: str,
    policy: Policy,
    result: GuardResult,
    log_prompts: bool = False,
    text: str | None = None,
) -> None:
    payload: dict[str, Any] = {
        "request_id": request_id,
        "stage": stage,
        "decision": result.decision.action,
        "policy_name": policy.name,
        "classifiers_run": result.classifiers_run,
        "findings_count": len(result.decision.findings),
        "findings": [_finding_summary(policy, finding) for finding in result.decision.findings],
        "blocked_categories": result.decision.blocked_categories,
        "latency_ms": round(result.latency_ms, 2),
    }
    if log_prompts:
        payload["text"] = text
    logger.info(json.dumps(payload, sort_keys=True), stacklevel=2)


def _finding_summary(policy: Policy, finding: GuardFinding) -> dict[str, Any]:
    """Describe which rule fired and what it decided, without the matched text."""
    rule = next(
        (finding.metadata[key] for key in _RULE_KEYS if finding.metadata.get(key)),
        None,
    )
    return {
        "classifier": finding.classifier,
        "rule": rule,
        "category": finding.category,
        "severity": finding.severity,
        "confidence": finding.confidence,
        "action": action_for_finding(policy, finding),
    }
