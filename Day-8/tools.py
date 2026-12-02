"""
tools.py – Shared LLM, CampusBite menu/hours/FAQs, ChromaDB retrieval, and CSV persistence.
"""
import csv
import os
import chromadb
from dotenv import load_dotenv, find_dotenv
from langchain.tools import tool
from langchain_groq import ChatGroq

load_dotenv(find_dotenv(usecwd=True) or find_dotenv(), override=True)  # reads GROQ_API_KEY from .env

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHROMA_DIR = os.path.join(BASE_DIR, "data", "chroma")
DEFAULT_ORDERS_PATH = os.path.join(BASE_DIR, "data", "orders.csv")

# Source of truth from Days 4–7 (prices in INR)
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

# Actual opening hours from Days 3–7
HOURS = {
    "monday":    "8 AM to 8 PM",
    "tuesday":   "8 AM to 8 PM",
    "wednesday": "8 AM to 8 PM",
    "thursday":  "8 AM to 8 PM",
    "friday":    "8 AM to 8 PM",
    "saturday":  "8 AM to 8 PM",
    "sunday":    "Closed",
}

DELIVERY_MIN_ORDER = 100
DELIVERY_FEE = 10

# Actual CampusBite cafeteria policies from Days 3–7, aligned to MENU
FAQS = {
    "about":          "CampusBite is the campus cafeteria assistant for students and staff.",
    "cuisine":        "We serve vegetarian and non-vegetarian food.",
    "weekday_hours":  "Our Monday to Saturday timings are 8 AM to 8 PM.",
    "sunday_hours":   "The cafeteria is closed on Sundays.",
    "services":       "We offer dine-in, takeaway, and campus delivery services.",
    "delivery":       "Campus delivery is available for orders of Rs 100 or more, with a Rs 10 delivery fee.",
    "payment":        "We accept cash and UPI payments.",
    "availability":   "All orders are subject to food availability.",
    "confirmation":   "Students and customers must confirm their orders before they are recorded.",
    "menu": (
        "Our menu includes Chicken Biryani (Rs 120), Veg Biryani (Rs 90), "
        "Masala Dosa (Rs 50), Idli (Rs 30), Samosa (Rs 20), "
        "Veg Burger (Rs 70), Chicken Burger (Rs 100), "
        "Veg Sandwich (Rs 60), Chicken Sandwich (Rs 80), "
        "Tea (Rs 15), Coffee (Rs 25), and Fresh Lime Juice (Rs 40)."
    ),
}

# Persistent ChromaDB FAQ store
client = chromadb.PersistentClient(path=CHROMA_DIR)
faq = client.get_or_create_collection(name="campusbite_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))

CSV_FIELDNAMES = [
    "name",
    "items",
    "quantities",
    "order_type",
    "address",
    "date",
    "total",
]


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


@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one CampusBite menu item.

    Args:
        item: Menu item name, e.g. "chicken biryani", "masala dosa", or "coffee".
        qty: How many the customer wants (must be at least 1).
    """
    cleaned = item.lower().strip()
    price = MENU.get(cleaned)
    if price is None:
        return f"'{item}' is not on the CampusBite menu. Available items: {', '.join(MENU)}."
    if qty < 1:
        return "Quantity must be at least 1."
    return f"{qty} x {cleaned} = Rs {price * qty}"


@tool
def is_open(day: str) -> str:
    """Check CampusBite's opening hours for a day of the week, e.g. "sunday"."""
    cleaned = day.lower().strip()
    hours = HOURS.get(cleaned)
    if not hours:
        return f"'{day}' is not a day of the week."
    if hours.lower() == "closed":
        return f"Closed on {cleaned.capitalize()}."
    return f"Open {hours} on {cleaned.capitalize()}."


@tool
def search_faq(question: str) -> str:
    """Search CampusBite's policies and FAQs: dine-in, takeaway, campus delivery policy
    (minimum Rs 100, Rs 10 fee), payment methods (cash/UPI), timings, menu overview,
    and order policies. Use for any question about rules, policies, or services;
    use get_price for exact item totals and is_open for specific day opening hours."""
    results = faq.query(query_texts=[question], n_results=3)
    docs = results.get("documents", [[]])[0]
    if not docs:
        return "The requested information is not available in the CampusBite knowledge base."
    return "\n".join(docs)
