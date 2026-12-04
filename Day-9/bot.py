"""
bot.py – Telegram front end for the CampusBite Cafeteria AI Workforce.

Run from Day-9/:
    python bot.py
"""
import asyncio
import logging
import os
import uuid
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "team.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # hide Telegram's polling noise

from team import graph  # noqa: E402  (tools.py loads .env)

log = logging.getLogger("team")
pending: dict[str, int] = {}  # thread_id -> customer chat id


def get_owner_chat_id() -> int:
    """Return the configured Telegram chat ID of the cafeteria owner."""
    raw = (
        os.environ.get("OWNER_CHAT_ID")
        or os.environ.get("OWNER_TELEGRAM_CHAT_ID")
        or ""
    ).strip()
    if not raw:
        raise KeyError("Missing OWNER_CHAT_ID or OWNER_TELEGRAM_CHAT_ID in .env")
    return int(raw)


def format_owner_order_message(order: dict) -> str:
    """Format a CampusBite order for the owner's Telegram approval message."""
    items_str = ", ".join(
        f"{qty} x {item}" for item, qty in zip(order["items"], order["quantities"])
    )
    date_str = order.get("date") or "today"
    delivery_str = (
        f" to {order['address']}"
        if order.get("order_type") == "delivery" and order.get("address")
        else ""
    )
    return (
        f"New CampusBite order:\n"
        f"{order['name']} · {items_str} ({order['order_type']}{delivery_str}) · "
        f"{date_str} · Rs {order['total']}"
    )


def run_team(payload, tid: str) -> dict:
    """Run the synchronous LangGraph team in a worker thread with recursion guard."""
    config = {"configurable": {"thread_id": tid}, "recursion_limit": 15}
    return graph.invoke(payload, config)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command with a CampusBite welcome message."""
    await update.message.reply_text(
        "Hi! I'm the CampusBite cafeteria assistant. "
        "Ask about our menu, prices, hours, or delivery policy, or place an order!"
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /myid command so the owner can discover their Telegram chat ID."""
    await update.message.reply_text(f"Your chat id is {update.effective_chat.id}")


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route incoming Telegram text messages through the CampusBite LangGraph team."""
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    owner_chat_id = get_owner_chat_id()
    text = update.message.text.strip()

    # Prevent customers from impersonating the owner via typed "Owner:" prefixes
    while text.lower().startswith("owner:"):
        text = text[6:].strip()
    if not text:
        await update.message.reply_text("Please type a question or food order for CampusBite.")
        return

    is_owner = chat_id == owner_chat_id
    tid = str(uuid.uuid4())
    role = "owner" if is_owner else "customer"
    log.info("telegram: new request from %s (tid=%s)", role, tid)

    try:
        result = await asyncio.to_thread(
            run_team, {"message": text, "is_owner": is_owner, "done": []}, tid
        )
    except GraphRecursionError:
        log.warning("telegram: GraphRecursionError (tid=%s)", tid)
        await update.message.reply_text(
            "Sorry, that took longer than expected. The cafeteria staff will reply personally."
        )
        return
    except Exception:
        log.exception("team error (tid=%s)", tid)
        await update.message.reply_text(
            "Sorry, something went wrong. Please try again in a minute."
        )
        return

    if "__interrupt__" in result:
        o = result["__interrupt__"][0].value["order"]
        pending[tid] = chat_id
        buttons = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("Approve", callback_data=f"yes|{tid}"),
                    InlineKeyboardButton("Decline", callback_data=f"no|{tid}"),
                ]
            ]
        )
        try:
            await context.bot.send_message(
                owner_chat_id,
                format_owner_order_message(o),
                reply_markup=buttons,
            )
            log.info("telegram: approval buttons sent to owner (tid=%s)", tid)
        except Exception:
            pending.pop(tid, None)
            log.exception("telegram: failed to send approval message to owner (tid=%s)", tid)
            await update.message.reply_text(
                "Sorry, we couldn't reach the cafeteria owner for confirmation right now. Please try again shortly."
            )
            return

    await update.message.reply_text(result.get("reply", "Thanks! We'll get back to you."))


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle Approve / Decline inline button taps from the configured owner only."""
    query = update.callback_query
    await query.answer()

    owner_chat_id = get_owner_chat_id()
    if query.from_user.id != owner_chat_id:
        log.warning("telegram: unauthorized button tap by user_id=%s", query.from_user.id)
        return

    if not query.data or "|" not in query.data:
        await query.edit_message_text("Invalid approval request.")
        return

    answer, tid = query.data.split("|", 1)
    if answer not in ("yes", "no"):
        await query.edit_message_text("Invalid approval decision.")
        return

    customer = pending.pop(tid, None)
    if customer is None:
        await query.edit_message_text("Already handled.")
        return

    try:
        result = await asyncio.to_thread(run_team, Command(resume=answer), tid)
    except Exception:
        log.exception("telegram: resume failed (tid=%s)", tid)
        await query.edit_message_text(query.message.text + "\nError processing decision.")
        await context.bot.send_message(
            customer,
            "Sorry, there was an error processing your order. The cafeteria staff will contact you shortly.",
        )
        return

    status_label = "Approved" if answer == "yes" else "Declined"
    log.info("telegram: owner %s order (tid=%s)", status_label.lower(), tid)
    await query.edit_message_text(query.message.text + f"\n{status_label}")
    await context.bot.send_message(customer, result["reply"])


def main() -> None:
    """Validate required startup configuration and start Telegram polling."""
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    if not token:
        raise KeyError("TELEGRAM_BOT_TOKEN is empty in .env")
    get_owner_chat_id()

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    log.info("telegram: CampusBite bot polling started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
