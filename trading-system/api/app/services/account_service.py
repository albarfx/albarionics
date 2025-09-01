"""
Account service for the MT5 Trading System.
Contains business logic for trading accounts and balance management.
"""

from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime
from decimal import Decimal
import logging
import uuid

from app.models.trading import Account
from app.schemas.accounts import (
    AccountCreate, AccountUpdate, AccountBalanceUpdate,
    AccountResponse, AccountBalanceResponse, AccountSummaryResponse,
    AccountStatusResponse
)
from .base_service import BaseService, NotFoundError, DatabaseError

logger = logging.getLogger(__name__)


class AccountService:
    """Service class for account operations."""

    def __init__(self, db: AsyncSession):
        """Initialize account service."""
        self.db = db
        self.base_service = BaseService[Account, AccountCreate, AccountUpdate](Account)

    async def create_account(self, account_data: AccountCreate) -> AccountResponse:
        """Create a new trading account."""
        try:
            # Set additional fields
            additional_fields = {
                'equity': account_data.balance,
                'margin': Decimal('0'),
                'free_margin': account_data.balance,
                'margin_level': Decimal('0'),
                'is_active': True
            }
            
            account = await self.base_service.create(
                session=self.db,
                obj_in=account_data,
                **additional_fields
            )
            
            logger.info(f"Created account {account.account_id} for broker {account.broker}")
            return AccountResponse.from_orm(account)
            
        except Exception as e:
            logger.error(f"Error creating account: {e}")
            raise DatabaseError(f"Failed to create account: {str(e)}")

    async def get_account(self, account_id: uuid.UUID) -> AccountResponse:
        """Get an account by UUID."""
        account = await self.base_service.get(self.db, account_id)
        if not account:
            raise NotFoundError(f"Account with ID {account_id} not found")
        return AccountResponse.from_orm(account)

    async def get_accounts(
        self,
        skip: int = 0,
        limit: int = 100,
        filters: Dict[str, Any] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ) -> Tuple[List[AccountResponse], int]:
        """Get accounts with filtering and pagination."""
        try:
            accounts = await self.base_service.get_multi(
                session=self.db,
                skip=skip,
                limit=limit,
                filters=filters or {},
                order_by=sort_by,
                order_desc=(sort_order.lower() == "desc")
            )
            
            total = await self.base_service.count(self.db, filters=filters or {})
            
            account_responses = [AccountResponse.from_orm(account) for account in accounts]
            return account_responses, total
            
        except Exception as e:
            logger.error(f"Error getting accounts: {e}")
            raise DatabaseError(f"Failed to get accounts: {str(e)}")

    async def update_account(
        self,
        account_id: uuid.UUID,
        account_data: AccountUpdate
    ) -> AccountResponse:
        """Update an account."""
        account = await self.base_service.update(self.db, account_id, account_data)
        if not account:
            raise NotFoundError(f"Account with ID {account_id} not found")
        return AccountResponse.from_orm(account)

    async def delete_account(self, account_id: uuid.UUID) -> None:
        """Delete an account (soft delete by deactivating)."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            # Soft delete by deactivating
            account.is_active = False
            account.updated_at = datetime.utcnow()
            
            await self.db.flush()
            await self.db.refresh(account)
            
            logger.info(f"Deactivated account {account.account_id}")
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error deleting account {account_id}: {e}")
            raise DatabaseError(f"Failed to delete account: {str(e)}")

    async def update_balance(
        self,
        account_id: uuid.UUID,
        balance_data: AccountBalanceUpdate
    ) -> AccountBalanceResponse:
        """Update account balance information."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            # Update balance fields
            account.balance = balance_data.balance
            account.equity = balance_data.equity
            account.margin = balance_data.margin
            account.free_margin = balance_data.free_margin
            account.margin_level = balance_data.margin_level
            account.updated_at = datetime.utcnow()
            
            await self.db.flush()
            await self.db.refresh(account)
            
            logger.info(f"Updated balance for account {account_id}: balance={balance_data.balance}")
            
            return AccountBalanceResponse(
                account_id=str(account.id),
                balance=account.balance,
                equity=account.equity,
                margin=account.margin,
                free_margin=account.free_margin,
                margin_level=account.margin_level,
                currency=account.currency
            )
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error updating account balance for {account_id}: {e}")
            raise DatabaseError(f"Failed to update account balance: {str(e)}")

    async def get_balance(self, account_id: uuid.UUID) -> AccountBalanceResponse:
        """Get account balance information."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            return AccountBalanceResponse(
                account_id=str(account.id),
                balance=account.balance,
                equity=account.equity,
                margin=account.margin,
                free_margin=account.free_margin,
                margin_level=account.margin_level,
                currency=account.currency
            )
            
        except Exception as e:
            logger.error(f"Error getting account balance for {account_id}: {e}")
            raise DatabaseError(f"Failed to get account balance: {str(e)}")

    async def get_account_summary(self, account_id: uuid.UUID) -> AccountSummaryResponse:
        """Get comprehensive account summary including statistics."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            # Mock summary data (would be calculated from actual trades)
            return AccountSummaryResponse(
                account_id=str(account.id),
                broker=account.broker,
                account_type=account.account_type,
                currency=account.currency,
                balance=account.balance,
                equity=account.equity,
                margin=account.margin,
                free_margin=account.free_margin,
                margin_level=account.margin_level,
                is_active=account.is_active,
                total_trades=0,
                active_trades=0,
                active_orders=0,
                daily_pnl=Decimal('0'),
                total_pnl=Decimal('0'),
                win_rate=0.0,
                created_at=account.created_at,
                updated_at=account.updated_at
            )
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error getting account summary for {account_id}: {e}")
            raise DatabaseError(f"Failed to get account summary: {str(e)}")

    async def get_account_status(self, account_id: uuid.UUID) -> AccountStatusResponse:
        """Get account connection and trading status."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            # Mock status data (would be determined by actual MT5 connection)
            return AccountStatusResponse(
                account_id=str(account.id),
                is_active=account.is_active,
                is_connected=account.is_active,
                trading_enabled=account.is_active,
                connection_status="connected" if account.is_active else "disconnected",
                last_ping=datetime.utcnow() if account.is_active else None,
                ping_latency_ms=25.5 if account.is_active else None,
                server_info=f"{account.broker}-{account.account_type.title()}",
                last_activity=None,
                error_message=None if account.is_active else "Account inactive"
            )
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error getting account status for {account_id}: {e}")
            raise DatabaseError(f"Failed to get account status: {str(e)}")

    async def activate_account(self, account_id: uuid.UUID) -> AccountResponse:
        """Activate a trading account."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            account.is_active = True
            account.updated_at = datetime.utcnow()
            
            await self.db.flush()
            await self.db.refresh(account)
            
            logger.info(f"Activated account {account.account_id}")
            return AccountResponse.from_orm(account)
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error activating account {account_id}: {e}")
            raise DatabaseError(f"Failed to activate account: {str(e)}")

    async def deactivate_account(self, account_id: uuid.UUID) -> AccountResponse:
        """Deactivate a trading account."""
        try:
            account = await self.base_service.get(self.db, account_id)
            if not account:
                raise NotFoundError(f"Account with ID {account_id} not found")
            
            account.is_active = False
            account.updated_at = datetime.utcnow()
            
            await self.db.flush()
            await self.db.refresh(account)
            
            logger.info(f"Deactivated account {account.account_id}")
            return AccountResponse.from_orm(account)
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error deactivating account {account_id}: {e}")
            raise DatabaseError(f"Failed to deactivate account: {str(e)}")
