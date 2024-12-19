"""Price list API endpoints."""

from fastapi import APIRouter, Depends, Response, status

from app.core.deps import get_price_list_service
from app.schemas.price_list import (
    CreatePriceListRequest,
    CreatePriceListResponse,
    ProcessingResponse,
)
from app.services.price_list import (
    PriceListAcceptedResult,
    PriceListHtmlResult,
    PriceListProcessingResult,
    PriceListService,
)

router = APIRouter(prefix="/price-lists", tags=["price-lists"])


@router.post(
    "",
    response_model=CreatePriceListResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_price_list(
    body: CreatePriceListRequest,
    service: PriceListService = Depends(get_price_list_service),
) -> CreatePriceListResponse:
    """Create a generation task for a hotel price list."""
    result = await service.create_generation_task(body.hotel_id, body.program_id)
    assert isinstance(result, PriceListAcceptedResult)
    return CreatePriceListResponse(task_id=result.task_id)


@router.get("/{hotel_id}/{program_id}")
async def get_price_list(
    hotel_id: str,
    program_id: str,
    service: PriceListService = Depends(get_price_list_service),
) -> Response:
    """Return cached HTML or a processing status — never blocks on generation."""
    result = await service.get_price_list(hotel_id, program_id)

    if isinstance(result, PriceListHtmlResult):
        return Response(
            content=result.html,
            media_type="text/html",
            status_code=status.HTTP_200_OK,
            headers={
                "X-Cache-Hit": str(result.cache_hit).lower(),
                "X-Cache-Stale": str(result.cache_stale).lower(),
            },
        )

    if isinstance(result, PriceListProcessingResult):
        payload = ProcessingResponse()
        return Response(
            content=payload.model_dump_json(),
            media_type="application/json",
            status_code=status.HTTP_202_ACCEPTED,
        )

    raise RuntimeError("Unexpected price list result type")
