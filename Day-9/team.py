import json
import logging
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tools import llm
from agents import sales, marketing, owner_approval, operations, decline

log = logging.getLogger("team")


# ---------------------------------------------------------------------------
# Shared-state contract: one writer per key
# ---------------------------------------------------------------------------
class TeamState(TypedDict, total=False):
    message:  str    # written by: bot               | read by: supervisor, sales, marketing
    is_owner: bool   # written by: bot               | read by: supervisor (optional)
    reply:    str    # written by: each agent        | read by: bot (sent to user)
    order:    dict   # written by: sales ONLY        | read by: owner_approval, operations
    approved: bool   # written by: owner_approval    | read by: supervisor, after_approval
    invoice:  str    # written by: operations ONLY   | read by: bot
    post:     str    # written by: marketing ONLY    | read by: owner
    done:     list   # appended by: workers          | read by: supervisor
    next:     str    # written by: supervisor ONLY   | read by: route edge


class Decision(BaseModel):
    next: Literal["marketing", "sales", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the CampusBite Cafeteria team. Choose who works next based on the request intent.
- sales: ANY enquiry about the cafeteria menu, food items, food prices, cafeteria timings/hours, food availability, delivery/takeaway/dine-in policies, or placing/checking an order (even when sent by the owner).
- marketing: ONLY requests asking to write or create promotional content such as an Instagram post, WhatsApp post, social media caption, advertisement, or promotional campaign.
- operations: a complete order exists (has_order is true) and hasn't been processed yet.
- FINISH: the request has been fully handled.

Important: Never send menu enquiries, price questions, opening-hour questions, availability checks, or food orders to marketing.
Each worker acts at most once per request."""

decider = llm.with_structured_output(Decision)


def supervisor(state: TeamState) -> dict:
    """Supervisor: apply deterministic code rules first, fall back to LLM judgement."""
    done = state.get("done", [])
    # 1. Hard rules in code: certain, free, instant
    if "approved" in state:
        nxt, why = "FINISH", "order handled"
    elif "marketing" in done:
        nxt, why = "FINISH", "post drafted"
    elif "sales" in done and not state.get("order"):
        nxt, why = "FINISH", "customer answered"
    # 2. Model judgement for routing
    else:
        summary = {
            "message": state["message"],
            "done": done,
            "has_order": "order" in state,
        }
        d = decider.invoke([("system", SUPERVISOR_PROMPT), ("human", json.dumps(summary))])
        nxt, why = d.next, d.reason

    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:
    return "operations" if state.get("approved") else "decline"


builder = StateGraph(TeamState)
for name, fn in [
    ("supervisor", supervisor),
    ("sales", sales),
    ("marketing", marketing),
    ("owner_approval", owner_approval),
    ("operations", operations),
    ("decline", decline),
]:
    builder.add_node(name, fn)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "sales": "sales",
        "marketing": "marketing",
        "operations": "owner_approval",  # operations ALWAYS goes through owner_approval
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
for name in ["sales", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")

graph = builder.compile(checkpointer=InMemorySaver())
