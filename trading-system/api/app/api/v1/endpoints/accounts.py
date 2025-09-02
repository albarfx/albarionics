"""
Account endpoints for the MT5 Trading System API.
Handles account information, balance, and account management.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from uuid import UUID

from app.core.database import get_db
from app.services.account_service import AccountService
from app.services.trading_service import TradingService
from app.schemas.accounts import (
    AccountCreate,
    AccountUpdate,
    AccountResponse,
    AccountBalanceUpdate,
    AccountBalanceResponse,
    AccountSummaryResponse,
    AccountStatusResponse,
    AccountConnectionStatus,
    AccountFilterParams
)
from app.schemas.common import (
    DataResponse,
    ListResponse,
    ErrorResponse,
    PaginationParams,
    SortParams
)
from app.schemas.trading import TradeResponse, PositionResponse
from app.services.base_service import NotFoundError, DatabaseError, DuplicateError

router = APIRouter()


@router.post("/", response_model=DataResponse[AccountResponse], status_code=status.HTTP_201_CREATED)
async def create_account(
    account_data: AccountCreate,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountResponse]:
    """Create a new trading account."""
    try:
        account_service = AccountService(db)
        account = await account_service.create_account(account_data)
        await db.commit()
        
        return DataResponse(
            success=True,
            data=account,
            message="Account created successfully"
        )
    except DuplicateError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except DatabaseError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/", response_model=ListResponse[AccountResponse])
async def get_accounts(
    pagination: PaginationParams = Depends(),
    sorting: SortParams = Depends(),
    filters: AccountFilterParams = Depends(),
    db: AsyncSession = Depends(get_db)
) -> ListResponse[AccountResponse]:
    """Get list of trading accounts with pagination, sorting, and filtering."""
    try:
        account_service = AccountService(db)
        
        # Build filter dictionary
        filter_dict = {}
        if filters.broker:
            filter_dict['broker'] = filters.broker
        if filters.account_type:
            filter_dict['account_type'] = filters.account_type
        if filters.currency:
            filter_dict['currency'] = filters.currency
        if filters.is_active is not None:
            filter_dict['is_active'] = filters.is_active
        
        accounts, total = await account_service.get_accounts(
            skip=pagination.skip,
            limit=pagination.limit,
            filters=filter_dict,
            sort_by=sorting.sort_by,
            sort_order=sorting.sort_order
        )
        
        import time
        
        return ListResponse(
            success=True,
            data=accounts,
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            total_pages=max(1, (total + pagination.per_page - 1) // pagination.per_page),
            message="Accounts retrieved successfully",
            timestamp=time.time()
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/sync", response_model=DataResponse)
async def sync_tradingbot_account(
    account_data: dict,
    db: AsyncSession = Depends(get_db)
) -> DataResponse:
    """
    Sync account information from TradingBot.
    Accepts raw account data from MT5 TradingBot Expert Advisor.
    """
    try:
        import time
        
        # Extract account info from the nested structure
        account_info = account_data.get("account_info", {})
        
        # Log the account sync (in production, this would update the database)
        sync_result = {
            "account_login": account_info.get("login"),
            "server": account_info.get("server"),
            "balance": account_info.get("balance"),
            "equity": account_info.get("equity"),
            "margin": account_info.get("margin"),
            "free_margin": account_info.get("free_margin"),
            "currency": account_info.get("currency"),
            "leverage": account_info.get("leverage"),
            "magic_number": account_data.get("magic_number"),
            "positions_count": account_data.get("positions_count"),
            "orders_count": account_data.get("orders_count"),
            "synced_at": time.time()
        }
        
        return DataResponse(
            success=True,
            data=sync_result,
            message="Account information synchronized successfully",
            timestamp=time.time()
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Account sync error: {str(e)}"
        )


@router.get("/{account_id}", response_model=DataResponse[AccountResponse])
async def get_account(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountResponse]:
    """Get account information by ID."""
    try:
        account_service = AccountService(db)
        account = await account_service.get_account(account_id)
        
        return DataResponse(
            success=True,
            data=account,
            message="Account information retrieved successfully"
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.put("/{account_id}", response_model=DataResponse[AccountResponse])
async def update_account(
    account_id: UUID,
    account_data: AccountUpdate,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountResponse]:
    """Update account information."""
    try:
        account_service = AccountService(db)
        account = await account_service.update_account(account_id, account_data)
        await db.commit()
        
        return DataResponse(
            success=True,
            data=account,
            message="Account updated successfully"
        )
    except NotFoundError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DuplicateError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except DatabaseError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> None:
    """Delete an account."""
    try:
        account_service = AccountService(db)
        await account_service.delete_account(account_id)
        await db.commit()
    except NotFoundError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.put("/{account_id}/balance", response_model=DataResponse[AccountBalanceResponse])
async def update_account_balance(
    account_id: UUID,
    balance_data: AccountBalanceUpdate,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountBalanceResponse]:
    """Update account balance information."""
    try:
        account_service = AccountService(db)
        balance = await account_service.update_balance(account_id, balance_data)
        await db.commit()
        
        return DataResponse(
            success=True,
            data=balance,
            message="Account balance updated successfully"
        )
    except NotFoundError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/{account_id}/balance", response_model=DataResponse[AccountBalanceResponse])
async def get_account_balance(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountBalanceResponse]:
    """Get account balance information."""
    try:
        account_service = AccountService(db)
        balance = await account_service.get_balance(account_id)
        
        return DataResponse(
            success=True,
            data=balance,
            message="Account balance retrieved successfully"
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/{account_id}/summary", response_model=DataResponse[AccountSummaryResponse])
async def get_account_summary(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountSummaryResponse]:
    """Get comprehensive account summary including statistics."""
    try:
        account_service = AccountService(db)
        summary = await account_service.get_account_summary(account_id)
        
        return DataResponse(
            success=True,
            data=summary,
            message="Account summary retrieved successfully"
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/{account_id}/status", response_model=DataResponse[AccountStatusResponse])
async def get_account_status(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountStatusResponse]:
    """Get account connection and trading status."""
    try:
        account_service = AccountService(db)
        status_info = await account_service.get_account_status(account_id)
        
        return DataResponse(
            success=True,
            data=status_info,
            message="Account status retrieved successfully"
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.put("/{account_id}/activate", response_model=DataResponse[AccountResponse])
async def activate_account(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountResponse]:
    """Activate a trading account."""
    try:
        account_service = AccountService(db)
        account = await account_service.activate_account(account_id)
        await db.commit()
        
        return DataResponse(
            success=True,
            data=account,
            message="Account activated successfully"
        )
    except NotFoundError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.put("/{account_id}/deactivate", response_model=DataResponse[AccountResponse])
async def deactivate_account(
    account_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> DataResponse[AccountResponse]:
    """Deactivate a trading account."""
    try:
        account_service = AccountService(db)
        account = await account_service.deactivate_account(account_id)
        await db.commit()
        
        return DataResponse(
            success=True,
            data=account,
            message="Account deactivated successfully"
        )
    except NotFoundError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/{account_id}/trades", response_model=ListResponse[TradeResponse])
async def get_account_trades(
    account_id: UUID,
    pagination: PaginationParams = Depends(),
    sorting: SortParams = Depends(),
    db: AsyncSession = Depends(get_db)
) -> ListResponse[TradeResponse]:
    """Get trade history for specific account."""
    try:
        # First verify account exists
        account_service = AccountService(db)
        await account_service.get_account(account_id)
        
        # Get trades for this account
        trading_service = TradingService(db)
        trades, total = await trading_service.get_trades(
            skip=pagination.skip,
            limit=pagination.limit,
            filters={'account_id': account_id},
            sort_by=sorting.sort_by,
            sort_order=sorting.sort_order
        )
        
        return ListResponse(
            success=True,
            data=trades,
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            message="Account trades retrieved successfully"
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/{account_id}/positions", response_model=ListResponse[PositionResponse])
async def get_account_positions(
    account_id: UUID,
    pagination: PaginationParams = Depends(),
    sorting: SortParams = Depends(),
    db: AsyncSession = Depends(get_db)
) -> ListResponse[PositionResponse]:
    """Get positions for specific account."""
    try:
        # First verify account exists
        account_service = AccountService(db)
        await account_service.get_account(account_id)
        
        # Get positions for this account
        trading_service = TradingService(db)
        positions, total = await trading_service.get_positions(
            skip=pagination.skip,
            limit=pagination.limit,
            filters={'account_id': account_id},
            sort_by=sorting.sort_by,
            sort_order=sorting.sort_order
        )
        
        return ListResponse(
            success=True,
            data=positions,
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            message="Account positions retrieved successfully"
        )
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except DatabaseError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )
