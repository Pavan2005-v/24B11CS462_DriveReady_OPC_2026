"""
app.py – Sweet Crumbs approval loop.

Run from DAY7/:
    python app.py

One thread per order. The graph pauses at owner_approval (interrupt),
shows the owner a summary, and continues only after a yes or no.
"""
import uuid
from langgraph.types import Command
from graph import graph


def run():
    print("Sweet Crumbs Home Bakery – Order Approval System")
    print("Type 'quit' to exit.\n")

    while True:
        msg = input("Customer: ").strip()
        if msg.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        config = {"configurable": {"thread_id": str(uuid.uuid4())}}

        try:
            result = graph.invoke({"message": msg}, config)

            if "__interrupt__" in result:
                payload = result["__interrupt__"][0].value
                order   = payload["order"]
                print(
                    f"\nOWNER – Approve?  "
                    f"{order['name']} · {order['qty']} × {order['item']} · "
                    f"{order['date']} · eggless={order['eggless']} · Rs {order['total']}"
                )
                answer = input("yes / no: ").strip()
                result = graph.invoke(Command(resume=answer), config)

            print(f"Bot: {result['reply']}\n")

        except Exception as exc:
            print("Bot: Sorry, I couldn't read that order. Please include your name, item, quantity and date.")
            print(f"     (error: {exc})\n")


if __name__ == "__main__":
    run()
