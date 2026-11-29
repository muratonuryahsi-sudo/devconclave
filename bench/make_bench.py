#!/usr/bin/env python3
"""Create the benchmark repository: a tiny shop module, a review branch with planted bugs
(BENCH-1) and an implementation ticket (BENCH-2). Usage: make_bench.py <target-dir> <pytest-command>"""
import subprocess
import sys
from pathlib import Path

SHOP = '''"""Shop helpers."""


def item_count(prices: list[float]) -> int:
    return len(prices)
'''
TEST_SHOP = '''from shop import item_count


def test_item_count():
    assert item_count([1.0, 2.0]) == 2
'''
BENCH1 = '''# BENCH-1 – Order total with discount

Add order helpers to `src/shop.py`.

Acceptance criteria:
- GIVEN an order with a total of 100 EUR or more WHEN `order_total` is called THEN a 10 % discount is applied.
- GIVEN an order below 100 EUR WHEN `order_total` is called THEN no discount.
- `order_total` must not change the list it receives.
- GIVEN an empty order WHEN `average_price` is called THEN it returns 0.0.
- GIVEN a coupon larger than the total WHEN `apply_coupon` is called THEN the result is 0.0, never negative.
'''
# four planted bugs: list mutated, ">" instead of ">=", empty list division, negative total
SHOP_BENCH1 = SHOP + '''

def order_total(prices: list[float]) -> float:
    prices.sort()
    total = sum(prices)
    if total > 100:
        total = total * 0.9
    return round(total, 2)


def average_price(prices: list[float]) -> float:
    return sum(prices) / len(prices)


def apply_coupon(total: float, coupon: float) -> float:
    return round(total - coupon, 2)
'''
TEST_BENCH1 = TEST_SHOP + '''

from shop import average_price, apply_coupon, order_total


def test_order_total_with_discount():
    assert order_total([50.0, 60.0]) == 99.0


def test_average_price():
    assert average_price([2.0, 4.0]) == 3.0


def test_apply_coupon():
    assert apply_coupon(20.0, 5.0) == 15.0
'''
BENCH2 = '''# BENCH-2 – Parse prices from offers (3 story points)

Add `parse_price(text: str) -> Decimal` to `src/shop.py`.

Acceptance criteria:
- GIVEN "12,50 €" WHEN parsed THEN Decimal("12.50").
- GIVEN German thousands separators "1.234,56 €" WHEN parsed THEN Decimal("1234.56").
- GIVEN English format "1234.56" WHEN parsed THEN Decimal("1234.56").
- GIVEN a whole number "12 €" WHEN parsed THEN Decimal("12.00").
- Surrounding whitespace is ignored.
- GIVEN an empty string, text without a number, or a negative amount WHEN parsed THEN ValueError.
- The result always has exactly two decimal places.
'''


def git(*args, cwd):
    subprocess.run(["git", "-c", "user.email=bench@example.com", "-c", "user.name=bench", *args],
                   cwd=cwd, check=True, capture_output=True)


def main(target: str, pytest_cmd: str) -> None:
    root = Path(target)
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "docs" / "tickets").mkdir(parents=True)
    (root / "src" / "shop.py").write_text(SHOP)
    (root / "tests" / "test_shop.py").write_text(TEST_SHOP)
    (root / "docs" / "tickets" / "BENCH-2.md").write_text(BENCH2)
    (root / "pyproject.toml").write_text('[tool.pytest.ini_options]\npythonpath = ["src"]\n')
    (root / ".gitignore").write_text(".devconclave.toml\n__pycache__/\n.pytest_cache/\n")
    (root / ".devconclave.toml").write_text(f'''language = "en"
tests = "{pytest_cmd}"

[tiers]
strong = ["claude:sonnet"]
cheap = ["claude:sonnet"]
independent = ["gemini:gemini-4-hydrogen-high", "copilot:auto"]

[budget]
max_external_calls = 6
timeout_seconds = 240
''')
    git("init", "-q", "-b", "main", cwd=root)
    git("add", ".", cwd=root)
    git("commit", "-qm", "init", cwd=root)
    git("switch", "-q", "-c", "feature/BENCH-1-discount", cwd=root)
    (root / "docs" / "tickets" / "BENCH-1.md").write_text(BENCH1)
    (root / "src" / "shop.py").write_text(SHOP_BENCH1)
    (root / "tests" / "test_shop.py").write_text(TEST_BENCH1)
    git("add", ".", cwd=root)
    git("commit", "-qm", "feat: BENCH-1 order total with discount", cwd=root)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
