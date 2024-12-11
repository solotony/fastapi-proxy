"""Pricing data transformation utilities."""

from app.schemas.pricing import HotelPricingResponse


def filter_by_program(data: HotelPricingResponse, program_id: str) -> HotelPricingResponse:
    """Return only room entries matching the given program_id.

    Keys are expected in the form ``{room_id}_{program_id}``.
    """
    suffix = f"_{program_id}"
    return {key: periods for key, periods in data.items() if key.endswith(suffix)}


def extract_room_id(room_program_key: str, program_id: str) -> str:
    """Extract room_id from a composite key."""
    suffix = f"_{program_id}"
    if room_program_key.endswith(suffix):
        return room_program_key[: -len(suffix)]
    return room_program_key
