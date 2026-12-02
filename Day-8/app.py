"""
app.py – CampusBite Cafeteria AI Workforce CLI.

Run from Day8/:
    python app.py
"""
import logging
import os
import uuid
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "team.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
)

from team import graph


def run():
    print("CampusBite Cafeteria – AI Workforce")
    print("Type a student message, or start with 'Owner:' for marketing requests. 'quit' to stop.\n")

    while True:
        msg = input("\n> ").strip()
        if msg.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if not msg:
            continue

        config = {
            "configurable": {"thread_id": str(uuid.uuid4())},
            "recursion_limit": 15,
        }
        try:
            result = graph.invoke({"message": msg, "done": []}, config)
            if "__interrupt__" in result:
                o = result["__interrupt__"][0].value["order"]
                items_str = ", ".join(f"{q} × {i}" for i, q in zip(o["items"], o["quantities"]))
                date_str = o.get("date") or "Not specified"
                delivery_str = (
                    f" ({o['address']})"
                    if o.get("order_type") == "delivery" and o.get("address")
                    else ""
                )
                print(
                    f"\nOWNER, approve? {o['name']} · {items_str} · "
                    f"{o['order_type']}{delivery_str} · {date_str} · Rs {o['total']}"
                )
                answer = input("yes / no: ").strip()
                result = graph.invoke(Command(resume=answer), config)
            print("CampusBite:", result["reply"])
        except GraphRecursionError:
            print("CampusBite: Sorry, that took longer than expected. The cafeteria staff will reply personally.")
        except Exception:
            logging.getLogger("team").exception("error")
            print("CampusBite: Sorry, something went wrong. Please try again.")


if __name__ == "__main__":
    run()
