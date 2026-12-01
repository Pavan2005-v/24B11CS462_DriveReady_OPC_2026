from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, MENU, save_order


# ---------------------------------------------------------------------------
# Pydantic model – the hand-off "baton" between Sales and Operations
# ---------------------------------------------------------------------------
class Order(BaseModel):
    """A cake order extracted from a customer's message."""
    name:    str                                             = Field(description="Customer's first name")
    item:    Literal["plum cake", "chocolate cake", "cupcake"] = Field(description="Menu item")
    qty:     int                                             = Field(description="How many", ge=1)
    date:    str                                             = Field(description="Pickup date as the customer said it")
    eggless: bool                                            = Field(description="True if the customer asked for eggless")


# ---------------------------------------------------------------------------
# Shared state – keys filled in progressively by each node
# ---------------------------------------------------------------------------
class BakeryState(TypedDict, total=False):
    message:  str    # raw customer message
    order:    dict   # written by sales (Pydantic + total)
    approved: bool   # written by owner_approval
    reply:    str    # written by operations or decline


extractor = llm.with_structured_output(Order)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def sales(state: BakeryState) -> dict:
    """Sales & Support: extract and validate the order, compute total."""
    order = extractor.invoke(state["message"])
    return {"order": {**order.model_dump(), "total": MENU[order.item] * order.qty}}


def owner_approval(state: BakeryState) -> dict:
    """Human-in-the-loop: pause and wait for the owner's yes / no."""
    decision = interrupt({"question": "Approve this order?", "order": state["order"]})
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def operations(state: BakeryState) -> dict:
    """Operations: save the confirmed order and send a reply."""
    o = state["order"]
    save_order(o)
    return {
        "reply": (
            f"Confirmed, {o['name']}! "
            f"{o['qty']} × {o['item']} for {o['date']}"
            f"{', eggless' if o['eggless'] else ''}"
            f" – Rs {o['total']}. 🎂"
        )
    }


def decline(state: BakeryState) -> dict:
    """Politely inform the customer that the order could not be confirmed."""
    return {"reply": "Sorry, we can't confirm this order right now. The owner will contact you shortly."}


def after_approval(state: BakeryState) -> str:
    """Conditional edge: route to operations (yes) or decline (no)."""
    return "operations" if state.get("approved") else "decline"


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------
builder = StateGraph(BakeryState)
builder.add_node("sales",          sales)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations",     operations)
builder.add_node("decline",        decline)

builder.add_edge(START,           "sales")
builder.add_edge("sales",         "owner_approval")
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
builder.add_edge("operations", END)
builder.add_edge("decline",    END)

graph = builder.compile(checkpointer=InMemorySaver())
