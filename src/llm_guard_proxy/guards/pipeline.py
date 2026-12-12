import asyncio
import logging
import time
from typing import Any

from llm_guard_proxy.classifiers.registry import CLASSIFIERS
from llm_guard_proxy.guards.normalize import normalize_text
from llm_guard_proxy.models import GuardFinding, GuardItem, PolicyDecision
from llm_guard_proxy.policy.engine import decide
from llm_guard_proxy.policy.schema import Policy


class GuardResult:
    def __init__(
        self,
        decision: PolicyDecision,
        classifiers_run: list[str],
        latency_ms: float,
    ) -> None:
        self.decision = decision
        self.classifiers_run = classifiers_run
        self.latency_ms = latency_ms


async def run_guard(item: GuardItem, policy: Policy, config: dict[str, Any] | None = None) -> GuardResult:
    config = config or {}
    # Rule classifiers read the normalized text. Llama Guard reads item.messages, which stay unchanged.
    item = item.model_copy(update={"text": normalize_text(item.text)})
    stage_config = policy.stages.get(item.stage)
    enabled = stage_config.enabled_classifiers if stage_config else []
    classifiers = [
        CLASSIFIERS[name]
        for name in enabled
        if name in CLASSIFIERS and item.stage in CLASSIFIERS[name].supported_stages
    ]
    started = time.perf_counter()

    tasks = [
        _run_classifier(
            classifier.name,
            classifier.classify(item, config),
            _classifier_timeout(classifier.name, config, policy),
            policy,
        )
        for classifier in classifiers
    ]
    results = await asyncio.gather(*tasks)
    findings = [finding for classifier_findings in results for finding in classifier_findings]
    latency_ms = (time.perf_counter() - started) * 1000
    return GuardResult(
        decision=decide(policy, findings),
        classifiers_run=[classifier.name for classifier in classifiers],
        latency_ms=latency_ms,
    )


def _classifier_timeout(name: str, config: dict[str, Any], policy: Policy) -> float:
    classifier_config = config.get(name, {})
    timeout_ms = classifier_config.get(
        "timeout_ms",
        config.get("_default_timeout_ms", policy.defaults.classifier_timeout_ms),
    )
    return timeout_ms / 1000


async def _run_classifier(name: str, coroutine: Any, timeout: float, policy: Policy) -> list[GuardFinding]:
    try:
        return await asyncio.wait_for(coroutine, timeout=timeout)
    except Exception as exc:
        logging.getLogger("llm_guard_proxy.audit").warning(
            "Classifier %s failed (%s); policy mode=%s", name, type(exc).__name__, policy.mode,
        )
        if policy.mode == "fail_closed":
            return [GuardFinding(
                classifier=name,
                category="classifier_error",
                severity="critical",
                confidence=1.0,
                reason=f"Classifier {name} failed or timed out.",
                metadata={"error_type": type(exc).__name__},
            )]
        return []
