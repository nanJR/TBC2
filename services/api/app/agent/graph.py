"""The TBC² agent, as a small LangGraph graph. It drafts; a person decides.

Each week (or when the ASHA presses the button) the agent looks at everyone on treatment in
a district and drafts next steps: a call, an ASHA visit, an IsoScreen test or a side-effect
referral. It never sends anything. Every draft is saved as a `pending` Action, and only a
person can approve or reject it at /actions (CLAUDE.md: nothing is sent without approval).

The graph has five steps, run in order. Splitting the work like this keeps each step small
and testable, and makes it easy to add or swap one later:

    gather  -> this week's dropout risk for every patient in the district
    triage  -> who needs a step now (missed-dose ladder, side effect, high risk), worst first
    draft   -> choose the step and write the message (rules today; see `draft` below)
    guard   -> safety checks: drop duplicates and anything that breaks a rule
    save    -> store what's left as pending Actions

*ELI5, LangGraph:* a flowchart for a program. Each box is a function that reads a shared
notebook (the "state"), writes its result into it, and passes it to the next box.
"""

from typing import TypedDict

from app import db
from app.mock_data import ACTIONS, HIGH_RISK_SCORE, PATIENTS, draft_action, risk_this_week
from app.schemas import Action, RiskEntry

MAX_DRAFTS_PER_RUN = 5  # keep the ASHA's to-do list short enough to act on

# Words a drafted message must never contain: the agent doesn't diagnose or change treatment.
FORBIDDEN_WORDS = ("you have tb", "diagnos", "stop your medicine", "stop the medicine")


class AgentState(TypedDict, total=False):
    """The shared notebook every step reads from and writes to."""

    district: str
    entries: list[RiskEntry]  # gather
    candidates: list[RiskEntry]  # triage
    drafts: list[Action]  # draft
    kept: list[Action]  # guard
    skipped: list[dict]  # triage and guard: who was left out, and why
    saved: list[Action]  # save


def gather(state: AgentState) -> AgentState:
    patients = [p for p in PATIENTS.values() if p.district == state["district"]]
    return {"entries": [risk_this_week(p) for p in patients], "skipped": []}


def needs_step(entry: RiskEntry) -> bool:
    """On the missed-dose ladder, a side effect reported, or high dropout risk."""
    return (
        entry.ladder_step != "on_track"
        or entry.patient.side_effect_reported
        or entry.risk_score >= HIGH_RISK_SCORE
    )


def triage(state: AgentState) -> AgentState:
    waiting = {a.patient_id for a in ACTIONS.values() if a.status == "pending"}
    candidates, skipped = [], list(state["skipped"])
    for entry in sorted(state["entries"], key=lambda e: -e.risk_score):
        if not needs_step(entry):
            continue
        if entry.patient.patient_id in waiting:
            # Don't pile up drafts: one undecided suggestion per patient is enough.
            skipped.append({"patient_id": entry.patient.patient_id, "why": "already waiting"})
            continue
        candidates.append(entry)
    for entry in candidates[MAX_DRAFTS_PER_RUN:]:
        skipped.append({"patient_id": entry.patient.patient_id, "why": "over this run's limit"})
    return {"candidates": candidates[:MAX_DRAFTS_PER_RUN], "skipped": skipped}


def draft(state: AgentState) -> AgentState:
    """Choose the step and its wording.

    Today both come from the rules in mock_data.draft_action(), so the result is predictable
    and needs no outside service. A language model could later rewrite only the message
    text (for example into Kannada); the step type and reason stay rule-based, and guard()
    still checks every word before anything is saved.
    """
    start = max(ACTIONS, default=0) + 1
    drafts = [draft_action(start + i, entry) for i, entry in enumerate(state["candidates"])]
    return {"drafts": drafts}


def guard(state: AgentState) -> AgentState:
    """Safety checks. Anything that fails is dropped, never fixed silently."""
    kept, skipped, seen = [], list(state["skipped"]), set()
    for action in state["drafts"]:
        problem = None
        if action.status != "pending":
            problem = "not pending"
        elif not action.reason.strip():
            problem = "no reason given"
        elif any(word in action.draft.lower() for word in FORBIDDEN_WORDS):
            problem = "message breaks a wording rule"
        elif action.patient_id in seen:
            problem = "duplicate"
        if problem:
            skipped.append({"patient_id": action.patient_id, "why": problem})
            continue
        seen.add(action.patient_id)
        kept.append(action)
    return {"kept": kept, "skipped": skipped}


def save(state: AgentState) -> AgentState:
    for action in state["kept"]:
        ACTIONS[action.action_id] = action
        db.save_action(action)
    return {"saved": state["kept"]}


def build_graph():
    """Wire the five steps into a straight line. Imported lazily: LangGraph is large."""
    from langgraph.graph import END, START, StateGraph

    graph = StateGraph(AgentState)
    for step in (gather, triage, draft, guard, save):
        graph.add_node(step.__name__, step)
    graph.add_edge(START, "gather")
    graph.add_edge("gather", "triage")
    graph.add_edge("triage", "draft")
    graph.add_edge("draft", "guard")
    graph.add_edge("guard", "save")
    graph.add_edge("save", END)
    return graph.compile()


def run_agent(district: str) -> AgentState:
    """Run the whole graph once for a district and return the final notebook."""
    return build_graph().invoke({"district": district})
