# Milestone 2 Documentation — Workout-Planner-Agent

**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich  
**Course:** AI Agents — Milestone 2 (2026–2027)  
**Repository:** https://github.com/LipaZs/Workout-Planner-Agent

---

## 1. System Goal & Orchestration Scope

In Milestone 2 the same agent logic from Milestone 1 (`src/agent.py`) was converted into a **LangGraph `StateGraph`** (`src/graph.py`). The graph adapts a home workout when a user reports knee discomfort, and decides:
- **Clarification (`ask_user`):** When no joint is mentioned, the graph stops with `interrupt()` and asks which joint hurts, then continues after the answer.
- **Medical Boundary (`refer_doctor`):** When severity is `MODERATE_PAIN` or `SEVERE_OR_UNCERTAIN`, the graph stops and refers the user to a doctor.
- **Safe Substitution (`plan` → `execute`):** For `LOW_DISCOMFORT`, it finds every knee-loading exercise and replaces it with a safe alternative from the same muscle group.
- **Human-in-the-Loop Approval (`await_approval`):** The graph stops with `interrupt()` and changes the plan only after an explicit "yes".

---

## 2. Graph Diagram

Generated directly from the code with `build_workout_graph().get_graph().draw_mermaid()`, so it matches the implementation exactly. Dotted arrows are conditional edges; their labels are the `event` values that choose the route.

```mermaid
graph TD;
	__start__([<p>__start__</p>]):::first
	classify(classify)
	ask_user(ask_user)
	plan(plan)
	execute(execute)
	await_approval(await_approval)
	apply_plan(apply_plan)
	respond(respond)
	refer_doctor(refer_doctor)
	failed(failed)
	stopped_budget(stopped_budget)
	__end__([<p>__end__</p>]):::last
	__start__ --> classify;
	apply_plan -. &nbsp;STEP_FAILED&nbsp; .-> failed;
	apply_plan -. &nbsp;APPLIED&nbsp; .-> respond;
	apply_plan -. &nbsp;BUDGET_EXHAUSTED&nbsp; .-> stopped_budget;
	ask_user --> classify;
	await_approval -. &nbsp;APPROVED&nbsp; .-> apply_plan;
	await_approval -. &nbsp;REJECTED&nbsp; .-> respond;
	classify -. &nbsp;MISSING_INFO&nbsp; .-> ask_user;
	classify -. &nbsp;STEP_FAILED&nbsp; .-> failed;
	classify -. &nbsp;PROCEED&nbsp; .-> plan;
	classify -. &nbsp;REFER_DOCTOR&nbsp; .-> refer_doctor;
	classify -. &nbsp;BUDGET_EXHAUSTED&nbsp; .-> stopped_budget;
	execute -. &nbsp;NEEDS_APPROVAL&nbsp; .-> await_approval;
	execute -. &nbsp;STEP_FAILED&nbsp; .-> failed;
	execute -. &nbsp;PLAN_DONE&nbsp; .-> respond;
	execute -. &nbsp;BUDGET_EXHAUSTED&nbsp; .-> stopped_budget;
	plan --> execute;
	failed --> __end__;
	refer_doctor --> __end__;
	respond --> __end__;
	stopped_budget --> __end__;
	execute -. &nbsp;STEP_OK&nbsp; .-> execute;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

---

## 3. Nodes & Tools

Each node has one role. All tool calls still go through `run_tool()` (`src/tool_runner.py`), so the Milestone 1 protections (allowlist, contract check, time limit, retry, fake-confirmation block, medical fail-safe) apply inside the graph as well.

| Node | Role | Tools Called (via `run_tool`) |
| :--- | :--- | :--- |
| `classify` | Checks that a joint is mentioned and classifies severity. | `classify_symptom_severity` |
| `ask_user` | Pauses with `interrupt()` and asks which joint hurts. | — |
| `plan` | Builds the step plan as data (deterministic mock planner, no LLM). | — |
| `execute` | Runs one planned step per pass and loops on itself. | `get_base_routine`, `validate_workout_plan`, `find_alternative_exercise` |
| `await_approval` | Pauses with `interrupt()` for explicit user approval. | — |
| `apply_plan` | Saves the approved plan and resets `user_confirmed`. | `apply_session_state` |
| `respond` | Final answer (plan updated, or kept after rejection). | — |
| `refer_doctor`, `failed`, `stopped_budget` | Terminal nodes with a controlled message. | — |

- **All 5 approved tools** from the proposal are used by the graph.

---

## 4. Graph State & Reducers

The graph state is a `TypedDict` (`WorkoutGraphState` in `src/state.py`). Each node returns only a **partial update**.

| Field Type | Fields | Behaviour |
| :--- | :--- | :--- |
| **Accumulating (reducer `operator.add`)** | `user_texts`, `results`, `done_calls`, `trace` | New values are **appended**, so the original message, the clarification answer, every tool result and the node sequence are all kept. |
| **Replaced** | e.g. `current_plan`, `pending_plan`, `step_count`, `event`, `question`, `user_confirmed`, `status` | The latest value overwrites the previous one. |

- **Why reducers:** without a reducer, the clarification answer would overwrite the original complaint, and each tool result would erase the previous one.
- **Safety:** `user_confirmed` always starts as `False`, and `apply_plan` resets it to `False` after use.

---

## 5. Control Flow

- **Conditional Edges:** every routing node writes an `event`; `by_event()` reads it, and the maps `AFTER_CLASSIFY`, `AFTER_EXECUTE`, `AFTER_APPROVAL` and `AFTER_APPLY` choose the next node.
- **Tool Loop:** `execute → execute` (event `STEP_OK`) until the plan is finished, then `NEEDS_APPROVAL`.
- **Step Budget:** `max_steps` (default `8`) is checked in `classify`, `execute` and `apply_plan`; when it is reached, the graph goes to `stopped_budget`. LangGraph's `recursion_limit` is an extra safety net against runaway loops (`test_graph_recursion_limit_safety_net`).
- **Stop & Resume:** `ask_user` and `await_approval` call `interrupt()`. The run is saved by the checkpointer (`InMemorySaver`) under its `thread_id` and continues with `Command(resume=...)`. Neither node has a side effect before `interrupt()`, so re-running the node on resume is safe.

---

## 6. The Four Required Paths

Each path has a trace file in `docs/traces/` and an automated test in `tests/test_graph.py`.

| Path | Trace File | Node Sequence (from the trace) | Test |
| :--- | :--- | :--- | :--- |
| **Existing data (success)** | `graph_trace_success.json` | classify → plan → execute ×3 → await_approval → apply_plan → respond | `test_graph_success_path` |
| **Missing info (interrupt + resume)** | `graph_trace_missing_info.json` | classify (MISSING_INFO) → ask_user → classify (PROCEED) → … → respond | `test_graph_missing_info_interrupt_and_resume` |
| **Temporary failure (retry → success)** | `graph_trace_transient_error.json` | same as success; `find_alternative_exercise` shows `attempts: 2` | `test_graph_transient_error_retries_and_succeeds` |
| **Step budget exhausted** | `graph_trace_budget_exhausted.json` | classify → plan → execute → execute (BUDGET_EXHAUSTED) → stopped_budget | `test_graph_budget_exhaustion` |

- **Real run results:** the success path ends with `["glute_bridge", "frog_pumps", "forearm_plank", "wall_pushups"]`; the missing-info path asks *"באיזה מפרק את מרגישה אי נוחות?"* and resumes with *"בברך"*; the budget path (`max_steps = 2`) stops with `step_count = 2`.
- **State changes:** the success trace also stores the `stream_mode="updates"` output, showing which state fields each node changed.
- **Two separate conversations:** `test_graph_threads_are_isolated` pauses thread A, runs thread B to a doctor referral, then resumes thread A to completion — the two threads never share messages or state.
- **Additional tests:** doctor referral (`test_graph_medical_escalation_stops_and_refers_to_doctor`) and rejection (`test_graph_rejected_approval_keeps_original_plan`).
- **Total:** 8 graph tests + 27 Milestone 1 tests = **35 passing tests** (`python -m pytest -q`).

---

## 7. Comparison with the Lesson 4 / Milestone 1 Implementation

| | Milestone 1 (`src/agent.py`) | Milestone 2 (`src/graph.py`) |
| :--- | :--- | :--- |
| **Flow** | One `for` loop; `mock_model()` picks the next action. | Separate nodes with explicit conditional edges, drawn as a diagram. |
| **Waiting for the user** | The run ends; approval is handled by a separate function (`handle_approval`). | `interrupt()` + `Command(resume=...)` inside the same run. |
| **Conversation separation** | Our own `SessionManager`. | Checkpointer per `thread_id`. |
| **Step counting** | Every decision is one step. | Every node pass is one step; one `execute` step can call several tools. |

- **What changed:** each decision became its own node, and every transition is an explicit, conditional edge.
- **What became simpler:** stop-and-resume is built in; accumulating lists are handled by reducers instead of manual `append`; the node sequence is recorded automatically by the `traced` decorator and by `stream`.
- **What became more complex:** the state has many more fields (e.g. `plan`, `cursor`, `event`, `question`), and the `event` names must stay in sync with the routing maps. We also had to make sure that nodes calling `interrupt()` have no side effects before it, because LangGraph re-runs the node from the start on resume.
- **What stayed the same:** the 5 tools, `run_tool()` and the approval rule — the plan changes only after an explicit "yes".

---

## 8. Known Limitations

1. **Deterministic Mock Planner:** `plan` builds a fixed step list with rules, not with a language model. A model–tools loop driven by an LLM is not implemented yet.
2. **No Real-Model Path Yet:** the notebook runs only with the mock model; using a real model when an API key is set in Colab Secrets is not implemented yet.
3. **Joint Detection by Keyword:** the graph detects the joint only by the words `"ברך"`, `"ברכיים"` or `"knee"`.
4. **In-Memory Checkpointer:** `InMemorySaver` keeps paused runs only while the process is alive.

---

## 9. Team Contributions

| Member | Responsibilities & Deliverables |
| :--- | :--- |
| **Lipaz Sanker Gruman** | Implemented the LangGraph `StateGraph` (`src/graph.py`) with conditional routing, `interrupt()`/resume and the step budget; defined the typed state schemas with reducers (`src/state.py`); generated the 4 graph traces; wrote the 8 graph tests (`tests/test_graph.py`); pinned LangGraph versions in `requirements.txt`. |
| **Shani Haimovich** | Wrote this documentation (`docs/milestone2.md`) including the generated graph diagram and the comparison with Milestone 1; wrote the progress report (`docs/progress_report.md`); updated the Colab notebook to run the graph and show its traces; updated the AI usage appendix (`docs/ai_usage.md`). |