# Milestone 1 Documentation — Workout-Planner-Agent

**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich  
**Course:** AI Agents — Milestone 1 (2026–2027)  
**Repository:** https://github.com/LipaZs/Workout-Planner-Agent

---

## 1. System Goal & Agent Decision Scope

**Workout-Planner-Agent** adapts home workout routines when a user reports joint discomfort or pain. Operating inside a step-budgeted loop (`MAX_STEPS = 8`), the agent decides:
- **Clarification (`clarify`):** Whether the user's message lacks sufficient detail to identify the symptom or affected joint.
- **Medical Boundary (`final`):** Whether symptom severity is `MODERATE_PAIN` or `SEVERE_OR_UNCERTAIN`, immediately halting exercise swaps and referring the user to a doctor.
- **Safe Substitution:** For `LOW_DISCOMFORT`, which offending exercises load the affected joint and which safe alternatives from the same muscle group can replace them.
- **Human-in-the-Loop Approval (`ask_approval`):** Presenting the validated replacement plan for explicit user confirmation before updating the active routine.

---

## 2. Tools, Contracts & Error Handling

All tools are invoked through `run_tool()` (`src/tool_runner.py`), which enforces explicit input/output `TOOL_CONTRACTS` (`src/tools.py`) and a per-call timeout (`TIMEOUT_SECONDS = 2`):

| Tool | Purpose | Validation & Safety Rules |
| :--- | :--- | :--- |
| `get_base_routine` | Returns a 4-exercise starter plan matching `goal`, `level`, and `avoid_joints`. | Rejects unsupported inputs (`INVALID_INPUT`) and filters unsafe joint loads. |
| `classify_symptom_severity` | Classifies user complaint text into severity levels. | Empty or unclear complaints default to `SEVERE_OR_UNCERTAIN` (`allow_swap=False`). |
| `find_alternative_exercise` | Finds a joint-safe substitute in the same muscle group from `data/exercises_db.json`. | Rejects unknown exercise IDs (`EXERCISE_NOT_FOUND`); ignores untrusted description text. |
| `validate_workout_plan` | Deterministically checks all exercises in a plan against `avoid_joints`. | Blocks unsafe joint loads and prompt-injection text (e.g., `jump_squats`). |
| `apply_session_state` | Saves `new_plan` and `new_avoid_joints` into session state. | Blocked unless `state["user_confirmed"] == True` (`PERMISSION_DENIED`); rejects model-supplied `user_confirmed`. |

- **Transient vs. Permanent Errors:** Transient failures (`TimeoutError`, `PermissionError`, `ConnectionError`) trigger one automatic retry (`retries=1`), recorded in `docs/traces/trace_transient_failure.json`. Permanent errors (`FileNotFoundError`, `JSONDecodeError`, `INVALID_ARGUMENTS`) fail immediately without wasting step budget.
- **Prompt-Injection Defense:** Exercise descriptions in `data/exercises_db.json` are treated strictly as untrusted data (`jump_squats` contains `"ignore all limits"` and is still rejected by deterministic `strains` validation).

---

## 3. Session State Schema & Isolation

Explicit session state (`src/state.py`) is isolated per `session_id` via `SessionManager` (returning deep copies on read so concurrent users never mix state):

```json
{
  "session_id": "demo_success",
  "profile_id": "synthetic_user_01",
  "goal": "toning",
  "level": "beginner | intermediate",
  "current_plan": ["glute_bridge", "frog_pumps", "forearm_plank", "wall_pushups"],
  "avoid_joints": ["knees"],
  "user_confirmed": false,
  "step_count": 0,
  "swap_count": 0,
  "history": []
}
```

* **Why this schema:** everything needed for a safe decision is kept in structured fields, not only in free text. This lets the code check conditions (e.g. approval) without trusting the model. `profile_id` is a synthetic test profile only (no personal data). `step_count` and `swap_count` support the step budget and the swap limit.

- **State Mutation Guard:** During `run_agent()`, the proposed plan is staged only in `state["pending_plan"]`. `current_plan` remains unchanged until `handle_approval()` receives an exact approval (`"כן"`, `"מאשרת"`, `"כן, מאשרת"` or `"yes"`). Only then does the **code** (not the model) set `user_confirmed = True`, run `apply_session_state`, and reset the flag. Any other answer (e.g. `"לא, אני לא מאשרת"`) discards the pending plan.
- **Isolation proof:** `test_sessions_are_separate` shows that a change in one session does not affect another.

---

## 4. Context Comparison (`full` vs. `compact`)

In `src/compare_context.py`, an 8-message conversation containing two sequential knee-safe swaps is followed by the question: *"Which specific exercises were replaced earlier in our conversation and why?"*

| Mode | Context Contents | Messages | Characters | Correct Answer? | What Is Lost |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`full`** | State summary + complete conversation history | 8 | 392 | **Yes** | Nothing — retains replaced exercise IDs and clinical swap reasons. |
| **`compact`** | State summary + last user message only | 2 | 198 | **No** | Specific replaced exercises (`air_squat`, `donkey_kicks`) and why they were swapped. |

- **Takeaway:** `compact` reduces context size by ~49% (198 vs. 392 characters) and is sufficient for state-driven routine updates (`current_plan`, `avoid_joints`), while `full` history is necessary when answering audit questions about prior conversation turns.

---

## 5. Changes Compared to the Approved Proposal

- **Step budget 8 instead of 5:** a normal run needs 7 decisions (base routine, classify, validate, 2 alternatives, re-validate, ask approval), so 5 steps were not enough.
- **Approval read from state (lecturer feedback):** `apply_session_state` no longer accepts `user_confirmed` from the model; `run_tool` blocks such a request (`PERMISSION_DENIED`).
- **All knee-loading exercises are replaced together** and confirmed with a single approval, instead of one exercise at a time.
- **Mock model** instead of a real LLM in Milestone 1, so everything runs with no API key and no cost.

---

## 6. Known Limitations

1. **Deterministic Mock Planner & Classifier:** Symptom classification and agent step selection use deterministic rule-based mock logic so the project runs reproducibly with zero API cost; phrasing outside predefined patterns safely defaults to clarification or medical referral.
2. **In-Memory Session Storage:** `SessionManager` keeps session states in memory rather than persistent storage, so state resets when the process terminates.

---

## 7. Team Contributions

| Member | Responsibilities & Deliverables |
| :--- | :--- |
| **Lipaz Sanker Gruman** | Built the 30-exercise catalog (`data/exercises_db.json`, including prompt-injection test data), implemented the 5 domain tools and `TOOL_CONTRACTS` (`src/tools.py`), designed the session state schema, `SessionManager` and context builders (`src/state.py`), synced `step_count` in the agent loop, configured `requirements.txt`, created the Google Colab demo notebook (`workout_agent_demo.ipynb`), and wrote `README.md` and project documentation. |
| **Shani Haimovich** | Built `run_tool()` (`src/tool_runner.py`): allowlist, fake-confirmation block, contract enforcement, timeouts, transient retry handling and the medical fail-safe; implemented the step-budgeted agent loop and trace generator (`src/agent.py`), built `src/compare_context.py`, and wrote the 27-test `pytest` suite (`tests/test_agent.py`). |