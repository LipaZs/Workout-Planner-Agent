import operator
from copy import deepcopy
from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict


# ---------------------------------------------------------------------------
# 1. Typed State Schemas (Milestone 1 feedback fix + Milestone 2 LangGraph)
# ---------------------------------------------------------------------------
class SessionState(TypedDict):
    """Typed schema for a single workout session (addresses Milestone 1 feedback)."""
    session_id: str
    profile_id: str
    goal: str
    level: str
    current_plan: List[str]
    avoid_joints: List[str]
    user_confirmed: bool
    step_count: int
    swap_count: int
    history: List[Dict[str, str]]


class WorkoutGraphState(TypedDict):
    """Typed LangGraph state with reducers on accumulating list fields."""
    session_id: str
    profile_id: str
    goal: str
    level: str
    user_texts: Annotated[List[str], operator.add]
    intent: str
    symptom_severity: str
    avoid_joints: List[str]
    question: str
    current_plan: List[str]
    pending_plan: List[str]
    plan: List[Dict[str, Any]]
    cursor: int
    attempts: int
    results: Annotated[List[Dict[str, Any]], operator.add]
    done_calls: Annotated[List[str], operator.add]
    step_count: int
    max_steps: int
    swap_count: int
    user_confirmed: bool
    answer: str
    status: str
    event: str
    trace: Annotated[List[str], operator.add]


def create_graph_state(
    user_text: str,
    session_id: str = "default_session",
    profile_id: str = "synthetic_user_01",
    goal: str = "toning",
    level: str = "beginner",
    initial_plan: Optional[List[str]] = None,
    initial_avoid_joints: Optional[List[str]] = None,
    max_steps: int = 8,
) -> WorkoutGraphState:
    """Creates a clean, typed initial state for a LangGraph run."""
    return {
        "session_id": session_id,
        "profile_id": profile_id,
        "goal": goal,
        "level": level,
        "user_texts": [user_text],
        "intent": "",
        "symptom_severity": "",
        "avoid_joints": list(initial_avoid_joints) if initial_avoid_joints else [],
        "question": "",
        "current_plan": list(initial_plan) if initial_plan else [],
        "pending_plan": [],
        "plan": [],
        "cursor": 0,
        "attempts": 0,
        "results": [],
        "done_calls": [],
        "step_count": 0,
        "max_steps": max_steps,
        "swap_count": 0,
        "user_confirmed": False,
        "answer": "",
        "status": "",
        "event": "",
        "trace": [],
    }


# ---------------------------------------------------------------------------
# 2. Explicit State Schema creation for a single workout session
# ---------------------------------------------------------------------------
def create_session_state(
    session_id: str,
    profile_id: str = "synthetic_user_01",
    goal: str = "toning",
    level: str = "beginner",
    initial_avoid_joints: Optional[List[str]] = None,
) -> SessionState:
    """
    Creates an explicit, isolated initial typed state for a single session.
    The 'user_confirmed' flag always defaults to False to prevent unapproved plan updates.
    """
    if not session_id or not isinstance(session_id, str):
        raise ValueError("session_id must be a non-empty string.")
    if level not in ("beginner", "intermediate"):
        raise ValueError("level must be 'beginner' or 'intermediate'.")

    return {
        "session_id": session_id,
        "profile_id": profile_id,  # Synthetic test profile ID only (no personal data)
        "goal": goal,
        "level": level,
        "current_plan": [],        # List of active exercise IDs in the current routine
        "avoid_joints": list(initial_avoid_joints) if initial_avoid_joints else [],
        "user_confirmed": False,   # Permission flag: updated only after explicit user approval
        "step_count": 0,           # Loop step counter to enforce stopping budget (MAX_STEPS = 8)
        "swap_count": 0,           # Counter for exercise replacements performed in this session
        "history": [],             # Conversation and tool observation history for this session
    }


# ---------------------------------------------------------------------------
# 3. Session Manager - guarantees strict isolation between different sessions
# ---------------------------------------------------------------------------
class SessionManager:
    """
    Manages multiple workout sessions concurrently using a dictionary keyed by session_id.
    Guarantees that updates in Session A never affect or leak into Session B.
    """

    def __init__(self) -> None:
        self._sessions: Dict[str, SessionState] = {}

    def get_or_create_session(
        self,
        session_id: str,
        profile_id: str = "synthetic_user_01",
        goal: str = "toning",
        level: str = "beginner",
        initial_avoid_joints: Optional[List[str]] = None,
    ) -> SessionState:
        """Retrieves an existing session by ID, or creates a new isolated session if absent."""
        if session_id not in self._sessions:
            self._sessions[session_id] = create_session_state(
                session_id=session_id,
                profile_id=profile_id,
                goal=goal,
                level=level,
                initial_avoid_joints=initial_avoid_joints,
            )
        return self._sessions[session_id]

    def get_session_copy(self, session_id: str) -> SessionState:
        """Returns a deep copy of the session state to prevent accidental external mutation."""
        if session_id not in self._sessions:
            raise KeyError(f"Session '{session_id}' does not exist.")
        return deepcopy(self._sessions[session_id])


# ---------------------------------------------------------------------------
# 4. History management and Context Builder (Full vs. Compact comparison)
# ---------------------------------------------------------------------------
def append_message(state: SessionState, role: str, content: str) -> None:
    """Appends a single turn message ('user', 'assistant', or 'tool') to the session history."""
    state["history"].append({"role": role, "content": content})


def build_context(state: SessionState, mode: str = "full") -> List[Dict[str, str]]:
    """
    Builds the message list (context) passed to the model:
    - 'full' mode: sends the current state summary + complete conversation and tool history.
    - 'compact' mode: sends only the current state summary + the latest message.
    """
    if mode not in ("full", "compact"):
        raise ValueError("Context mode must be 'full' or 'compact'.")

    summary_message = {
        "role": "system",
        "content": (
            f"Goal: {state['goal']} | Level: {state['level']} | "
            f"Current Plan: {state['current_plan']} | "
            f"Avoid Joints: {state['avoid_joints']} | "
            f"User Confirmed: {state['user_confirmed']}"
        ),
    }

    if mode == "full":
        return [summary_message] + list(state["history"])

    latest_messages = state["history"][-1:] if state["history"] else []
    return [summary_message] + latest_messages