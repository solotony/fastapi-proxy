"""Mock pricing data generator."""

import random
from datetime import date, timedelta

from app.schemas.pricing import HotelPricingResponse, PricePeriod

ROOM_IDS = ["101", "102", "103", "201", "202"]
PROGRAM_IDS = ["standard", "all_inclusive", "half_board"]
PERIODS_PER_ROOM = 4


def generate_hotel_prices(hotel_id: str) -> HotelPricingResponse:
    """Generate realistic mock pricing data for a hotel."""
    rng = random.Random(hash(hotel_id) & 0xFFFFFFFF)
    result: HotelPricingResponse = {}
    base_date = date(2026, 7, 1)

    for room_id in ROOM_IDS:
        for program_id in PROGRAM_IDS:
            key = f"{room_id}_{program_id}"
            periods: list[PricePeriod] = []
            cursor = base_date

            for i in range(PERIODS_PER_ROOM):
                period_length = rng.randint(5, 14)
                date_from = cursor
                date_to = cursor + timedelta(days=period_length - 1)
                base_price = rng.randint(80, 200) + int(room_id) % 50

                periods.append(
                    PricePeriod(
                        date_from=date_from,
                        date_to=date_to,
                        whole=base_price,
                        place=int(base_price * 0.7),
                        extra=int(base_price * 0.2),
                        child=int(base_price * 0.5),
                    )
                )
                cursor = date_to + timedelta(days=1)

            result[key] = periods

    return result
