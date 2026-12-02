from typing import Literal, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field, field_validator, model_validator
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import (
    llm,
    MENU,
    CAFETERIA_HOURS,
    DELIVERY_MIN_ORDER,
    DELIVERY_FEE,
    calculate_order_total,
    save_order,
)


# ---------------------------------------------------------------------------
# Pydantic model – the hand-off "baton" between Sales and Operations
# ---------------------------------------------------------------------------
class Order(BaseModel):
    """A CampusBite cafeteria order extracted from a student's or customer's message."""
    name:       str                                          = Field(min_length=1, description="Customer or student name")
    items:      list[str]                                    = Field(min_length=1, description="Ordered food items in lowercase matching the CampusBite menu")
    quantities: list[int]                                    = Field(min_length=1, description="Quantity for each ordered food item (must be >= 1)")
    date:       Optional[str]                                = Field(default=None, description="Requested order or pickup date if specified, otherwise null")
    order_type: Literal["dine-in", "takeaway", "delivery"]   = Field(description="Order type: dine-in, takeaway, or delivery")
    address:    Optional[str]                                = Field(default=None, description="Campus delivery address (required for delivery orders, null otherwise)")
    total:      int                                          = Field(default=0, description="Calculated order total in INR (includes Rs 10 delivery fee for delivery)")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Customer name is required.")
        return cleaned

    @field_validator("items")
    @classmethod
    def validate_items(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("At least one menu item is required.")
        normalized = [item.strip().lower() for item in value]
        for item in normalized:
            if item not in MENU:
                raise ValueError(f"'{item}' is not on the CampusBite menu.")
        return normalized

    @field_validator("quantities")
    @classmethod
    def validate_quantities(cls, value: list[int]) -> list[int]:
        if not value:
            raise ValueError("At least one quantity is required.")
        for qty in value:
            if qty < 1:
                raise ValueError(f"Quantity must be at least 1, got {qty}.")
        return value

    @model_validator(mode="after")
    def validate_order_details(self) -> "Order":
        if len(self.items) != len(self.quantities):
            raise ValueError("Each ordered item must have a matching quantity.")

        subtotal = sum(MENU[item] * qty for item, qty in zip(self.items, self.quantities))
        if self.order_type == "delivery":
            cleaned_address = (self.address or "").strip()
            if not cleaned_address:
                raise ValueError("Delivery address is required for delivery orders.")
            if subtotal < DELIVERY_MIN_ORDER:
                raise ValueError(
                    f"Campus delivery requires a minimum order of ₹{DELIVERY_MIN_ORDER} (got ₹{subtotal})."
                )
            self.address = cleaned_address
        else:
            self.address = None

        self.date = self.date.strip() if self.date and self.date.strip() else None
        self.total = calculate_order_total(self.items, self.quantities, self.order_type)
        return self


# ---------------------------------------------------------------------------
# Shared state – keys filled in progressively by each node
# ---------------------------------------------------------------------------
class CafeteriaState(TypedDict, total=False):
    message:  str    # raw customer/student message
    order:    dict   # written by sales (Pydantic + total)
    approved: bool   # written by owner_approval
    reply:    str    # written by operations or decline


extractor = llm.with_structured_output(Order)

_MENU_LIST = ", ".join(f"{item} (₹{price})" for item, price in MENU.items())
_EXTRACTION_PROMPT = (
    "You are the order extractor for CampusBite, a campus cafeteria assistant.\n"
    f"Cafeteria hours: {CAFETERIA_HOURS}.\n"
    f"Available menu items: {_MENU_LIST}.\n"
    f"Delivery policy: campus delivery requires a minimum subtotal of ₹{DELIVERY_MIN_ORDER} and adds a ₹{DELIVERY_FEE} delivery fee.\n"
    "Rules:\n"
    "1. Use exact lowercase menu item names when an item matches the menu.\n"
    "2. Never substitute an unavailable or ambiguous item (such as 'donuts', 'farmhouse pizza', or generic 'sandwiches' instead of 'veg sandwich'/'chicken sandwich') with a menu item; output the customer's requested item verbatim so validation rejects it.\n"
    "3. Preserve the exact numeric quantities stated by the customer (including 0 or negative numbers) without changing them.\n"
    "4. Extract order_type strictly as 'dine-in', 'takeaway', or 'delivery'.\n"
    "5. Include address only for delivery orders (set null for dine-in or takeaway).\n"
    "6. Set date to null if the customer did not specify an order or pickup date."
)


def format_order_summary(order: dict) -> str:
    """Format a readable CampusBite order summary for owner/staff approval."""
    items_str = ", ".join(
        f"{qty} × {item}" for item, qty in zip(order["items"], order["quantities"])
    )
    date_str = order.get("date") or "Not specified"
    parts = [
        order["name"],
        items_str,
        f"type={order['order_type']}",
    ]
    if order.get("order_type") == "delivery" and order.get("address"):
        parts.append(f"address={order['address']}")
    parts.append(f"date={date_str}")
    parts.append(f"₹{order['total']}")
    return " · ".join(parts)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def sales(state: CafeteriaState) -> dict:
    """Sales & Support: extract and validate the order, compute total."""
    order = extractor.invoke([
        SystemMessage(content=_EXTRACTION_PROMPT),
        HumanMessage(content=state["message"]),
    ])
    for item in order.items:
        if item not in MENU:
            raise ValueError(f"'{item}' is not on the CampusBite menu.")
    for qty in order.quantities:
        if qty < 1:
            raise ValueError(f"Invalid quantity: {qty}. Quantity must be at least 1.")

    subtotal = sum(MENU[item] * qty for item, qty in zip(order.items, order.quantities))
    if order.order_type == "delivery" and subtotal < DELIVERY_MIN_ORDER:
        raise ValueError(
            f"Campus delivery requires a minimum order of ₹{DELIVERY_MIN_ORDER} (got ₹{subtotal})."
        )

    total = calculate_order_total(order.items, order.quantities, order.order_type)
    return {"order": {**order.model_dump(), "total": total}}


def owner_approval(state: CafeteriaState) -> dict:
    """Human-in-the-loop: pause and wait for the cafeteria manager's yes / no."""
    order = state["order"]
    decision = interrupt({
        "question": "Approve this order?",
        "summary": format_order_summary(order),
        "order": order,
    })
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def operations(state: CafeteriaState) -> dict:
    """Operations: save the confirmed order and send a reply."""
    o = state["order"]
    save_order(o)
    items_str = ", ".join(
        f"{qty} × {item}" for item, qty in zip(o["items"], o["quantities"])
    )
    date_str = o.get("date") or "today"
    delivery_str = (
        f" to {o['address']}"
        if o.get("order_type") == "delivery" and o.get("address")
        else ""
    )
    return {
        "reply": (
            f"Confirmed, {o['name']}! "
            f"{items_str} ({o['order_type']}{delivery_str}) "
            f"for {date_str} – ₹{o['total']}."
        )
    }


def decline(state: CafeteriaState) -> dict:
    """Politely inform the customer that the order could not be confirmed."""
    return {
        "reply": "Sorry, we can't confirm this CampusBite order right now. The cafeteria staff will contact you shortly."
    }


def after_approval(state: CafeteriaState) -> str:
    """Conditional edge: route to operations (yes) or decline (no)."""
    return "operations" if state.get("approved") else "decline"


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------
builder = StateGraph(CafeteriaState)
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
