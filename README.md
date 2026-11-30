# Workout-Planner-Agent

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LipaZs/Workout-Planner-Agent/blob/main/workout_agent_demo.ipynb)

**Submitted by:** Lipaz Sanker Gruman & Shani Haimovich  
**Course:** AI Agents — Milestone 1 (2026–2027)

Knee-safe home workout planner agent with dynamic exercise substitution, structured joint-load validation, explicit session state management, and human-in-the-loop approval before modifying workout plans.

---

## Repository Structure

```text
Workout-Planner-Agent/
├── data/
│   └── exercises_db.json                # Structured exercise catalog (30 exercises, includes prompt-injection test case)
├── docs/
│   ├── milestone1.md                    # Architecture, state schema, context comparison & contribution table
│   ├── ai_usage.md                      # AI usage transparency appendix
│   └── traces/
│       ├── trace_success.json           # Recorded agent trace: normal flow up to user approval
│       └── trace_transient_failure.json # Recorded agent trace: transient TimeoutError retry & recovery
├── src/
│   ├── tools.py                         # 5 domain tools + explicit TOOL_CONTRACTS
│   ├── tool_runner.py                   # Safe tool wrapper (contract check, permission guard, timeout & retry)
│   ├── state.py                         # Explicit session state schema, isolation manager & context builders
│   ├── agent.py                         # Step-budgeted agent loop (MAX_STEPS = 8) & trace generator
│   └── compare_context.py               # Full history vs. compact state context comparison experiment
├── tests/
│   └── test_agent.py                    # Automated test suite (27 tests covering tools, contracts, state & agent loop)
├── workout_agent_demo.ipynb             # End-to-end Google Colab notebook
├── requirements.txt                     # Pinned Python dependencies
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

3. **Run all automated tests (27 tests):**
   ```bash
   python -m pytest -v
   ```

4. **Run the agent loop and generate execution traces:**
   ```bash
   python src/agent.py
   ```

5. **Run the context comparison (`full` vs. `compact`):**
   ```bash
   python src/compare_context.py
   ```