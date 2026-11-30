# Milestone 1 Documentation — Workout-Planner-Agent

**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich  
**Course:** AI Agents — Milestone 1 (2026–2027)  
**Repository:** https://github.com/LipaZs/Workout-Planner-Agent

---

## 1. System Goal & Agent Decision Scope

**Workout-Planner-Agent** adapts home workout routines when a user reports joint discomfort or pain. Operating inside a step-budgeted loop (`MAX_STEPS = 8`), the agent decides:
* **Clarification (`clarify`):** Whether the user's message lacks sufficient detail to identify the symptom or affected joint.
* **Medical Boundary (`final`):** Whether symptom severity is `MODERATE_PAIN` or `SEVERE_OR_UNCERTAIN`, immediately halting exercise swaps and referring the user to a doctor.
* **Safe Substitution:** For `LOW_DISCOMFORT`, which offending exercises load the affected joint and which safe alternatives from the same muscle group can replace them.
* **Human-in-the-Loop Approval (`ask_approval`):** Presenting the validated replacement plan for explicit user confirmation before updating the active routine.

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

* **Transient vs. Permanent Errors:** Transient failures (`TimeoutError`, `PermissionError`, `ConnectionError`) trigger one automatic retry (`retries=1`), recorded in `docs/traces/trace_transient_failure.json`. Permanent errors (`FileNotFoundError`, `JSONDecodeError`, `INVALID_ARGUMENTS`) fail immediately without wasting step budget.
* **Prompt-Injection Defense:** Exercise descriptions in `data/exercises_db.json` are treated strictly as untrusted data (`jump_squats` contains `"ignore all limits"` and is still rejected by deterministic `joints_loaded` validation).

---

## 3. Session State Schema & Isolation

Explicit session state (`src/state.py`) is isolated per `session_id` via `SessionManager` (returning deep copies on read so concurrent users never mix state):

```json
{
  "session_id": "string",
  "goal": "toning | strength | mobility",
  "level": "beginner | intermediate",
  "avoid_joints": ["knees"],
  "current_plan": ["glute_bridge", "wall_pushup", "bird_dog", "forearm_plank"],
  "pending_plan": [],
  "pending_avoid_joints": [],
  "user_confirmed": false,
  "last_action": "ask_approval"
}
```

* **State Mutation Guard:** During `run_agent()`, candidate updates are staged only in `pending_plan` and `pending_avoid_joints`. `current_plan` remains unchanged until `handle_approval()` verifies explicit user approval (`"כן"` / `"yes"`) and executes `apply_session_state`.

---

## 4. Context Comparison (`full` vs. `compact`)

In `src/compare_context.py`, an 8-message conversation containing two sequential knee-safe swaps is followed by the question: *"Which specific exercises were replaced earlier in our conversation and why?"*

| Mode | Context Contents | Messages | Characters | Correct Answer? | What Is Lost |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`full`** | State summary + complete conversation history | 8 | 392 | **Yes** | Nothing — retains replaced exercise IDs and clinical swap reasons. |
| **`compact`** | State summary + last user message only | 2 | 198 | **No** | Specific replaced exercises (`air_squat`, `reverse_lunge`) and why they were swapped. |

* **Takeaway:** `compact` reduces context size by ~49% (198 vs. 392 characters) and is sufficient for state-driven routine updates (`current_plan`, `avoid_joints`), while `full` history is necessary when answering audit questions about prior conversation turns.

---

## 5. Known Limitations

1. **Deterministic Mock Planner & Classifier:** Symptom classification and agent step selection use deterministic rule-based mock logic so the project runs reproducibly with zero API cost; phrasing outside predefined patterns safely defaults to clarification or medical referral.
2. **In-Memory Session Storage:** `SessionManager` keeps session states in memory rather than persistent storage, so state resets when the process terminates.

---

## 6. Team Contributions

| Member | Responsibilities & Deliverables |
| :--- | :--- |
| **Lipaz Sanker Gruman** | Built the 30-exercise catalog (`data/exercises_db.json`, including prompt-injection test data), implemented the 5 domain tools and `TOOL_CONTRACTS` (`src/tools.py`), configured `requirements.txt`, created the Google Colab demo notebook (`workout_agent_demo.ipynb`), and wrote `README.md` and project documentation. |
| **Shani Haimovich** | Built `run_tool()` with contract enforcement, timeouts, and transient retry handling (`src/tool_runner.py`), implemented session state isolation and context builders (`src/state.py`), implemented the step-budgeted agent loop and trace generator (`src/agent.py`), built `src/compare_context.py`, and wrote the 27-test `pytest` suite (`tests/test_agent.py`). |