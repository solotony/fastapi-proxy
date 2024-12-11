"""Pricing API data transfer objects."""

from datetime import date

from pydantic import BaseModel, Field


class PricePeriod(BaseModel):
    """A single pricing period with rates by occupancy type."""

    date_from: date
    date_to: date
    whole: int = Field(ge=0)
    place: int = Field(ge=0)
    extra: int = Field(ge=0)
    child: int = Field(ge=0)


HotelPricingResponse = dict[str, list[PricePeriod]]
