"""
test_graph.py – Automated tests for the CampusBite Bot approval graph.

Day 7 automated test suite:
  1. YES path               → order confirmed and saved to an isolated test CSV.
  2. NO path                → polite decline, nothing saved.
  3. Invalid item           → rejected at sales before the owner is asked.
  4. Invalid quantity       → rejected at sales before the owner is asked.
  5. Delivery under minimum → rejected at sales before the owner is asked.
  6. Break-on-purpose demo (described; not executed to avoid duplicate writes).

Run:
    python test_graph.py

Uses a temporary CSV file so existing data/orders.csv customer records are never modified.
The script prints PASS / FAIL for every scenario and exits 0 on success.
"""
import csv
import os
import sys
import tempfile
import uuid
from unittest.mock import patch

from langgraph.types import Command
import graph as graph_module
from graph import graph, format_order_summary
from tools import save_order as real_save_order


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
TEST_CSV = ""


def row_count() -> int:
    if not TEST_CSV or not os.path.exists(TEST_CSV):
        return 0
    with open(TEST_CSV, encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


def invoke_with_approval(message: str, owner_answer: str):
    """Invoke the graph, automatically resume the interrupt with owner_answer."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = graph.invoke({"message": message}, config)

    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        summary = payload.get("summary") or format_order_summary(payload["order"])
        print(f"  [INTERRUPT] {payload['question']}")
        print(f"              {summary}")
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
        "I'm Ravi. I want 2 chicken biryani and 3 samosa for takeaway tomorrow.",
        "yes",
    )
    after = row_count()
    assert result["reply"].startswith("Confirmed"), f"Unexpected reply: {result['reply']}"
    assert "₹300" in result["reply"], f"Expected calculated total ₹300 in reply: {result['reply']}"
    assert after == before + 1, f"Expected 1 new row, got {after - before}"
    print(f"  Reply  : {result['reply']}")
    print(f"  Saved  : {after} row(s) in isolated test CSV")


def test_no_path():
    """Owner says no → polite decline, nothing saved."""
    before = row_count()
    result = invoke_with_approval(
        "Hi I'm Priya. 1 chicken biryani and 2 coffee for delivery to Hostel Block B, Room 204.",
        "no",
    )
    after = row_count()
    assert "can't confirm" in result["reply"].lower(), f"Unexpected reply: {result['reply']}"
    assert after == before, f"Expected no new rows, got {after - before}"
    print(f"  Reply  : {result['reply']}")
    print(f"  CSV rows unchanged at {after}")


def test_invalid_item():
    """'2 farmhouse pizzas' → rejected at sales; owner never asked."""
    before = row_count()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    rejected = False
    try:
        result = graph.invoke(
            {"message": "I'm Arjun. I want 2 farmhouse pizzas for takeaway tomorrow."},
            config,
        )
        if "__interrupt__" in result:
            raise AssertionError("Graph reached owner_approval with an invalid item!")
    except AssertionError:
        raise
    except Exception as exc:
        rejected = True
        print(f"  Validation error caught at sales node: {type(exc).__name__}")
    assert rejected, "Expected invalid item order to be rejected at sales node."
    after = row_count()
    assert after == before, f"CSV must not change for invalid items; got {after - before} new rows"
    print(f"  Owner was never asked. CSV still at {after} row(s).")


def test_invalid_quantity():
    """'0 veg burger' → rejected at sales; owner never asked."""
    before = row_count()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    rejected = False
    try:
        result = graph.invoke(
            {"message": "I'm Meera. Order 0 veg burger for dine-in today."},
            config,
        )
        if "__interrupt__" in result:
            raise AssertionError("Graph reached owner_approval with an invalid quantity!")
    except AssertionError:
        raise
    except Exception as exc:
        rejected = True
        print(f"  Validation error caught at sales node: {type(exc).__name__}")
    assert rejected, "Expected invalid quantity order to be rejected at sales node."
    after = row_count()
    assert after == before, f"CSV must not change for invalid quantities; got {after - before} new rows"
    print(f"  Owner was never asked. CSV still at {after} row(s).")


def test_delivery_below_minimum():
    """'1 samosa for delivery' (₹20 < ₹100 min) → rejected at sales; owner never asked."""
    before = row_count()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    rejected = False
    try:
        result = graph.invoke(
            {"message": "I'm Kiran. I want 1 samosa for delivery to Library Gate."},
            config,
        )
        if "__interrupt__" in result:
            raise AssertionError("Graph reached owner_approval with delivery below minimum!")
    except AssertionError:
        raise
    except Exception as exc:
        rejected = True
        print(f"  Validation error caught at sales node: {type(exc).__name__}")
    assert rejected, "Expected sub-minimum delivery order to be rejected at sales node."
    after = row_count()
    assert after == before, f"CSV must not change for invalid delivery orders; got {after - before} new rows"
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
    ("YES path               – order saved",      test_yes_path),
    ("NO path                – nothing saved",    test_no_path),
    ("Invalid item           – blocked at sales", test_invalid_item),
    ("Invalid quantity       – blocked at sales", test_invalid_quantity),
    ("Delivery under minimum – blocked at sales", test_delivery_below_minimum),
    ("Break-on-purpose (explained)",              test_break_on_purpose_explained),
]


def main():
    global TEST_CSV
    print("=" * 60)
    print("CampusBite Bot Approval Graph – Day 7 Automated Tests")
    print("=" * 60)
    passed = failed = 0

    with tempfile.TemporaryDirectory() as tmp_dir:
        TEST_CSV = os.path.join(tmp_dir, "orders.csv")
        with patch.object(
            graph_module,
            "save_order",
            side_effect=lambda order: real_save_order(order, path=TEST_CSV),
        ):
            for name, fn in TESTS:
                print(f"\n[TEST] {name}")
                try:
                    fn()
                    print("  ✅ PASS")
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
