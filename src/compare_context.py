# Author: Shani Haimovich
# Context comparison (component 4): the same question, asked twice -
# once with the FULL history and once with a COMPACT context
# (state summary + last message only).
# The answer comes from a MOCK model that can only use what is in the context.
# Run from the main project folder with:  python src/compare_context.py

from state import create_session_state, append_message, build_context

QUESTION = "אילו תרגילים כבר החלפנו לי היום, ולמה?"


def build_demo_conversation():
    """A scripted conversation with two swaps that already happened."""
    s = create_session_state("compare_demo")
    s["current_plan"] = ["glute_bridge", "frog_pumps", "forearm_plank", "wall_pushups"]
    s["avoid_joints"] = ["knees"]
    s["swap_count"] = 2
    append_message(s, "user", "יש לי אי נוחות קלה בברך בסקוואט")
    append_message(s, "assistant", "החלפתי: air_squat -> glute_bridge (עומס על הברך)")
    append_message(s, "user", "גם בבעיטות לאחור לא נוח לי בברך")
    append_message(s, "assistant", "החלפתי: donkey_kicks -> frog_pumps (נשען על הברכיים)")
    append_message(s, "user", "תודה! הפלאנק בסדר")
    append_message(s, "assistant", "מעולה, ממשיכים.")
    append_message(s, "user", QUESTION)
    return s


def mock_answer(context):
    """MOCK model: lists the swaps it can actually find in the context."""
    swaps = [m["content"] for m in context if m["content"].startswith("החלפתי")]
    if swaps:
        return " | ".join(swaps)
    return "אני רואה רק את האימון הנוכחי, אבל לא אילו תרגילים הוחלפו ולמה."


def compare():
    state = build_demo_conversation()
    rows = []
    for mode in ("full", "compact"):
        context = build_context(state, mode)
        answer = mock_answer(context)
        rows.append({
            "mode": mode,
            "messages": len(context),
            "characters": sum(len(m["content"]) for m in context),
            "answer": answer,
            "correct": answer.count("החלפתי") == 2,
        })
    return rows


if __name__ == "__main__":
    for row in compare():
        print(row)