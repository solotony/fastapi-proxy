"""Tests for Redis key builders."""

from app.repositories import keys


def test_html_key() -> None:
    assert keys.html_key("h1", "std") == "price_list:html:h1:std"


def test_meta_key() -> None:
    assert keys.meta_key("h1", "std") == "price_list:meta:h1:std"


def test_hotel_pattern() -> None:
    assert keys.hotel_pattern("h1") == "price_list:*:h1:*"


def test_program_pattern() -> None:
    assert keys.program_pattern("std") == "price_list:*:*:std"
