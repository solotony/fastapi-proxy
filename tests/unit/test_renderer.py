"""Tests for HTML renderer."""

from datetime import UTC, date, datetime

from app.schemas.pricing import PricePeriod
from app.services.renderer import HtmlRenderer

SAMPLE = {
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
            date_from=date(2026, 7, 8),
            date_to=date(2026, 7, 14),
            whole=110,
            place=75,
            extra=22,
            child=55,
        )
    ],
}


def test_render_contains_hotel_and_rooms() -> None:
    renderer = HtmlRenderer()
    html = renderer.render(
        "hotel-abc",
        "standard",
        SAMPLE,
        generated_at=datetime(2026, 6, 1, tzinfo=UTC),
    )
    assert "hotel-abc" in html
    assert "standard" in html
    assert "Room 101" in html
    assert "Room 102" in html
    assert "2026-07-01" in html
    assert "2026-07-07" in html
    assert "<table>" in html
