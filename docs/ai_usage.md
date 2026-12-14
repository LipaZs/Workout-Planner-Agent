# AI Usage Appendix
**Project:** Workout Planner Agent  
**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich

---

# Milestone 2

## Part A: Lipaz Sanker Gruman

| | |
|---|---|
| **Tools and models** | Google Gemini (Gemini App) |
| **Dates** | 10.12.2026 – 14.12.2026 |
| **Purpose** | Designing typed state schemas with reducers (`TypedDict`), translating the agent loop into a LangGraph `StateGraph` with `interrupt()` / `Command(resume=...)`, writing the automated graph test suite, and updating `README.md` |

### Main prompts
- "How do we convert our Milestone 1 plain-Python loop (`agent.py`) into a LangGraph `StateGraph` while keeping `run_tool()` and all 5 domain tools unchanged?"
- "Add `TypedDict` schemas (`SessionState` and `WorkoutGraphState` with `operator.add` reducers) in `src/state.py` to address the Milestone 1 feedback."
- "Write `pytest` tests in `tests/test_graph.py` covering the 4 required paths (success, missing info interrupt/resume, transient error retry, and step budget exhaustion), medical escalation, rejection, thread isolation, and `recursion_limit`."

### Parts integrated into the project
| File | What was integrated | Source |
|---|---|---|
| `requirements.txt` | Pinned `langgraph`, `langchain-core`, and `pydantic` versions | Gemini |
| `src/state.py` | `SessionState` and `WorkoutGraphState` (`TypedDict` with `Annotated[..., operator.add]` reducers) + `create_graph_state` | Gemini |
| `src/graph.py` | LangGraph `StateGraph`, conditional routing maps, `interrupt()` / `Command(resume=...)` nodes, and 4-path trace generator | Gemini |
| `tests/test_graph.py` | 8 automated graph tests covering all required paths, thread isolation, and safety boundaries | Gemini |
| `README.md` | Updated repository structure and Milestone 2 execution instructions | Gemini |

### Corrections and checks performed
- **Local execution and test verification:** ran `python src/graph.py` to generate all 4 trace files in `docs/traces/` and verified `python -m pytest -v` locally (35 passing tests: 27 Milestone 1 + 8 Milestone 2 graph tests).
- **No side effects before `interrupt()`:** verified that `ask_user_node` and `await_approval_node` perform no state mutations or tool writes prior to calling `interrupt()`, ensuring safe re-execution upon `Command(resume=...)`.
- **Clean contribution split & formatting:** stopped code edits after `tests/test_graph.py` so Shani could author the Milestone 2 documentation and Colab updates independently, and fixed a missing closing code fence in `README.md` before pushing.

---

## Part B: Shani Haimovich

| | |
|---|---|
| **Tools and models** | Claude (Anthropic, Claude Opus 5.5) – main tool; Gemini (Google) – for verification and notebook formatting |
| **Dates** | 12.12.2026 – 14.12.2026 |
| **Purpose** | Writing the Milestone 2 technical documentation (`docs/milestone2.md`), the one-page progress report (`docs/progress_report.md`), and updating the Google Colab demo notebook (`workout_agent_demo.ipynb`) |

### Main prompts
- "Generate the Mermaid diagram directly from `build_workout_graph().get_graph().draw_mermaid()` and write a clear comparison between our Milestone 1 loop and Milestone 2 LangGraph implementation."
- "Draft a concise one-page progress report covering all 8 required sections, including how we addressed the Milestone 1 feedback on typed state schemas."
- "Add Colab notebook cells demonstrating the 4 trace outputs, `stream_mode='updates'`, `interrupt()` / `Command(resume=...)`, and `thread_id` isolation."

### Parts integrated into the project
| File | What was integrated | Source |
|---|---|---|
| `docs/milestone2.md` | Architecture overview, auto-generated Mermaid graph diagram, node/tool table, reducer explanation, 4 paths summary, and Milestone 1 vs. 2 comparison | Claude |
| `docs/progress_report.md` | One-page progress report covering proposal alignment, Milestone 1 feedback fixes, tool table, remaining lessons 6–9 plan, risks, and team contributions | Claude |
| `workout_agent_demo.ipynb` | Cells 7–12 demonstrating `src/graph.py`, trace inspection, `stream_mode="updates"`, stop/resume, `thread_id` isolation, and Mermaid output | Claude & Gemini |

### Corrections and checks performed
- **Code-to-documentation accuracy:** verified that every node name (`classify`, `ask_user`, `plan`, `execute`, `await_approval`, `apply_plan`, `respond`, `refer_doctor`, `failed`, `stopped_budget`), event label, trace file name, and output plan (`["glute_bridge", "frog_pumps", "forearm_plank", "wall_pushups"]`) in `docs/milestone2.md` and `docs/progress_report.md` comes directly from actual code execution.
- **Notebook clarity and end-to-end run:** added section headers separating Milestone 1 and Milestone 2 cells in `workout_agent_demo.ipynb` and verified clean top-to-bottom execution in Google Colab (`Runtime -> Run all`) with no API key required.

---
---

# Milestone 1

## Part A: Shani Haimovich

| | |
|---|---|
| **Tools and models** | Claude (Anthropic, Claude Opus 5.5) – main tool; Gemini (Google) – for comparison and alternative suggestions |
| **Dates** | 25.11.2026 – 30.11.2026 |
| **Purpose** | To understand the course material (lectures 1–5 and the milestone guidelines), to write my parts of the code and tests, and to check them against the requirements and the lecturer's feedback |

### Main prompts
- Explain in simple words what an agent, a tool, state and the agent loop are, based on the course slides.
- Write simple, readable tests for every tool: valid input, invalid input and a temporary failure.
- Write `run_tool` with retry, and the agent loop with a mock model.
- Explain every part of the code while writing it, so I can explain it myself in the presentation.
- Check every step against the guidelines and against the lecturer's feedback.

### Parts integrated into the project
| File | What was integrated | Source |
|---|---|---|
| `src/tool_runner.py` | `run_tool`: allowlist, retry, temporary vs. permanent failures, medical fail-safe, fake-confirmation block, contract check, time limit | Claude |
| `src/agent.py` | Agent loop with a mock model, `handle_approval`, trace saving | Claude; the final version includes improvements from Gemini (resetting `user_confirmed` after use, generating the traces from this file) |
| `src/compare_context.py` | Full vs. compact context experiment | Claude |
| `tests/test_agent.py` | 27 tests | Claude |

### Corrections and checks I performed
- **Real runs:** I ran all the tests myself on my computer (`python -m pytest -q`) after every step: 19, then 24 and finally 27 passing tests. I also ran `src/agent.py` and `src/compare_context.py`. All numbers in the documentation (8/2 messages, 392/198 characters) come from a real run, not from a model's suggestion.
- **Rejected a Gemini version of `agent.py`:** after testing it, the answer "No, I do not approve" ("לא, אני לא מאשרת") still changed the workout (the code only searched for the word "approve" inside the sentence), and the "successful run" trace actually ended in failure. I did not use it, and added a test (`test_agent_user_says_no_plan_does_not_change`) that catches this case.
- **Rejected a suggestion that contradicts the feedback:** it was suggested to apply the medical fail-safe only when the tool succeeds. This would cancel the lecturer's requirement that empty or unclear input is referred to a doctor, so I did not accept it.
- **Rejected an unnecessary suggestion:** it was suggested to add `attempt = -1` to prevent an error. I checked that the function returns (`return`) before reaching that line, and that the test for this case passes, so I did not add it.
- **Checked the documentation against the code:** I found details that do not exist in the code (fields `pending_avoid_joints` and `last_action`, the exercise `bird_dog`, `reverse_lunge` instead of `donkey_kicks`, the field `joints_loaded` instead of `strains`) and a wrong attribution of `state.py` to me. We fixed them together.
- **File split:** to keep the contribution history accurate, Lipaz wrote the tool contracts in `tools.py`, and I connected them to the contract check in `tool_runner.py`.

---

## Part B: Lipaz Sanker Gruman

| | |
|---|---|
| **Tools and models** | Google Gemini (Gemini App) |
| **Dates** | 24.11.2026 – 30.11.2026 |
| **Purpose** | Dataset structuring, the domain tools and their contracts, session state design, Colab notebook setup, and documentation formatting |

### Main prompts
- "Help design a 30-exercise JSON catalog with joint strain metadata and a prompt-injection test case for a knee-safe workout planner agent."
- "Structure explicit input/output tool contracts for the 5 domain tools."
- "Audit docs/milestone1.md against the actual codebase (state.py, compare_context.py, exercises_db.json) to ensure every field name and example matches the code."

### Parts integrated into the project
- Initial schema and exercise entries in `data/exercises_db.json` (including the `jump_squats` prompt-injection entry).
- The 5 domain tools and `TOOL_CONTRACTS` in `src/tools.py`.
- The session state schema and `SessionManager` in `src/state.py`.
- Markdown structure for `workout_agent_demo.ipynb`, `README.md` and `docs/milestone1.md`.

### Corrections and checks performed
- **Dataset and contract verification:** manually verified all 30 exercises in `data/exercises_db.json` (accurate `strains` metadata, and a properly structured prompt-injection case in `jump_squats`), and checked that `TOOL_CONTRACTS` in `src/tools.py` match the exact input/output of all 5 tools.
- **Colab and README reproducibility:** tested the installation and execution steps from `README.md` (`git clone`, `pip install -r requirements.txt`, `pytest`) and ran `workout_agent_demo.ipynb` from top to bottom in a clean Google Colab environment, with no API key and no cost.
- **Documentation alignment:** updated `README.md` and `docs/milestone1.md` after our code-to-doc review, so every field name, state key and contribution detail matches the actual repository.