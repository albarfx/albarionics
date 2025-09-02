"""
Trading service for the MT5 Trading System.
Contains business logic for trades, orders, and positions.
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, text
from datetime import datetime, timedelta
import logging
import uuid

from app.models.trading import Trade, Order, Position
from app.schemas.trading import (
    TradeCreate, TradeUpdate, TradeClose,
    OrderCreate, OrderUpdate,
    TradeFilterParams, OrderFilterParams, PositionFilterParams
)
from .base_service import BaseService, NotFoundError, DatabaseError

logger = logging.getLogger(__name__)


class TradingService:
    """Service class for trading operations."""

    def __init__(self):
        """Initialize trading service with model services."""
        self.trade_service = BaseService[Trade, TradeCreate, TradeUpdate](Trade)
        self.order_service = BaseService[Order, OrderCreate, OrderUpdate](Order)
        self.position_service = BaseService[Position, dict, dict](Position)

    # Trade Operations
    async def create_trade(
        self,
        session: AsyncSession,
        trade_data: TradeCreate
    ) -> Trade:
        """
        Create a new trade using direct SQL to avoid ORM issues.
        
        Args:
            session: Database session
            trade_data: Trade creation data
            
        Returns:
            Created trade instance
        """
        try:
            # Generate unique identifiers
            trade_uuid = uuid.uuid4()
            trade_id = f"TRADE_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
            now = datetime.utcnow()
            
            # Direct SQL insertion to bypass ORM relationship issues
            insert_query = text("""
                INSERT INTO trades (
                    id, trade_id, account_id, symbol, order_type, volume, open_price, 
                    status, opened_at, created_at, updated_at
                ) VALUES (
                    :id, :trade_id, :account_id, :symbol, :order_type, :volume, :open_price,
                    :status, :opened_at, :created_at, :updated_at
                ) RETURNING id, trade_id, account_id, symbol, order_type, volume, open_price, status, opened_at
            """)
            
            # Execute direct SQL insertion
            result = await session.execute(insert_query, {
                'id': trade_uuid,
                'trade_id': trade_id,
                'account_id': trade_data.account_id,
                'symbol': trade_data.symbol.upper(),
                'order_type': trade_data.order_type,
                'volume': float(trade_data.volume),
                'open_price': float(trade_data.open_price),
                'status': 'open',
                'opened_at': now,
                'created_at': now,
                'updated_at': now
            })
            
            # Get the inserted row
            row = result.fetchone()
            if not row:
                raise DatabaseError("Failed to create trade - no row returned")
            
            # Commit the transaction
            await session.commit()
            
            # Create Trade object from the result
            trade = Trade(
                id=row.id,
                trade_id=row.trade_id,
                account_id=row.account_id,
                symbol=row.symbol,
                order_type=row.order_type,
                volume=row.volume,
                open_price=row.open_price,
                status=row.status,
                opened_at=row.opened_at,
                created_at=now,
                updated_at=now
            )
            
            logger.info(f"Created trade {trade.trade_id} for account {trade.account_id} using direct SQL")
            return trade
            
        except Exception as e:
            logger.error(f"Error creating trade with direct SQL: {e}")
            await session.rollback()
            raise DatabaseError(f"Failed to create trade: {str(e)}")

    async def create_trade_orm(
        self,
        session: AsyncSession,
        trade_data: TradeCreate
    ) -> Trade:
        """
        Create a new trade using ORM (fallback method).
        
        Args:
            session: Database session
            trade_data: Trade creation data
            
        Returns:
            Created trade instance
        """
        try:
            # Generate unique trade ID
            trade_id = f"TRADE_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
            
            # Set additional fields
            additional_fields = {
                'trade_id': trade_id,
                'opened_at': datetime.utcnow(),
                'status': 'open'
            }
            
            trade = await self.trade_service.create(
                session=session,
                obj_in=trade_data,
                **additional_fields
            )
            
            logger.info(f"Created trade {trade.trade_id} for account {trade.account_id}")
            return trade
            
        except Exception as e:
            logger.error(f"Error creating trade: {e}")
            raise DatabaseError(f"Failed to create trade: {str(e)}")

    async def get_trade(
        self,
        session: AsyncSession,
        trade_id: uuid.UUID
    ) -> Optional[Trade]:
        """Get a trade by ID."""
        return await self.trade_service.get(session, trade_id)

    async def get_trade_by_trade_id(
        self,
        session: AsyncSession,
        trade_id: str
    ) -> Optional[Trade]:
        """Get a trade by external trade ID."""
        return await self.trade_service.get_by_field(
            session, 'trade_id', trade_id
        )

    async def get_trades(
        self,
        session: AsyncSession,
        filters: TradeFilterParams,
        skip: int = 0,
        limit: int = 100,
        order_by: str = 'created_at'
    ) -> tuple[List[Trade], int]:
        """
        Get trades with filtering and pagination.
        
        Returns:
            Tuple of (trades_list, total_count)
        """
        try:
            # Build filter dictionary
            filter_dict = {}
            
            if filters.account_id:
                filter_dict['account_id'] = filters.account_id
            if filters.symbol:
                filter_dict['symbol'] = filters.symbol.upper()
            if filters.status:
                filter_dict['status'] = filters.status
            if filters.order_type:
                filter_dict['order_type'] = filters.order_type

            # Get trades
            trades = await self.trade_service.get_multi(
                session=session,
                skip=skip,
                limit=limit,
                filters=filter_dict,
                order_by=order_by,
                order_desc=True
            )
            
            # Get total count
            total = await self.trade_service.count(session, filters=filter_dict)
            
            return trades, total
            
        except Exception as e:
            logger.error(f"Error getting trades: {e}")
            raise DatabaseError(f"Failed to get trades: {str(e)}")

    async def update_trade(
        self,
        session: AsyncSession,
        trade_id: uuid.UUID,
        trade_data: TradeUpdate
    ) -> Optional[Trade]:
        """Update a trade."""
        return await self.trade_service.update(session, trade_id, trade_data)

    async def close_trade(
        self,
        session: AsyncSession,
        trade_id: uuid.UUID,
        close_data: TradeClose
    ) -> Optional[Trade]:
        """
        Close a trade.
        
        Args:
            session: Database session
            trade_id: Trade UUID
            close_data: Trade closing data
            
        Returns:
            Updated trade instance
        """
        try:
            # Get existing trade
            trade = await self.get_trade(session, trade_id)
            if not trade:
                raise NotFoundError(f"Trade with ID {trade_id} not found")
            
            if trade.status != 'open':
                raise DatabaseError(f"Trade {trade.trade_id} is not open (status: {trade.status})")
            
            # Calculate profit (simplified calculation)
            volume = close_data.volume or trade.volume
            price_diff = close_data.close_price - trade.open_price
            
            if trade.order_type == 'sell':
                price_diff = -price_diff
            
            # Simplified profit calculation (would need proper pip value calculation in real system)
            profit = float(volume) * float(price_diff) * 100000  # Assuming 5-digit quotes
            
            # Update trade
            update_data = {
                'close_price': close_data.close_price,
                'profit': profit,
                'status': 'closed',
                'closed_at': datetime.utcnow()
            }
            
            # Update volume if partial close
            if close_data.volume and close_data.volume < trade.volume:
                update_data['volume'] = close_data.volume
            
            for field, value in update_data.items():
                setattr(trade, field, value)
            
            trade.updated_at = datetime.utcnow()
            await session.flush()
            await session.refresh(trade)
            
            logger.info(f"Closed trade {trade.trade_id} with profit {profit}")
            return trade
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error closing trade {trade_id}: {e}")
            raise DatabaseError(f"Failed to close trade: {str(e)}")

    # Order Operations
    async def create_order(
        self,
        session: AsyncSession,
        order_data: OrderCreate
    ) -> Order:
        """Create a new pending order."""
        try:
            # Generate unique order ID
            order_id = f"ORDER_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
            
            additional_fields = {
                'order_id': order_id,
                'status': 'pending'
            }
            
            order = await self.order_service.create(
                session=session,
                obj_in=order_data,
                **additional_fields
            )
            
            logger.info(f"Created order {order.order_id} for account {order.account_id}")
            return order
            
        except Exception as e:
            logger.error(f"Error creating order: {e}")
            raise DatabaseError(f"Failed to create order: {str(e)}")

    async def get_order(
        self,
        session: AsyncSession,
        order_id: uuid.UUID
    ) -> Optional[Order]:
        """Get an order by ID."""
        return await self.order_service.get(session, order_id)

    async def get_orders(
        self,
        session: AsyncSession,
        filters: OrderFilterParams,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Order], int]:
        """Get orders with filtering and pagination."""
        try:
            filter_dict = {}
            
            if filters.account_id:
                filter_dict['account_id'] = filters.account_id
            if filters.symbol:
                filter_dict['symbol'] = filters.symbol.upper()
            if filters.status:
                filter_dict['status'] = filters.status
            if filters.order_type:
                filter_dict['order_type'] = filters.order_type

            orders = await self.order_service.get_multi(
                session=session,
                skip=skip,
                limit=limit,
                filters=filter_dict,
                order_by='created_at',
                order_desc=True
            )
            
            total = await self.order_service.count(session, filters=filter_dict)
            
            return orders, total
            
        except Exception as e:
            logger.error(f"Error getting orders: {e}")
            raise DatabaseError(f"Failed to get orders: {str(e)}")

    async def update_order(
        self,
        session: AsyncSession,
        order_id: uuid.UUID,
        order_data: OrderUpdate
    ) -> Optional[Order]:
        """Update an order."""
        return await self.order_service.update(session, order_id, order_data)

    async def cancel_order(
        self,
        session: AsyncSession,
        order_id: uuid.UUID
    ) -> Optional[Order]:
        """Cancel a pending order."""
        try:
            order = await self.get_order(session, order_id)
            if not order:
                raise NotFoundError(f"Order with ID {order_id} not found")
            
            if order.status != 'pending':
                raise DatabaseError(f"Order {order.order_id} is not pending (status: {order.status})")
            
            order.status = 'cancelled'
            order.updated_at = datetime.utcnow()
            
            await session.flush()
            await session.refresh(order)
            
            logger.info(f"Cancelled order {order.order_id}")
            return order
            
        except NotFoundError:
            raise
        except Exception as e:
            logger.error(f"Error cancelling order {order_id}: {e}")
            raise DatabaseError(f"Failed to cancel order: {str(e)}")

    # Position Operations
    async def get_positions(
        self,
        session: AsyncSession,
        filters: PositionFilterParams,
        skip: int = 0,
        limit: int = 100
    ) -> tuple[List[Position], int]:
        """Get positions with filtering and pagination."""
        try:
            filter_dict = {}
            
            if filters.account_id:
                filter_dict['account_id'] = filters.account_id
            if filters.symbol:
                filter_dict['symbol'] = filters.symbol.upper()
            if filters.position_type:
                filter_dict['position_type'] = filters.position_type

            positions = await self.position_service.get_multi(
                session=session,
                skip=skip,
                limit=limit,
                filters=filter_dict,
                order_by='opened_at',
                order_desc=True
            )
            
            total = await self.position_service.count(session, filters=filter_dict)
            
            return positions, total
            
        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            raise DatabaseError(f"Failed to get positions: {str(e)}")

    async def get_position(
        self,
        session: AsyncSession,
        position_id: uuid.UUID
    ) -> Optional[Position]:
        """Get a position by ID."""
        return await self.position_service.get(session, position_id)

    # Trading Statistics
    async def get_account_trading_stats(
        self,
        session: AsyncSession,
        account_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get trading statistics for an account.
        
        Args:
            session: Database session
            account_id: Account ID
            start_date: Start date for statistics
            end_date: End date for statistics
            
        Returns:
            Dictionary with trading statistics
        """
        try:
            # Build base query
            query = select(Trade).where(Trade.account_id == account_id)
            
            # Add date filters
            if start_date:
                query = query.where(Trade.opened_at >= start_date)
            if end_date:
                query = query.where(Trade.opened_at <= end_date)
            
            # Get all trades
            result = await session.execute(query)
            trades = result.scalars().all()
            
            # Calculate statistics
            total_trades = len(trades)
            closed_trades = [t for t in trades if t.status == 'closed' and t.profit is not None]
            
            if not closed_trades:
                return {
                    'total_trades': total_trades,
                    'closed_trades': 0,
                    'winning_trades': 0,
                    'losing_trades': 0,
                    'total_profit': 0,
                    'win_rate': 0,
                    'average_profit': 0,
                    'average_loss': 0,
                    'profit_factor': 0
                }
            
            winning_trades = [t for t in closed_trades if t.profit > 0]
            losing_trades = [t for t in closed_trades if t.profit < 0]
            
            total_profit = sum(float(t.profit) for t in closed_trades)
            total_wins = sum(float(t.profit) for t in winning_trades)
            total_losses = abs(sum(float(t.profit) for t in losing_trades))
            
            win_rate = (len(winning_trades) / len(closed_trades)) * 100 if closed_trades else 0
            avg_profit = total_wins / len(winning_trades) if winning_trades else 0
            avg_loss = total_losses / len(losing_trades) if losing_trades else 0
            profit_factor = total_wins / total_losses if total_losses > 0 else 0
            
            return {
                'total_trades': total_trades,
                'closed_trades': len(closed_trades),
                'winning_trades': len(winning_trades),
                'losing_trades': len(losing_trades),
                'total_profit': total_profit,
                'win_rate': round(win_rate, 2),
                'average_profit': round(avg_profit, 2),
                'average_loss': round(avg_loss, 2),
                'profit_factor': round(profit_factor, 2)
            }
            
        except Exception as e:
            logger.error(f"Error getting trading stats for account {account_id}: {e}")
            raise DatabaseError(f"Failed to get trading statistics: {str(e)}")

    async def get_trading_status(
        self,
        session: AsyncSession,
        account_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get current trading status.
        
        Args:
            session: Database session
            account_id: Optional account ID filter
            
        Returns:
            Dictionary with trading status information
        """
        try:
            # Build queries
            trade_query = select(func.count(Trade.id)).where(Trade.status == 'open')
            order_query = select(func.count(Order.id)).where(Order.status == 'pending')
            position_query = select(func.count(Position.id))
            
            if account_id:
                trade_query = trade_query.where(Trade.account_id == account_id)
                order_query = order_query.where(Order.account_id == account_id)
                position_query = position_query.where(Position.account_id == account_id)
            
            # Execute queries
            active_trades_result = await session.execute(trade_query)
            active_orders_result = await session.execute(order_query)
            active_positions_result = await session.execute(position_query)
            
            active_trades = active_trades_result.scalar() or 0
            active_orders = active_orders_result.scalar() or 0
            active_positions = active_positions_result.scalar() or 0
            
            return {
                'trading_enabled': True,  # Would be determined by system configuration
                'market_status': 'open',  # Would be determined by market hours
                'mt5_connection': 'connected',  # Would be determined by MT5 connection status
                'active_trades': active_trades,
                'active_orders': active_orders,
                'active_positions': active_positions
            }
            
        except Exception as e:
            logger.error(f"Error getting trading status: {e}")
            raise DatabaseError(f"Failed to get trading status: {str(e)}")
