"""
test_graph.py – Automated tests for the Sweet Crumbs approval graph.

Day 7 student task (50%):
  1. Build the four-node graph (sales, owner_approval, operations, decline).
  2. Test the YES path  → order saved to data/orders.csv.
  3. Test the NO path   → nothing saved.
  4. Test invalid item  → Pydantic blocks before the owner is asked.
  5. Break-it-on-purpose demo (described; not executed to avoid duplicate writes).

Run:
    python test_graph.py

The script prints PASS / FAIL for every scenario and exits 0 on success.
"""
import csv
import os
import uuid
import sys

from langgraph.types import Command
from graph import graph

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
DATA_CSV = "data/orders.csv"

def row_count() -> int:
    if not os.path.exists(DATA_CSV):
        return 0
    with open(DATA_CSV, encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


def invoke_with_approval(message: str, owner_answer: str):
    """Invoke the graph, automatically resume the interrupt with owner_answer."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = graph.invoke({"message": message}, config)

    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        order   = payload["order"]
        print(f"  [INTERRUPT] {payload['question']}")
        print(f"              {order['name']} · {order['qty']} × {order['item']} · "
              f"{order['date']} · eggless={order['eggless']} · Rs {order['total']}")
        print(f"  Owner answers: {owner_answer}")
        result = graph.invoke(Command(resume=owner_answer), config)

    return result


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------
def test_yes_path():
    """Owner says yes → order confirmed and saved."""
    before = row_count()
    result = invoke_with_approval(
        "I'm Ravi. I need 2 eggless plum cakes for 24 Dec.", "yes"
    )
    after = row_count()
    assert result["reply"].startswith("Confirmed"), f"Unexpected reply: {result['reply']}"
    assert after == before + 1, f"Expected 1 new row, got {after - before}"
    print(f"  Reply  : {result['reply']}")
    print(f"  Saved  : {after} row(s) in {DATA_CSV}")


def test_no_path():
    """Owner says no → polite decline, nothing saved."""
    before = row_count()
    result = invoke_with_approval(
        "Hi I'm Priya. 3 chocolate cakes for Christmas.", "no"
    )
    after = row_count()
    assert "can't confirm" in result["reply"].lower(), f"Unexpected reply: {result['reply']}"
    assert after == before, f"Expected no new rows, got {after - before}"
    print(f"  Reply  : {result['reply']}")
    print(f"  CSV rows unchanged at {after}")


def test_invalid_item():
    """'3 donuts for Friday' → Pydantic/LLM rejects at sales; owner never asked."""
    before = row_count()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        result = graph.invoke({"message": "3 donuts for Friday"}, config)
        if "__interrupt__" in result:
            raise AssertionError("Graph reached owner_approval with an invalid item!")
    except AssertionError:
        raise
    except Exception as exc:
        print(f"  Validation error caught at sales node: {type(exc).__name__}")
    after = row_count()
    assert after == before, f"CSV must not change for invalid items; got {after - before} new rows"
    print(f"  Owner was never asked. CSV still at {after} row(s).")


def test_break_on_purpose_explained():
    """
    Explain (do not execute) what happens when save_order() is placed
    BEFORE interrupt() inside the owner_approval node.

    Result: on resume the node runs again from its first line, so the order
    is saved TWICE — and saved before the owner has approved it.

    Fix: keep save_order() in the operations node (after the interrupt).
    """
    print("  Code-review: if save_order() were placed above interrupt():")
    print("    def owner_approval_broken(state):")
    print("        save_order(state['order'])   # <-- runs on first call AND on resume")
    print("        decision = interrupt(...)     # pauses here")
    print("        return {'approved': ...}")
    print("  → The order is written to CSV once before approval and again after resume.")
    print("  Fix: move save_order() into the separate 'operations' node.")


# ---------------------------------------------------------------------------
# runner
# ---------------------------------------------------------------------------
TESTS = [
    ("YES path  – order saved",        test_yes_path),
    ("NO path   – nothing saved",      test_no_path),
    ("Invalid item – blocked at sales", test_invalid_item),
    ("Break-on-purpose (explained)",   test_break_on_purpose_explained),
]

def main():
    print("=" * 60)
    print("Sweet Crumbs Approval Graph – Day 7 Automated Tests")
    print("=" * 60)
    passed = failed = 0
    for name, fn in TESTS:
        print(f"\n[TEST] {name}")
        try:
            fn()
            print(f"  ✅ PASS")
            passed += 1
        except Exception as exc:
            print(f"  ❌ FAIL: {exc}")
            failed += 1
    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
