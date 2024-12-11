"""Tests for program_id filtering of hotel pricing data."""

from datetime import date

from app.schemas.pricing import PricePeriod
from app.utils.pricing import extract_room_id, filter_by_program

SAMPLE_DATA = {
    "101_standard": [
        PricePeriod(
            date_from=date(2026, 7, 1),
            date_to=date(2026, 7, 7),
            whole=100,
            place=70,
            extra=20,
            child=50,
        )
    ],
    "102_standard": [
        PricePeriod(
            date_from=date(2026, 7, 1),
            date_to=date(2026, 7, 7),
            whole=110,
            place=75,
            extra=22,
            child=55,
        )
    ],
    "101_all_inclusive": [
        PricePeriod(
            date_from=date(2026, 7, 1),
            date_to=date(2026, 7, 7),
            whole=200,
            place=140,
            extra=40,
            child=100,
        )
    ],
}


def test_filter_by_program() -> None:
    filtered = filter_by_program(SAMPLE_DATA, "standard")
    assert set(filtered.keys()) == {"101_standard", "102_standard"}
    assert len(filtered["101_standard"]) == 1


def test_filter_by_program_empty() -> None:
    filtered = filter_by_program(SAMPLE_DATA, "unknown")
    assert filtered == {}


def test_extract_room_id() -> None:
    assert extract_room_id("101_standard", "standard") == "101"
