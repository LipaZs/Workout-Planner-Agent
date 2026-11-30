# Author: Shani Haimovich
# The agent loop (lessons 1, 3): decide -> run a tool -> observe -> decide again.
# The "model" here is a MOCK model: simple rules instead of a real LLM,
# so everything runs with no API key and no cost.

import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import tool_runner
from tool_runner import run_tool
from state import create_session_state, append_message, build_context

MAX_STEPS = 8   # one step = one decision of the loop (a retry inside run_tool is not a new step)


# ---------------------------------------------------------------
# 1. The MOCK model: looks at what we know so far and picks the next action
# ---------------------------------------------------------------
def mock_model(state, user_message, obs):
    # a) No workout yet -> get the base workout
    if "plan" not in obs:
        return {"kind": "tool", "name": "get_base_routine",
                "args": {"goal": state["goal"], "level": state["level"]}}

    # b) We don't know where it hurts -> ask the user
    if "ברך" not in user_message and "knee" not in user_message.lower():
        return {"kind": "clarify", "text": "באיזה מפרק את מרגישה אי נוחות?"}

    # c) How serious is it?
    if "severity" not in obs:
        return {"kind": "tool", "name": "classify_symptom_severity",
                "args": {"complaint_text": user_message}}
    if not obs["severity"]["allow_swap"]:
        return {"kind": "final",
                "text": "זה לא נשמע כמו אי נוחות קלה. עדיף להפסיק את האימון ולפנות לרופא."}

    # d) Which exercises in the workout load the knee?
    if "knee_exercises" not in obs:
        return {"kind": "tool", "name": "validate_workout_plan",
                "args": {"plan": obs["plan"], "avoid_joints": ["knees"]}}

    # e) Find a safe replacement for each of them
    for exercise in obs["knee_exercises"]:
        if exercise not in obs["replacements"]:
            return {"kind": "tool", "name": "find_alternative_exercise",
                    "args": {"current_exercise_id": exercise, "avoid_joints": ["knees"]}}

    # f) Check that the new workout is really safe
    new_plan = [obs["replacements"].get(ex, ex) for ex in obs["plan"]]
    if "new_plan_is_safe" not in obs:
        return {"kind": "tool", "name": "validate_workout_plan",
                "args": {"plan": new_plan, "avoid_joints": ["knees"]}}

    # g) Ask the user before changing anything
    return {"kind": "ask_approval", "new_plan": new_plan,
            "text": f"אני מציעה להחליף את האימון ל: {new_plan}. מאשרת?"}


# ---------------------------------------------------------------
# 2. Save what a tool returned into the observations
# ---------------------------------------------------------------
def observe(obs, name, args, result):
    if name == "get_base_routine":
        obs["plan"] = result["plan"]
    elif name == "classify_symptom_severity":
        obs["severity"] = result
    elif name == "validate_workout_plan" and "knee_exercises" not in obs:
        obs["knee_exercises"] = [v["exercise_id"] for v in result.get("violations", [])]
    elif name == "validate_workout_plan":
        obs["new_plan_is_safe"] = result["is_valid"]
    elif name == "find_alternative_exercise":
        obs["replacements"][args["current_exercise_id"]] = result["alternative_exercise"]


# ---------------------------------------------------------------
# 3. The loop
# ---------------------------------------------------------------
def run_agent(state, user_message):
    append_message(state, "user", user_message)
    obs = {"replacements": {}}
    trace = []

    for step in range(1, MAX_STEPS + 1):
        state["step_count"] = step
        action = mock_model(state, user_message, obs)

        # The loop stops on: a final answer, a question, or a request for approval
        if action["kind"] in ("final", "clarify", "ask_approval"):
            trace.append({"step": step, "decision": action["kind"], "text": action["text"]})
            if action["kind"] == "ask_approval":
                state["pending_plan"] = action["new_plan"]
            append_message(state, "assistant", action["text"])
            return action, trace

        # Otherwise: run the tool through run_tool (validation + retry)
        result = run_tool(action["name"], action["args"])
        trace.append({"step": step, "decision": "tool", "tool": action["name"],
                      "args": action["args"], "result": result})
        append_message(state, "tool", f"{action['name']}: {result.get('status')}")

        # A tool failed -> stop in a controlled way
        if result.get("status") != "success":
            action = {"kind": "failed", "text": "לא הצלחתי להשלים את הבקשה כרגע. נסי שוב מאוחר יותר."}
            trace.append({"step": step, "decision": "failed", "error": result.get("error_type")})
            return action, trace

        observe(obs, action["name"], action["args"], result)

    trace.append({"step": MAX_STEPS, "decision": "budget_exhausted"})
    return {"kind": "budget_exhausted", "text": "עצרתי: נגמר תקציב הצעדים."}, trace


# ---------------------------------------------------------------
# 4. The user answers the approval question.
#    Only THIS code (not the model) can set user_confirmed = True.
# ---------------------------------------------------------------
def handle_approval(state, user_answer):
    append_message(state, "user", user_answer)
    trace = []

    if "pending_plan" not in state:
        trace.append({"decision": "nothing_to_approve"})
        return trace

    if user_answer.strip() not in ("כן", "מאשרת", "כן, מאשרת", "yes"):
        state.pop("pending_plan", None)
        trace.append({"decision": "rejected", "text": "בסדר, האימון נשאר כמו שהוא."})
        return trace

    state["user_confirmed"] = True
    result = run_tool("apply_session_state", {"state": state,
                                              "new_plan": state.pop("pending_plan"),
                                              "new_avoid_joints": ["knees"]})
    state["user_confirmed"] = False
    trace.append({"decision": "tool", "tool": "apply_session_state", "result": result})
    append_message(state, "assistant", "האימון עודכן.")
    return trace


def save_trace(trace, file_name):
    folder = Path(__file__).resolve().parent.parent / "docs" / "traces"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / file_name, "w", encoding="utf-8") as f:
        json.dump(trace, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------
# 5. Generate both required traces + context comparison data
# ---------------------------------------------------------------
if __name__ == "__main__":
    # Run 1: Normal successful flow
    s_ok = create_session_state("demo_success")
    act1, tr1 = run_agent(s_ok, "יש לי אי נוחות קלה בברך")
    tr2 = handle_approval(s_ok, "כן, מאשרת")
    save_trace({"scenario": "normal_success", "steps": tr1 + tr2, "final_plan": s_ok["current_plan"]}, "trace_success.json")

    # Run 2: Transient failure recovery flow
    real_tool = tool_runner.TOOLS["find_alternative_exercise"]
    calls = {"count": 0}

    def flaky_alt(**args):
        calls["count"] += 1
        if calls["count"] == 1:
            raise TimeoutError("Temporary database timeout")
        return real_tool(**args)

    tool_runner.TOOLS["find_alternative_exercise"] = flaky_alt
    try:
        s_retry = create_session_state("demo_retry")
        act_r, tr_r = run_agent(s_retry, "יש לי אי נוחות קלה בברך")
    finally:
        tool_runner.TOOLS["find_alternative_exercise"] = real_tool
    save_trace({"scenario": "transient_failure_retry", "steps": tr_r}, "trace_transient_failure.json")

    # Context comparison ('full' vs 'compact')
    full_ctx = build_context(s_ok, mode="full")
    compact_ctx = build_context(s_ok, mode="compact")
    print(json.dumps({
        "success_action": act1["kind"],
        "final_plan": s_ok["current_plan"],
        "full_context": {"messages": len(full_ctx), "chars": sum(len(str(m)) for m in full_ctx)},
        "compact_context": {"messages": len(compact_ctx), "chars": sum(len(str(m)) for m in compact_ctx)},
    }, ensure_ascii=False, indent=2))