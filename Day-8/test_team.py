"""
test_team.py – Automated Day 8 sign-off tests for CampusBite Cafeteria AI Workforce.

Tests:
  1. Student FAQ question ("Do you deliver?") -> sales -> FINISH (no approval).
  2. Complete order + owner YES -> sales -> owner_approval -> operations -> invoice + CSV row.
  3. Complete order + owner NO  -> sales -> owner_approval -> decline -> CSV unchanged.
  4. Owner marketing request ("Owner: ...") -> marketing -> draft post -> FINISH.
  5. Logging & recursion safety check (team.log populated + GraphRecursionError demo).

Run from Day8/:
    python test_team.py
"""
import csv
import logging
import os
import sys
import tempfile
import uuid
from unittest.mock import patch

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "team.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
)

import agents as agents_module
from team import graph
from tools import save_order as real_save_order

TEST_CSV = ""


def row_count() -> int:
    if not TEST_CSV or not os.path.exists(TEST_CSV):
        return 0
    with open(TEST_CSV, encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


def test_faq_question():
    """Student question -> sales answers using search_faq -> FINISH, no approval."""
    before = row_count()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
    res = graph.invoke({"message": "Do you deliver?", "done": []}, cfg)
    assert "__interrupt__" not in res, "FAQ question should NOT trigger owner approval!"
    assert "reply" in res and len(res["reply"]) > 0
    assert row_count() == before
    print(f"  Reply: {res['reply']}")


def test_order_yes():
    """Complete order + owner YES -> operations saves & generates invoice."""
    before = row_count()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
    res = graph.invoke(
        {"message": "I'm Ravi, 2 chicken biryani and 3 samosa for takeaway.", "done": []},
        cfg,
    )
    assert "__interrupt__" in res, "Expected owner_approval interrupt!"
    o = res["__interrupt__"][0].value["order"]
    items_str = ", ".join(f"{q} × {i}" for i, q in zip(o["items"], o["quantities"]))
    print(f"  [INTERRUPT] Approve {o['name']} · {items_str} · Rs {o['total']}? -> yes")
    res = graph.invoke(Command(resume="yes"), cfg)

    assert "Confirmed, Ravi!" in res["reply"]
    assert "INVOICE" in res["reply"]
    assert row_count() == before + 1
    print(f"  Reply:\n{res['reply']}")


def test_order_no():
    """Complete order + owner NO -> decline, CSV unchanged."""
    before = row_count()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
    res = graph.invoke(
        {"message": "Hi, I'm Priya. Please book 1 chicken burger and 2 coffee for dine-in.", "done": []},
        cfg,
    )
    assert "__interrupt__" in res, "Expected owner_approval interrupt!"
    o = res["__interrupt__"][0].value["order"]
    items_str = ", ".join(f"{q} × {i}" for i, q in zip(o["items"], o["quantities"]))
    print(f"  [INTERRUPT] Approve {o['name']} · {items_str} · Rs {o['total']}? -> no")
    res = graph.invoke(Command(resume="no"), cfg)

    assert "can't confirm" in res["reply"].lower()
    assert row_count() == before
    print(f"  Reply: {res['reply']}")


def test_marketing_request():
    """Owner request -> marketing drafts post -> FINISH."""
    before = row_count()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 15}
    res = graph.invoke(
        {"message": "Owner: write a campus fest special post for CampusBite", "done": []},
        cfg,
    )
    assert "__interrupt__" not in res
    assert "post" in res and len(res["post"]) > 0
    assert row_count() == before
    print(f"  Reply: {res['reply']}")


def test_logging_and_recursion_limit():
    """Verify team.log recorded supervisor decisions and confirm low recursion_limit catches loops."""
    assert os.path.exists(LOG_FILE), "team.log was not created!"
    with open(LOG_FILE, encoding="utf-8") as f:
        log_text = f.read()
    assert "supervisor ->" in log_text, "Supervisor decisions missing from team.log"

    # Trigger GraphRecursionError safely with recursion_limit=2
    caught = False
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 2}
    try:
        graph.invoke({"message": "How much is chicken biryani?", "done": []}, cfg)
    except GraphRecursionError:
        caught = True
    assert caught, "Expected GraphRecursionError when recursion_limit=2!"
    print("  Verified: team.log records decisions & GraphRecursionError is caught cleanly.")


TESTS = [
    ("1. FAQ question (sales -> FINISH)",          test_faq_question),
    ("2. Order + YES (sales -> owner -> ops)",     test_order_yes),
    ("3. Order + NO  (sales -> owner -> decline)", test_order_no),
    ("4. Owner post  (marketing -> FINISH)",       test_marketing_request),
    ("5. Logging & recursion_limit safety",        test_logging_and_recursion_limit),
]


def main():
    global TEST_CSV
    print("=" * 64)
    print("CampusBite Cafeteria AI Workforce – Day 8 Sign-Off Tests")
    print("=" * 64)
    passed = failed = 0

    with tempfile.TemporaryDirectory() as tmp_dir:
        TEST_CSV = os.path.join(tmp_dir, "orders.csv")
        with patch.object(
            agents_module,
            "save_order",
            side_effect=lambda order: real_save_order(order, path=TEST_CSV),
        ):
            for name, fn in TESTS:
                print(f"\n[TEST] {name}")
                try:
                    fn()
                    print("  PASS")
                    passed += 1
                except Exception as exc:
                    print(f"  FAIL: {exc}")
                    failed += 1

    print("\n" + "=" * 64)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 64)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
