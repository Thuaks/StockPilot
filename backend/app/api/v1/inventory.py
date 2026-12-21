from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_membership,
    require_roles,
)
from app.core.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.db.session import get_db
from app.models.business_membership import BusinessMembership
from app.schemas.inventory import (
    InventoryResponse,
    StockAdjustmentRequest,
    StockInRequest,
    StockMovementResponse,
    StockOperationResponse,
    StockOutRequest,
)
from app.schemas.pagination import PaginatedResponse
from app.services.inventory import (
    InsufficientStockError,
    InventoryProductNotFoundError,
    adjust_stock,
    get_inventory,
    get_product_inventory,
    get_stock_movements,
    stock_in,
    stock_out,
)


router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
)


def get_request_ip(request: Request) -> str | None:
    """Return the direct client IP address when available."""

    if request.client is None:
        return None

    return request.client.host


@router.get(
    "",
    response_model=list[InventoryResponse],
)
def list_inventory(
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List inventory balances belonging to the selected business."""

    return get_inventory(
        db=db,
        business_id=membership.business_id,
    )


@router.get(
    "/movements",
    response_model=PaginatedResponse[StockMovementResponse],
)
def list_stock_movements(
    product_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=DEFAULT_PAGE_SIZE,
        ge=1,
        le=MAX_PAGE_SIZE,
    ),
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """List paginated stock movements with optional product filtering."""

    return get_stock_movements(
        db=db,
        business_id=membership.business_id,
        product_id=product_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{product_id}",
    response_model=InventoryResponse,
)
def retrieve_product_inventory(
    product_id: UUID,
    membership: BusinessMembership = Depends(
        get_current_membership
    ),
    db: Session = Depends(get_db),
):
    """Retrieve inventory for one product."""

    inventory = get_product_inventory(
        db=db,
        business_id=membership.business_id,
        product_id=product_id,
    )

    if inventory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory record not found.",
        )

    return inventory


@router.post(
    "/stock-in",
    response_model=StockOperationResponse,
    status_code=status.HTTP_201_CREATED,
)
def receive_stock(
    payload: StockInRequest,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager", "Staff")
    ),
    db: Session = Depends(get_db),
):
    """Receive stock into the selected business."""

    try:
        inventory, movement = stock_in(
            db=db,
            business_id=membership.business_id,
            product_id=payload.product_id,
            quantity=payload.quantity,
            unit_cost=payload.unit_cost,
            created_by=membership.user_id,
            notes=payload.notes,
            ip_address=get_request_ip(request),
        )

        return {
            "inventory": inventory,
            "movement": movement,
        }

    except InventoryProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "/stock-out",
    response_model=StockOperationResponse,
)
def remove_stock(
    payload: StockOutRequest,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager", "Staff")
    ),
    db: Session = Depends(get_db),
):
    """Remove stock from the selected business."""

    try:
        inventory, movement = stock_out(
            db=db,
            business_id=membership.business_id,
            product_id=payload.product_id,
            quantity=payload.quantity,
            created_by=membership.user_id,
            notes=payload.notes,
            ip_address=get_request_ip(request),
        )

        return {
            "inventory": inventory,
            "movement": movement,
        }

    except InventoryProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InsufficientStockError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/adjustments",
    response_model=StockOperationResponse,
)
def correct_stock(
    payload: StockAdjustmentRequest,
    request: Request,
    membership: BusinessMembership = Depends(
        require_roles("Owner", "Manager")
    ),
    db: Session = Depends(get_db),
):
    """Correct inventory discrepancies."""

    try:
        inventory, movement = adjust_stock(
            db=db,
            business_id=membership.business_id,
            product_id=payload.product_id,
            adjustment_type=payload.adjustment_type,
            quantity=payload.quantity,
            unit_cost=payload.unit_cost,
            created_by=membership.user_id,
            notes=payload.notes,
            ip_address=get_request_ip(request),
        )

        return {
            "inventory": inventory,
            "movement": movement,
        }

    except InventoryProductNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InsufficientStockError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc