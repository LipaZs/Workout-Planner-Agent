# Progress Report — Workout-Planner-Agent

**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich  
**Course:** AI Agents — Milestone 2 (2026–2027)  
**Repository:** https://github.com/LipaZs/Workout-Planner-Agent

---

## 1. Completed (vs. the Approved Specification)

- **All 5 tools** from the approved tool table are implemented, wrapped by `run_tool()` and integrated into the LangGraph `StateGraph` (`src/graph.py`).
- **Graph orchestration:** typed state with reducers, conditional edges, a tool loop, a step budget, and stop & resume with `interrupt()` + checkpointer (`thread_id`).
- **All 3 scenarios from the specification work:** safe exercise swap with approval, clarification when the joint is missing, and doctor referral for serious or unclear pain.
- **Tests:** 35 passing tests (27 from Milestone 1 + 8 graph tests), including the 4 required paths. Traces for each path are in `docs/traces/`.

## 2. Changes Following the Milestone 1 Feedback

| Feedback | What We Did |
| :--- | :--- |
| *"The state is a dict without a schema with types" (-10)* | Defined typed schemas with `TypedDict` in `src/state.py`: `SessionState` for the session and `WorkoutGraphState` (with reducers) for the graph. |
| Fake approval is blocked; unclear complaints go to a doctor (positive) | Kept unchanged — both are enforced in `run_tool()` and inside the graph (`await_approval`, `refer_doctor`). |

## 3. Other Changes Compared to the Proposal

- **Mock planner instead of an LLM:** the `plan` node builds the step list with deterministic rules, so all tests run with no API key and no cost.
- **Step counting:** a step is now one node pass; one `execute` step may call several tools (default budget stays `8`).

## 4. Tool Table

| Tool | Status | Notes |
| :--- | :--- | :--- |
| `get_base_routine` | **Implemented** | Reads the local exercise catalog (30 synthetic exercises). |
| `classify_symptom_severity` | **Implemented** | Rule-based (keywords); unclear input → `SEVERE_OR_UNCERTAIN`. |
| `find_alternative_exercise` | **Implemented** | Same muscle group, no load on `avoid_joints`. |
| `validate_workout_plan` | **Implemented** | Uses only the structured `strains` field (prompt-injection safe). |
| `apply_session_state` | **Implemented** | Runs only after explicit user approval. |
| Decision model (planner) | **Mock** | Clearly marked as mock; a real LLM is not connected yet. |

## 5. Remaining Work (Lessons 6–9)

| Lesson | Plan |
| :--- | :--- |
| **Missing from Milestone 2** | Model–tools loop driven by an LLM, and a real-model path in the notebook when an API key is set in Colab Secrets — **to be completed before Lesson 6**. |
| **6 — Retrieval (RAG)** | Retrieve exercise instructions and safety notes from a document set, so answers are grounded in sources. |
| **7 — Evaluation** | A fixed set of complaint phrasings (mild / unclear / severe) to measure classification accuracy and swap quality. |
| **8 — Deployment** | A simple user interface on top of the graph, with persistent checkpointing instead of `InMemorySaver`. |
| **9 — Multi-agent** | Not planned — one agent covers the task; we will add agents only if a clear need appears. |

## 6. Risks

- **Unexpected phrasing:** keyword rules may miss how users describe pain. *Mitigation:* unclear input always goes to a doctor; Lesson 7 evaluation set.
- **A real LLM may choose wrong tools or arguments.** *Mitigation:* every call still passes the allowlist, contract check and approval rule in `run_tool()`.
- **Lost paused runs:** `InMemorySaver` loses state when the process stops. *Mitigation:* persistent checkpointer in Lesson 8.
- **Library changes:** LangGraph versions are pinned in `requirements.txt`.

## 7. Updated Success Metric

- **100%** compliance with the joint constraint and the medical boundary: at the end of a run no exercise in the plan loads the reported joint, and every replacement keeps the original muscle group.
- **0** plan changes without explicit user approval.
- **All 4 graph paths** (success, missing info, temporary failure, budget) pass automated tests in a clean Colab run.

## 8. Team Contributions

| Member | Milestone 2 Deliverables |
| :--- | :--- |
| **Lipaz Sanker Gruman** | LangGraph `StateGraph` (`src/graph.py`) with conditional routing, `interrupt()`/resume and the step budget; typed state schemas with reducers (`src/state.py`, Milestone 1 feedback fix); the 4 graph traces; 8 graph tests (`tests/test_graph.py`); pinned LangGraph versions. |
| **Shani Haimovich** | Graph documentation with the generated diagram and the Milestone 1 comparison (`docs/milestone2.md`); this progress report; Colab notebook update to run the graph and show its traces; AI usage appendix update. |