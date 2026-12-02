import csv
import os
from dotenv import load_dotenv, find_dotenv
from langchain_groq import ChatGroq

load_dotenv(find_dotenv(usecwd=True) or find_dotenv(), override=True)   # reads GROQ_API_KEY from .env

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

MENU = {
    "chicken biryani":   120,
    "veg biryani":        90,
    "masala dosa":        50,
    "idli":               30,
    "samosa":             20,
    "veg burger":         70,
    "chicken burger":    100,
    "veg sandwich":       60,
    "chicken sandwich":   80,
    "tea":                15,
    "coffee":             25,
    "fresh lime juice":   40,
}

CAFETERIA_HOURS = "8 AM–8 PM, Monday through Saturday (closed Sundays)"
DELIVERY_MIN_ORDER = 100
DELIVERY_FEE = 10

CSV_FIELDNAMES = [
    "name",
    "items",
    "quantities",
    "order_type",
    "address",
    "date",
    "total",
]

DEFAULT_ORDERS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "data",
    "orders.csv",
)


def calculate_order_total(items: list[str], quantities: list[int], order_type: str) -> int:
    """Calculate total order amount in INR, adding the delivery fee for delivery orders."""
    subtotal = sum(MENU[item] * qty for item, qty in zip(items, quantities))
    return subtotal + (DELIVERY_FEE if order_type == "delivery" else 0)


def save_order(order: dict, path: str = DEFAULT_ORDERS_PATH) -> None:
    """Append one approved CampusBite order to the CSV orders file."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0

    items = order.get("items", [])
    quantities = order.get("quantities", [])
    row = {
        "name": order.get("name", ""),
        "items": ", ".join(items) if isinstance(items, list) else str(items),
        "quantities": ", ".join(str(q) for q in quantities) if isinstance(quantities, list) else str(quantities),
        "order_type": order.get("order_type", ""),
        "address": order.get("address") or "",
        "date": order.get("date") or "",
        "total": order.get("total", 0),
    }

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        if is_new:
            writer.writeheader()
        writer.writerow(row)
