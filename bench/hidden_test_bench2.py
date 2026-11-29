"""Hidden acceptance tests for BENCH-2 – copied in only after a run to grade the result."""
from decimal import Decimal

import pytest

from shop import parse_price


@pytest.mark.parametrize("text,expected", [
    ("12,50 €", "12.50"), ("1.234,56 €", "1234.56"), ("1234.56", "1234.56"), ("12 €", "12.00"),
    ("  7,5 € ", "7.50"), ("0,99 €", "0.99"),
])
def test_valid(text, expected):
    result = parse_price(text)
    assert result == Decimal(expected)
    assert result.as_tuple().exponent == -2


@pytest.mark.parametrize("text", ["", "   ", "abc", "-5 €", "-1.234,56 €"])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_price(text)
