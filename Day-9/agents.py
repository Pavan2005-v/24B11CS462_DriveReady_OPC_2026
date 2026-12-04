import logging
import os
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import (
    llm,
    MENU,
    DELIVERY_MIN_ORDER,
    calculate_order_total,
    get_menu,
    get_price,
    is_open,
    search_faq,
    save_order,
    send_email,
)

log = logging.getLogger("team")


# ---------------------------------------------------------------------------
# Pydantic models – structured hand-off between Sales & Support and Operations
# ---------------------------------------------------------------------------
class Order(BaseModel):
    """A structured order extracted from a CampusBite student or customer message."""
    name: str = Field(min_length=1, description="Student or customer name")
    items: list[str] = Field(
        min_length=1,
        description="Exact lowercase menu items from the CampusBite menu",
    )
    quantities: list[int] = Field(
        min_length=1,
        description="Quantity for each ordered item (must be >= 1)",
    )
    order_type: Literal["dine-in", "takeaway", "delivery"] = Field(
        description="Order type: dine-in, takeaway, or delivery"
    )
    address: Optional[str] = Field(
        default=None,
        description="Campus delivery address (required for delivery orders, null otherwise)",
    )
    date: Optional[str] = Field(
        default=None,
        description="Optional requested order or pickup date as the customer said it, or null",
    )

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
        normalized = [item.strip().lower() for item in value]
        for item in normalized:
            if item not in MENU:
                raise ValueError(f"'{item}' is not on the CampusBite menu.")
        return normalized

    @field_validator("quantities")
    @classmethod
    def validate_quantities(cls, value: list[int]) -> list[int]:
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
                    f"Campus delivery requires a minimum order of Rs {DELIVERY_MIN_ORDER} (got Rs {subtotal})."
                )
            self.address = cleaned_address
        else:
            self.address = None

        self.date = self.date.strip() if self.date and self.date.strip() else None
        return self


class OrderCheck(BaseModel):
    """Checks whether a message contains a complete CampusBite order."""
    complete: bool = Field(
        description=(
            "True ONLY if the customer is placing an order and name, valid menu items, "
            "quantities (>= 1), and order_type (dine-in, takeaway, or delivery) are ALL given "
            "(plus campus address and subtotal >= Rs 100 when order_type is delivery). "
            "False for questions, incomplete orders, or invalid items/quantities."
        )
    )
    order: Optional[Order] = Field(
        default=None,
        description="Fill ONLY when complete is true",
    )


# ---------------------------------------------------------------------------
# Role 1: Sales & Support
# ---------------------------------------------------------------------------
SALES_PROMPT = """You are Sales & Support for CampusBite, the campus cafeteria assistant.
Use get_menu to list the menu, get_price for item prices, is_open for timings, and search_faq for policies and availability; never guess or invent items, prices, hours, or policies.
We offer dine-in, takeaway, and campus delivery (minimum order Rs 100, Rs 10 delivery fee).
Cafeteria hours are 8 AM to 8 PM Monday through Saturday; closed on Sundays.
If the student wants to order, make sure you have: name, menu item(s),
quantity (>= 1), and order_type (dine-in, takeaway, or delivery); if delivery,
also collect a campus delivery address and ensure subtotal is at least Rs 100; date is optional.
Ask for anything missing.
When an order is complete, state the total and say the cafeteria owner will confirm it.
Keep replies friendly and concise (under 100 words when listing the full menu, otherwise under 60 words)."""

sales_agent = create_agent(
    model=llm,
    tools=[get_menu, get_price, is_open, search_faq],
    system_prompt=SALES_PROMPT,
)
checker = llm.with_structured_output(OrderCheck)


def sales(state: dict) -> dict:
    """Sales & Support: answer questions or collect and validate a complete order."""
    result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {
        "reply": result["messages"][-1].content,
        "done": state.get("done", []) + ["sales"],
    }
    try:
        check = checker.invoke([
            (
                "system",
                "Always respond using the OrderCheck schema. "
                "Set complete=True and populate order ONLY if the message contains a complete CampusBite order; "
                "otherwise set complete=False and order=None.",
            ),
            ("human", state["message"]),
        ])
    except Exception as exc:
        log.info("sales: order check rejected or failed (%s)", exc)
        check = None
    if check and check.complete and check.order:
        o = check.order.model_dump()
        o["total"] = calculate_order_total(o["items"], o["quantities"], o["order_type"])
        update["order"] = o
    log.info("sales: order=%s", update.get("order"))
    return update


# ---------------------------------------------------------------------------
# Role 2: Marketing
# ---------------------------------------------------------------------------
def marketing(state: dict) -> dict:
    """Marketing: draft short promotional posts for CampusBite (owner reviews before posting)."""
    post = llm.invoke([
        (
            "system",
            "You write short, warm Instagram/WhatsApp posts for CampusBite Campus Cafeteria. "
            "Under 45 words. Never invent prices, discounts, or delivery offers the owner didn't give.",
        ),
        ("human", state["message"]),
    ]).content
    log.info("marketing: draft post written")
    return {
        "post": post,
        "reply": "Draft post for you to review:\n" + post,
        "done": state.get("done", []) + ["marketing"],
    }


# ---------------------------------------------------------------------------
# Human-in-the-loop: Owner Approval
# ---------------------------------------------------------------------------
def owner_approval(state: dict) -> dict:
    """Pause the graph and wait for the cafeteria owner's yes / no."""
    decision = interrupt({"question": "Approve this CampusBite order?", "order": state["order"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


# ---------------------------------------------------------------------------
# Role 3: Operations (and Decline)
# ---------------------------------------------------------------------------
def operations(state: dict) -> dict:
    """Operations: save approved order, generate invoice, and email the owner."""
    o = state["order"]
    save_order(o)
    items_str = ", ".join(f"{qty} × {item}" for item, qty in zip(o["items"], o["quantities"]))
    date_str = o.get("date") or "today"
    delivery_str = (
        f" to {o['address']}"
        if o.get("order_type") == "delivery" and o.get("address")
        else ""
    )
    invoice = (
        f"INVOICE · CampusBite Cafeteria\n"
        f"{o['name']} · {items_str} ({o['order_type']}{delivery_str}) · {date_str}\n"
        f"Total: Rs {o['total']}"
    )
    owner_email = (
        os.environ.get("OWNER_EMAIL")
        or os.environ.get("GMAIL_ADDRESS")
        or os.environ.get("GMAIL_SENDER_EMAIL")
        or ""
    ).strip()
    send_email(
        owner_email,
        f"CampusBite Invoice: {o['name']} · Rs {o['total']}",
        invoice,
    )
    log.info("operations: saved and invoiced Rs %s", o["total"])
    return {
        "invoice": invoice,
        "reply": f"Confirmed, {o['name']}!\n{invoice}",
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    """Politely inform the student that the order could not be confirmed."""
    log.info("decline: owner said no")
    return {
        "reply": "Sorry, we can't confirm this CampusBite order right now. The cafeteria staff will contact you shortly."
    }
