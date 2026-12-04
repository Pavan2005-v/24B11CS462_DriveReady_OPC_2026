"""
tools.py – Shared LLM, CampusBite menu/hours/FAQs, ChromaDB retrieval,
Google Sheets persistence (with CSV backup), and Gmail invoice notifications.
"""
import csv
import logging
import os
import smtplib
from email.message import EmailMessage
import chromadb
import gspread
from dotenv import load_dotenv, find_dotenv
from langchain.tools import tool
from langchain_groq import ChatGroq

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
CREDENTIALS_PATH = os.path.join(BASE_DIR, "credentials.json")
CHROMA_DIR = os.path.join(BASE_DIR, "data", "chroma")
DEFAULT_ORDERS_PATH = os.path.join(BASE_DIR, "data", "orders.csv")

load_dotenv(ENV_PATH if os.path.exists(ENV_PATH) else find_dotenv(), override=True)

log = logging.getLogger("team")

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

# Source of truth from Days 4–8 (prices in INR)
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

# Actual opening hours from Days 3–8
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

# Actual CampusBite cafeteria policies from Days 3–8, aligned to MENU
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

# Column order matching the CampusBite Orders Google Sheet
CSV_FIELDNAMES = [
    "name",
    "items",
    "quantities",
    "date",
    "order_type",
    "address",
    "total",
]

_sheet = None


def _env_first(*keys: str, default: str = "") -> str:
    """Return the first non-empty environment variable value among keys."""
    for key in keys:
        val = os.environ.get(key, "").strip()
        if val:
            return val
    return default


def _get_sheet():
    """Lazily open the configured Google Sheet using the service account JSON key."""
    global _sheet
    if _sheet is None:
        sheet_id = _env_first("SHEET_ID", "GOOGLE_SHEET_ID")
        if not sheet_id:
            raise KeyError("Missing SHEET_ID or GOOGLE_SHEET_ID in .env")

        creds_raw = _env_first("GOOGLE_SERVICE_ACCOUNT_FILE", default="credentials.json")
        creds_path = (
            creds_raw
            if os.path.isabs(creds_raw) or os.path.exists(creds_raw)
            else os.path.join(BASE_DIR, creds_raw)
        )
        if not os.path.exists(creds_path):
            raise FileNotFoundError(f"Service account key not found at {creds_path}")

        gc = gspread.service_account(filename=creds_path)
        spreadsheet = gc.open_by_key(sheet_id)
        ws_name = _env_first("GOOGLE_WORKSHEET_NAME")
        _sheet = spreadsheet.worksheet(ws_name) if ws_name else spreadsheet.sheet1
    return _sheet


def calculate_order_total(items: list[str], quantities: list[int], order_type: str) -> int:
    """Calculate total order amount in INR, adding the delivery fee for delivery orders."""
    subtotal = sum(MENU[item] * qty for item, qty in zip(items, quantities))
    return subtotal + (DELIVERY_FEE if order_type == "delivery" else 0)


def _format_order_fields(order: dict) -> dict:
    """Normalize a CampusBite order dict into flat string/int fields for Sheets and CSV."""
    items = order.get("items", [])
    quantities = order.get("quantities", [])
    return {
        "name": order.get("name", ""),
        "items": ", ".join(items) if isinstance(items, list) else str(items),
        "quantities": ", ".join(str(q) for q in quantities) if isinstance(quantities, list) else str(quantities),
        "date": order.get("date") or "",
        "order_type": order.get("order_type", ""),
        "address": order.get("address") or "",
        "total": order.get("total", 0),
    }


def save_order_csv(order: dict, path: str = DEFAULT_ORDERS_PATH) -> None:
    """Append one approved CampusBite order to the local CSV backup file."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0
    row = _format_order_fields(order)

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        if is_new:
            writer.writeheader()
        writer.writerow(row)
    log.info("csv: order backup saved for %s", row["name"])


def save_order(order: dict) -> None:
    """Save an approved order to Google Sheets; fall back to CSV if Sheets fails."""
    fields = _format_order_fields(order)
    row = [fields[col] for col in CSV_FIELDNAMES]
    try:
        sheet = _get_sheet()
        sheet.append_row(row)
        log.info("sheets: row added for %s", fields["name"])
    except Exception:
        log.exception("Sheets failed; saved to CSV instead")
        save_order_csv(order)


def send_email(to: str, subject: str, body: str) -> bool:
    """Send an invoice/confirmation email via Gmail SMTP_SSL without crashing on error."""
    try:
        gmail_address = _env_first("GMAIL_ADDRESS", "GMAIL_SENDER_EMAIL")
        gmail_app_password = os.environ["GMAIL_APP_PASSWORD"].replace(" ", "").strip()
        recipient = (to or "").strip() or gmail_address
        if not gmail_address or not gmail_app_password or not recipient:
            raise ValueError("GMAIL_ADDRESS/GMAIL_SENDER_EMAIL, GMAIL_APP_PASSWORD, and recipient email are required.")

        msg = EmailMessage()
        msg["From"] = gmail_address
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(body)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_address, gmail_app_password)
            server.send_message(msg)
        log.info("gmail: sent '%s'", subject)
        return True
    except Exception:
        log.exception("Email failed")
        return False


@tool
def get_menu() -> str:
    """Get the full CampusBite cafeteria menu with all available food items and prices in INR.
    Use whenever a customer asks to see the menu or what food items are available."""
    items = "\n".join(f"- {item.title()}: Rs {price}" for item, price in MENU.items())
    return f"CampusBite Menu (INR):\n{items}"


@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one CampusBite menu item.

    Args:
        item: Menu item name, e.g. "chicken biryani", "masala dosa", or "coffee".
        qty: How many the customer wants (must be at least 1).
    """
    cleaned = item.lower().strip()
    if qty < 1:
        return "Quantity must be at least 1."
    price = MENU.get(cleaned)
    if price is not None:
        return f"{qty} x {cleaned} = Rs {price * qty}"

    matches = [name for name in MENU if cleaned in name]
    if matches:
        details = ", ".join(f"{qty} x {name} = Rs {MENU[name] * qty}" for name in matches)
        return f"Matching CampusBite menu item(s): {details}"

    return f"'{item}' is not on the CampusBite menu. Available items: {', '.join(MENU)}."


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
