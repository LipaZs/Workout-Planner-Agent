import functools
import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from state import WorkoutGraphState, create_graph_state
from tool_runner import run_tool

DEFAULT_MAX_STEPS = 8


def traced(name: str):
    """Decorator that records 'NODE:EVENT' in state['trace'] via the list reducer."""
    def deco(fn: Callable[[WorkoutGraphState], Dict[str, Any]]):
        @functools.wraps(fn)
        def wrapper(state: WorkoutGraphState) -> Dict[str, Any]:
            upd = fn(state)
            label = f"{name}:{upd['event']}" if "event" in upd else name
            return {**upd, "trace": [label]}
        return wrapper
    return deco


# ---------------------------------------------------------------------------
# 1. Nodes (each returns a partial state update)
# ---------------------------------------------------------------------------
@traced("CLASSIFY")
def classify_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Checks for missing joint info and classifies symptom severity via run_tool."""
    if state["step_count"] >= state["max_steps"]:
        return {"event": "BUDGET_EXHAUSTED"}

    full_text = " ".join(state["user_texts"]).strip()
    lower_text = full_text.lower()

    # Check if the joint is mentioned (supports Hebrew & English)
    has_knee = ("ברך" in full_text) or ("ברכיים" in full_text) or ("knee" in lower_text)
    if not has_knee:
        return {
            "question": "באיזה מפרק את מרגישה אי נוחות?",
            "event": "MISSING_INFO",
        }

    # Classify symptom severity using the safe tool wrapper
    res = run_tool("classify_symptom_severity", {"complaint_text": full_text})
    step_count = state["step_count"] + 1
    result_entry = {"tool": "classify_symptom_severity", "result": res}

    if res.get("status") != "success":
        return {
            "step_count": step_count,
            "results": [result_entry],
            "event": "STEP_FAILED",
        }

    severity = res.get("severity", "SEVERE_OR_UNCERTAIN")
    if not res.get("allow_swap", False):
        return {
            "step_count": step_count,
            "symptom_severity": severity,
            "results": [result_entry],
            "event": "REFER_DOCTOR",
        }

    return {
        "step_count": step_count,
        "symptom_severity": severity,
        "avoid_joints": ["knees"],
        "question": "",
        "results": [result_entry],
        "event": "PROCEED",
    }


@traced("ASK_USER")
def ask_user_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Pauses execution with interrupt() until the user clarifies the affected joint."""
    reply = interrupt({"question": state["question"]})
    return {
        "user_texts": [str(reply)],
        "question": "",
        "event": "USER_REPLIED",
    }


@traced("PLAN")
def plan_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Builds the deterministic step-by-step execution plan as data."""
    steps: List[Dict[str, Any]] = []
    if not state["current_plan"]:
        steps.append({
            "action": "get_base_routine",
            "args": {"goal": state["goal"], "level": state["level"]},
        })
    steps.append({"action": "scan_and_replace_knees", "args": {"avoid_joints": state["avoid_joints"]}})
    steps.append({"action": "validate_final_plan", "args": {"avoid_joints": state["avoid_joints"]}})
    return {
        "plan": steps,
        "cursor": 0,
        "event": "PLAN_READY",
    }


@traced("EXECUTE")
def execute_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Executes one planned step per loop iteration with budget & error handling."""
    if state["step_count"] >= state["max_steps"]:
        return {"event": "BUDGET_EXHAUSTED"}

    step_spec = state["plan"][state["cursor"]]
    action = step_spec["action"]
    step_count = state["step_count"] + 1

    if action == "get_base_routine":
        res = run_tool("get_base_routine", step_spec["args"])
        entry = {"tool": "get_base_routine", "result": res}
        if res.get("status") != "success":
            return {"step_count": step_count, "results": [entry], "event": "STEP_FAILED"}
        cursor = state["cursor"] + 1
        return {
            "step_count": step_count,
            "current_plan": res["plan"],
            "cursor": cursor,
            "results": [entry],
            "done_calls": [f"get_base_routine:{state['level']}"],
            "event": "PLAN_DONE" if cursor >= len(state["plan"]) else "STEP_OK",
        }

    if action == "scan_and_replace_knees":
        avoid = step_spec["args"]["avoid_joints"]
        val_res = run_tool("validate_workout_plan", {"plan": state["current_plan"], "avoid_joints": avoid})
        entries = [{"tool": "validate_workout_plan", "result": val_res}]
        if val_res.get("status") != "success":
            return {"step_count": step_count, "results": entries, "event": "STEP_FAILED"}

        knee_exercises = [v["exercise_id"] for v in val_res.get("violations", [])]
        replacements: Dict[str, str] = {}
        for ex_id in knee_exercises:
            alt_res = run_tool(
                "find_alternative_exercise",
                {"current_exercise_id": ex_id, "avoid_joints": avoid},
            )
            entries.append({"tool": "find_alternative_exercise", "result": alt_res})
            if alt_res.get("status") != "success":
                return {"step_count": step_count, "results": entries, "event": "STEP_FAILED"}
            replacements[ex_id] = alt_res["alternative_exercise"]

        proposed_plan = [replacements.get(ex, ex) for ex in state["current_plan"]]
        cursor = state["cursor"] + 1
        return {
            "step_count": step_count,
            "pending_plan": proposed_plan,
            "cursor": cursor,
            "results": entries,
            "done_calls": ["scan_and_replace_knees"],
            "event": "PLAN_DONE" if cursor >= len(state["plan"]) else "STEP_OK",
        }

    if action == "validate_final_plan":
        avoid = step_spec["args"]["avoid_joints"]
        candidate = state["pending_plan"] or state["current_plan"]
        val_res = run_tool("validate_workout_plan", {"plan": candidate, "avoid_joints": avoid})
        entry = {"tool": "validate_workout_plan", "result": val_res}
        if val_res.get("status") != "success" or not val_res.get("is_valid", False):
            return {"step_count": step_count, "results": [entry], "event": "STEP_FAILED"}

        cursor = state["cursor"] + 1
        return {
            "step_count": step_count,
            "cursor": cursor,
            "results": [entry],
            "done_calls": ["validate_final_plan"],
            "question": f"אני מציעה להחליף את האימון ל: {candidate}. מאשרת?",
            "event": "NEEDS_APPROVAL",
        }

    return {"step_count": step_count, "event": "STEP_FAILED"}


@traced("AWAIT_APPROVAL")
def await_approval_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Pauses for explicit user approval before modifying the workout plan."""
    decision = interrupt({"question": state["question"]})
    approved = decision is True or str(decision).strip().lower() in ("כן", "מאשרת", "כן, מאשרת", "yes", "true")
    return {
        "user_confirmed": approved,
        "question": "",
        "event": "APPROVED" if approved else "REJECTED",
    }


@traced("APPLY_PLAN")
def apply_plan_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Commits the approved plan via apply_session_state and resets user_confirmed."""
    if state["step_count"] >= state["max_steps"]:
        return {"event": "BUDGET_EXHAUSTED"}

    session_proxy: Dict[str, Any] = {
        "current_plan": list(state["current_plan"]),
        "avoid_joints": list(state["avoid_joints"]),
        "user_confirmed": state["user_confirmed"],
        "swap_count": state["swap_count"],
    }
    res = run_tool(
        "apply_session_state",
        {
            "state": session_proxy,
            "new_plan": state["pending_plan"],
            "new_avoid_joints": state["avoid_joints"],
            "is_swap": True,
        },
    )
    step_count = state["step_count"] + 1
    entry = {"tool": "apply_session_state", "result": res}
    if res.get("status") != "success":
        return {
            "step_count": step_count,
            "user_confirmed": False,
            "results": [entry],
            "event": "STEP_FAILED",
        }

    return {
        "step_count": step_count,
        "current_plan": res["updated_plan"],
        "pending_plan": [],
        "swap_count": res["swap_count"],
        "user_confirmed": False,
        "results": [entry],
        "event": "APPLIED",
    }


@traced("RESPOND")
def respond_node(state: WorkoutGraphState) -> Dict[str, Any]:
    """Composes the final response based on whether the swap was applied or rejected."""
    if state["pending_plan"]:
        return {
            "pending_plan": [],
            "user_confirmed": False,
            "status": "DONE",
            "answer": "בסדר, האימון נשאר כמו שהוא ללא שינוי.",
            "event": "ANSWER_SENT",
        }
    return {
        "status": "DONE",
        "answer": f"האימון עודכן בהצלחה לתרגילים בטוחים לברכיים: {state['current_plan']}",
        "event": "ANSWER_SENT",
    }


def make_terminal_node(status_name: str, message: str):
    @traced(status_name)
    def terminal_node(state: WorkoutGraphState) -> Dict[str, Any]:
        return {"status": status_name, "answer": message, "user_confirmed": False}
    return terminal_node


# ---------------------------------------------------------------------------
# 2. Conditional Routing Maps & Graph Builder
# ---------------------------------------------------------------------------
AFTER_CLASSIFY = {
    "MISSING_INFO": "ask_user",
    "REFER_DOCTOR": "refer_doctor",
    "PROCEED": "plan",
    "STEP_FAILED": "failed",
    "BUDGET_EXHAUSTED": "stopped_budget",
}

AFTER_EXECUTE = {
    "STEP_OK": "execute",
    "PLAN_DONE": "respond",
    "NEEDS_APPROVAL": "await_approval",
    "STEP_FAILED": "failed",
    "BUDGET_EXHAUSTED": "stopped_budget",
}

AFTER_APPROVAL = {
    "APPROVED": "apply_plan",
    "REJECTED": "respond",
}

AFTER_APPLY = {
    "APPLIED": "respond",
    "STEP_FAILED": "failed",
    "BUDGET_EXHAUSTED": "stopped_budget",
}


def by_event(state: WorkoutGraphState) -> str:
    return state["event"]


def build_workout_graph(checkpointer=None):
    """Builds and compiles the LangGraph StateGraph for the Workout Planner Agent."""
    builder = StateGraph(WorkoutGraphState)

    builder.add_node("classify", classify_node)
    builder.add_node("ask_user", ask_user_node)
    builder.add_node("plan", plan_node)
    builder.add_node("execute", execute_node)
    builder.add_node("await_approval", await_approval_node)
    builder.add_node("apply_plan", apply_plan_node)
    builder.add_node("respond", respond_node)
    builder.add_node(
        "refer_doctor",
        make_terminal_node(
            "REFER_DOCTOR",
            "זה לא נשמע כמו אי נוחות קלה. עדיף להפסיק את האימון ולפנות לרופא.",
        ),
    )
    builder.add_node(
        "failed",
        make_terminal_node(
            "FAILED",
            "לא הצלחתי להשלים את הבקשה כרגע עקב תקלה בכלי. נסי שוב מאוחר יותר.",
        ),
    )
    builder.add_node(
        "stopped_budget",
        make_terminal_node(
            "STOPPED_BUDGET",
            "עצרתי בצורה מבוקרת: נגמר תקציב הצעדים המותר להרצה.",
        ),
    )

    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", by_event, AFTER_CLASSIFY)
    builder.add_edge("ask_user", "classify")
    builder.add_edge("plan", "execute")
    builder.add_conditional_edges("execute", by_event, AFTER_EXECUTE)
    builder.add_conditional_edges("await_approval", by_event, AFTER_APPROVAL)
    builder.add_conditional_edges("apply_plan", by_event, AFTER_APPLY)
    builder.add_edge("respond", END)
    for term in ("refer_doctor", "failed", "stopped_budget"):
        builder.add_edge(term, END)

    return builder.compile(checkpointer=checkpointer)


# ---------------------------------------------------------------------------
# 3. Helper to generate and save the 4 required execution traces
# ---------------------------------------------------------------------------
def generate_all_traces() -> Dict[str, Any]:
    """Runs the 4 required paths with stream updates and saves them to docs/traces/."""
    traces_dir = Path(__file__).resolve().parent.parent / "docs" / "traces"
    traces_dir.mkdir(parents=True, exist_ok=True)

    # Path 1: Success with existing data (mild knee discomfort + user approval)
    g1 = build_workout_graph(checkpointer=InMemorySaver())
    cfg1 = {"configurable": {"thread_id": "trace-success"}}
    stream_1 = []
    for chunk in g1.stream(create_graph_state("יש לי אי נוחות קלה בברך"), cfg1, stream_mode="updates"):
        stream_1.append({k: ("<interrupt>" if k == "__interrupt__" else list(v.keys())) for k, v in chunk.items()})
    out1 = g1.invoke(Command(resume=True), cfg1)
    with open(traces_dir / "graph_trace_success.json", "w", encoding="utf-8") as f:
        json.dump(
            {"path": "success", "stream_updates": stream_1, "trace": out1["trace"],
             "status": out1["status"], "final_plan": out1["current_plan"]},
            f, ensure_ascii=False, indent=2,
        )

    # Path 2: Missing information -> interrupt -> resume with Command(resume=...)
    g2 = build_workout_graph(checkpointer=InMemorySaver())
    cfg2 = {"configurable": {"thread_id": "trace-missing-info"}}
    paused = g2.invoke(create_graph_state("יש לי אי נוחות קלה"), cfg2)
    interrupt_payload = paused["__interrupt__"][0].value
    g2.invoke(Command(resume="בברך"), cfg2)
    out2 = g2.invoke(Command(resume=True), cfg2)
    with open(traces_dir / "graph_trace_missing_info.json", "w", encoding="utf-8") as f:
        json.dump(
            {"path": "missing_info_interrupt_resume", "interrupt_question": interrupt_payload,
             "trace": out2["trace"], "user_texts": out2["user_texts"], "status": out2["status"]},
            f, ensure_ascii=False, indent=2,
        )

    # Path 3: Transient error -> retry inside run_tool -> recovery & success
    import tool_runner
    real_alt = tool_runner.TOOLS["find_alternative_exercise"]
    calls = {"n": 0}

    def flaky_alt(**kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("Temporary DB timeout")
        return real_alt(**kw)

    tool_runner.TOOLS["find_alternative_exercise"] = flaky_alt
    try:
        g3 = build_workout_graph(checkpointer=InMemorySaver())
        cfg3 = {"configurable": {"thread_id": "trace-transient-retry"}}
        g3.invoke(create_graph_state("יש לי אי נוחות קלה בברך"), cfg3)
        out3 = g3.invoke(Command(resume=True), cfg3)
    finally:
        tool_runner.TOOLS["find_alternative_exercise"] = real_alt

    with open(traces_dir / "graph_trace_transient_error.json", "w", encoding="utf-8") as f:
        json.dump(
            {"path": "transient_error_retry", "trace": out3["trace"],
             "status": out3["status"], "results": out3["results"]},
            f, ensure_ascii=False, indent=2,
        )

    # Path 4: Step budget exhaustion (max_steps = 2)
    g4 = build_workout_graph(checkpointer=InMemorySaver())
    cfg4 = {"configurable": {"thread_id": "trace-budget-exhausted"}}
    out4 = g4.invoke(create_graph_state("יש לי אי נוחות קלה בברך", max_steps=2), cfg4)
    with open(traces_dir / "graph_trace_budget_exhausted.json", "w", encoding="utf-8") as f:
        json.dump(
            {"path": "budget_exhausted", "trace": out4["trace"],
             "step_count": out4["step_count"], "max_steps": out4["max_steps"], "status": out4["status"]},
            f, ensure_ascii=False, indent=2,
        )

    return {"success": out1["status"], "missing_info": out2["status"],
            "transient": out3["status"], "budget": out4["status"]}


if __name__ == "__main__":
    summary = generate_all_traces()
    print("Generated 4 graph traces:", summary)