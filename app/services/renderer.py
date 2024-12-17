"""HTML rendering for price lists."""

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.schemas.pricing import HotelPricingResponse
from app.utils.pricing import extract_room_id

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"


class HtmlRenderer:
    """Renders hotel pricing data into styled HTML via Jinja2."""

    def __init__(self) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(TEMPLATE_DIR)),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def render(
        self,
        hotel_id: str,
        program_id: str,
        pricing_data: HotelPricingResponse,
        generated_at: datetime | None = None,
    ) -> str:
        """Build HTML price list from filtered pricing data."""
        rooms = []
        for key, periods in sorted(pricing_data.items()):
            room_id = extract_room_id(key, program_id)
            rooms.append(
                {
                    "room_id": room_id,
                    "periods": [period.model_dump() for period in periods],
                }
            )

        template = self._env.get_template("price_list.html")
        return template.render(
            hotel_id=hotel_id,
            program_id=program_id,
            rooms=rooms,
            generated_at=generated_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
            if generated_at
            else None,
            year=datetime.now(UTC).year,
        )
