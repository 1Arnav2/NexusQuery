"""tests/test_confidence_router.py — Unit tests for the 80/20 routing decision."""

import pytest
from unittest.mock import MagicMock
from nexusquery.core.confidence_router import ConfidenceRouter
from nexusquery.core.rag_engine import RAGResult


def _make_rag_result(confidence: str) -> RAGResult:
    return RAGResult(
        answer="Some answer.",
        confidence=confidence,
        sources=[{"source": "test.txt"}],
        chunks=[],
    )


@pytest.fixture
def router():
    return ConfidenceRouter()


def test_high_confidence_no_escalation(router):
    result = _make_rag_result("high")
    escalate, reason = router.should_escalate(result, force_deep=False, chunk_count=10)
    assert escalate is False
    assert reason == "high_confidence"


def test_low_confidence_escalates(router):
    result = _make_rag_result("low")
    escalate, reason = router.should_escalate(result, force_deep=False, chunk_count=10)
    assert escalate is True
    assert reason == "low_confidence"


def test_force_deep_always_escalates(router):
    """!deep always triggers RLM regardless of confidence."""
    result = _make_rag_result("high")
    escalate, reason = router.should_escalate(result, force_deep=True, chunk_count=10)
    assert escalate is True
    assert reason == "manual_override"


def test_no_documents_no_escalation(router):
    """Empty knowledge base should short-circuit, not trigger RLM."""
    result = _make_rag_result("low")
    escalate, reason = router.should_escalate(result, force_deep=False, chunk_count=0)
    assert escalate is False
    assert reason == "no_documents"


def test_explain_messages_exist(router):
    for reason in ("no_documents", "manual_override", "high_confidence", "low_confidence"):
        msg = router.explain(True, reason)
        assert isinstance(msg, str) and len(msg) > 0
