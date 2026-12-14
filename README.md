# Workout-Planner-Agent

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LipaZs/Workout-Planner-Agent/blob/main/workout_agent_demo.ipynb)

**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich  
**Course:** AI Agents — Milestone 2 (2026–2027)

Knee-safe home workout planner agent orchestrated with **LangGraph** (`StateGraph`), featuring typed state schemas with reducers, conditional routing, `interrupt()` / `Command(resume=...)` human-in-the-loop flows, thread-isolated checkpointing, and structured joint-load validation.

---

## Repository Structure

```text
Workout-Planner-Agent/
├── data/
│   └── exercises_db.json                    # Structured exercise catalog (30 exercises, includes prompt-injection test case)
├── docs/
│   ├── milestone1.md                        # Milestone 1 architecture, state schema & context comparison
│   ├── milestone2.md                        # Milestone 2 LangGraph documentation, Mermaid diagram & comparison
│   ├── progress_report.md                   # One-page project progress report & Milestone 1 feedback changes
│   ├── ai_usage.md                          # AI usage transparency appendix
│   └── traces/
│       ├── trace_success.json               # Milestone 1 trace: normal flow up to user approval
│       ├── trace_transient_failure.json     # Milestone 1 trace: transient TimeoutError retry & recovery
│       ├── graph_trace_success.json         # Milestone 2 trace: existing data success path + stream updates
│       ├── graph_trace_missing_info.json    # Milestone 2 trace: missing joint interrupt() & Command(resume=...)
│       ├── graph_trace_transient_error.json # Milestone 2 trace: transient tool failure retry & recovery
│       └── graph_trace_budget_exhausted.json# Milestone 2 trace: step budget exhaustion (STOPPED_BUDGET)
├── src/
│   ├── tools.py                             # 5 domain tools + explicit TOOL_CONTRACTS
│   ├── tool_runner.py                       # Safe tool wrapper (contract check, permission guard, timeout & retry)
│   ├── state.py                             # TypedDict schemas (SessionState, WorkoutGraphState with reducers) & session isolation
│   ├── agent.py                             # Milestone 1 plain-Python agent loop (MAX_STEPS = 8)
│   ├── graph.py                             # Milestone 2 LangGraph StateGraph orchestration, interrupt/resume & trace generator
│   └── compare_context.py                   # Full history vs. compact state context comparison experiment
├── tests/
│   ├── test_agent.py                        # Milestone 1 test suite (27 tests)
│   └── test_graph.py                        # Milestone 2 LangGraph test suite (8 tests: 4 paths, interrupt/resume, thread isolation)
├── workout_agent_demo.ipynb                 # End-to-end Google Colab notebook (Milestone 1 & Milestone 2)
├── requirements.txt                         # Pinned Python & LangGraph dependencies
└── README.md
```

---

## Run in Google Colab

Click the **Open In Colab** badge above and select **Runtime -> Run all**.  
The notebook runs end-to-end in a clean Colab environment using the built-in mock model and synthetic demo data (`data/exercises_db.json`) — no API keys or personal data are required.

---

## Local Installation & Execution

1. **Clone the repository:**
   ```bash
   git clone https://github.com/LipaZs/Workout-Planner-Agent.git
   cd Workout-Planner-Agent
   ```

2. **Install exact dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run all automated tests (35 tests: 27 Milestone 1 + 8 Milestone 2 graph tests):**
   ```bash
   python -m pytest -v
   ```

4. **Run the Milestone 2 LangGraph orchestration and generate the 4 execution traces:**
   ```bash
   python src/graph.py
   ```

5. **Run the Milestone 1 baseline loop and context comparison (full vs. compact):**
   ```bash
   python src/agent.py
   python src/compare_context.py
   ```