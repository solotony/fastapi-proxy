"""Cache invalidation API endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import get_invalidation_service
from app.schemas.price_list import InvalidateRequest, InvalidateResponse
from app.services.invalidation import InvalidationService

router = APIRouter(tags=["invalidate"])


@router.post("/invalidate", response_model=InvalidateResponse)
async def invalidate_cache(
    body: InvalidateRequest,
    service: InvalidationService = Depends(get_invalidation_service),
) -> InvalidateResponse:
    """Invalidate cached price lists by scope."""
    if not body.all and not body.hotel_id and not body.program_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Specify hotel_id, program_id, both, or all=true",
        )

    deleted = await service.invalidate(
        hotel_id=body.hotel_id,
        program_id=body.program_id,
        invalidate_all=body.all,
    )
    return InvalidateResponse(deleted_keys=deleted)
