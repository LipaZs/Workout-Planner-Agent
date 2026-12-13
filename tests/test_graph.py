import sys
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import tool_runner
from graph import build_workout_graph
from state import create_graph_state


def _cfg(thread_id: str, **extra):
    return {"configurable": {"thread_id": thread_id}, **extra}


# ---------------------------------------------------------------------------
# Path 1: Existing data (Success path with human approval)
# ---------------------------------------------------------------------------
def test_graph_success_path():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg = _cfg("test-success")

    paused = graph.invoke(create_graph_state("יש לי אי נוחות קלה בברך"), cfg)
    assert "__interrupt__" in paused
    assert "מאשרת" in paused["__interrupt__"][0].value["question"]
    assert graph.get_state(cfg).next == ("await_approval",)

    out = graph.invoke(Command(resume=True), cfg)
    assert out["status"] == "DONE"
    assert out["swap_count"] == 1
    assert out["user_confirmed"] is False
    assert "air_squat" not in out["current_plan"]
    assert "CLASSIFY:PROCEED" in out["trace"]
    assert "APPLY_PLAN:APPLIED" in out["trace"]


# ---------------------------------------------------------------------------
# Path 2: Missing info -> interrupt() -> Command(resume=...)
# ---------------------------------------------------------------------------
def test_graph_missing_info_interrupt_and_resume():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg = _cfg("test-missing-info")

    paused1 = graph.invoke(create_graph_state("יש לי אי נוחות קלה"), cfg)
    assert "__interrupt__" in paused1
    assert "מפרק" in paused1["__interrupt__"][0].value["question"]
    assert graph.get_state(cfg).next == ("ask_user",)
    assert paused1["step_count"] == 0

    paused2 = graph.invoke(Command(resume="בברך"), cfg)
    assert "__interrupt__" in paused2
    assert graph.get_state(cfg).next == ("await_approval",)

    done = graph.invoke(Command(resume="כן, מאשרת"), cfg)
    assert done["status"] == "DONE"
    assert done["user_texts"] == ["יש לי אי נוחות קלה", "בברך"]
    assert "ASK_USER:USER_REPLIED" in done["trace"]


# ---------------------------------------------------------------------------
# Path 3: Transient tool failure -> retry -> recovery
# ---------------------------------------------------------------------------
def test_graph_transient_error_retries_and_succeeds():
    real_alt = tool_runner.TOOLS["find_alternative_exercise"]
    calls = {"n": 0}

    def flaky_alt(**kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("Temporary timeout")
        return real_alt(**kw)

    tool_runner.TOOLS["find_alternative_exercise"] = flaky_alt
    try:
        graph = build_workout_graph(checkpointer=InMemorySaver())
        cfg = _cfg("test-transient")
        graph.invoke(create_graph_state("יש לי אי נוחות קלה בברך"), cfg)
        out = graph.invoke(Command(resume=True), cfg)
    finally:
        tool_runner.TOOLS["find_alternative_exercise"] = real_alt

    assert out["status"] == "DONE"
    assert calls["n"] >= 2
    alt_entries = [r["result"] for r in out["results"] if r["tool"] == "find_alternative_exercise"]
    assert any(entry.get("attempts") == 2 for entry in alt_entries)


# ---------------------------------------------------------------------------
# Path 4: Step budget exhaustion (max_steps)
# ---------------------------------------------------------------------------
def test_graph_budget_exhaustion():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg = _cfg("test-budget")

    out = graph.invoke(create_graph_state("יש לי אי נוחות קלה בברך", max_steps=2), cfg)
    assert out["status"] == "STOPPED_BUDGET"
    assert out["step_count"] == 2
    assert out["trace"][-2:] == ["EXECUTE:BUDGET_EXHAUSTED", "STOPPED_BUDGET"]


# ---------------------------------------------------------------------------
# Additional Safety & Isolation Checks (Medical boundary, Rejection, Threads, Limit)
# ---------------------------------------------------------------------------
def test_graph_medical_escalation_stops_and_refers_to_doctor():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg = _cfg("test-medical")

    out = graph.invoke(create_graph_state("יש לי כאב חד ונפיחות בברך"), cfg)
    assert out["status"] == "REFER_DOCTOR"
    assert out["current_plan"] == []
    assert "CLASSIFY:REFER_DOCTOR" in out["trace"]


def test_graph_rejected_approval_keeps_original_plan():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg = _cfg("test-reject")

    paused = graph.invoke(create_graph_state("יש לי אי נוחות קלה בברך"), cfg)
    original_plan = list(paused["current_plan"])

    out = graph.invoke(Command(resume=False), cfg)
    assert out["status"] == "DONE"
    assert out["current_plan"] == original_plan
    assert out["swap_count"] == 0
    assert "AWAIT_APPROVAL:REJECTED" in out["trace"]


def test_graph_threads_are_isolated():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg_a = _cfg("thread-a")
    cfg_b = _cfg("thread-b")

    # Thread A pauses for missing joint info
    graph.invoke(create_graph_state("יש לי אי נוחות קלה"), cfg_a)
    assert graph.get_state(cfg_a).next == ("ask_user",)

    # Thread B runs independently to medical referral
    out_b = graph.invoke(create_graph_state("כאב חד בברך"), cfg_b)
    assert out_b["status"] == "REFER_DOCTOR"

    # Thread A resumes and completes without any interference from Thread B
    graph.invoke(Command(resume="בברך"), cfg_a)
    out_a = graph.invoke(Command(resume=True), cfg_a)
    assert out_a["status"] == "DONE"
    assert out_a["user_texts"] == ["יש לי אי נוחות קלה", "בברך"]
    assert out_b["user_texts"] == ["כאב חד בברך"]


def test_graph_recursion_limit_safety_net():
    graph = build_workout_graph(checkpointer=InMemorySaver())
    cfg = _cfg("test-recursion-limit", recursion_limit=3)

    with pytest.raises(GraphRecursionError):
        graph.invoke(create_graph_state("יש לי אי נוחות קלה בברך"), cfg)