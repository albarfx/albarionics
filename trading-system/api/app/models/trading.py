"""
Trading models for the MT5 Trading System.
SQLAlchemy models for trades, orders, and positions.
"""

from sqlalchemy import Column, String, Numeric, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from datetime import datetime

from app.core.database import Base


class Account(Base):
    """Trading account model."""
    __tablename__ = "accounts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), unique=True, index=True, nullable=False)
    broker = Column(String(50), nullable=False)
    account_type = Column(String(20), nullable=False)  # demo, live
    balance = Column(Numeric(15, 2), nullable=False, default=0)
    equity = Column(Numeric(15, 2), nullable=False, default=0)
    margin = Column(Numeric(15, 2), nullable=False, default=0)
    free_margin = Column(Numeric(15, 2), nullable=False, default=0)
    margin_level = Column(Numeric(8, 2), nullable=False, default=0)
    currency = Column(String(3), nullable=False, default="USD")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    trades = relationship("Trade", back_populates="account")


class Trade(Base):
    """Trade execution model."""
    __tablename__ = "trades"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trade_id = Column(String(50), unique=True, index=True, nullable=False)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    symbol = Column(String(20), nullable=False, index=True)
    order_type = Column(String(20), nullable=False)  # buy, sell
    volume = Column(Numeric(10, 2), nullable=False)
    open_price = Column(Numeric(10, 5), nullable=False)
    close_price = Column(Numeric(10, 5), nullable=True)
    stop_loss = Column(Numeric(10, 5), nullable=True)
    take_profit = Column(Numeric(10, 5), nullable=True)
    commission = Column(Numeric(10, 2), default=0)
    swap = Column(Numeric(10, 2), default=0)
    profit = Column(Numeric(10, 2), nullable=True)
    status = Column(String(20), default="open")  # open, closed, cancelled
    opened_at = Column(DateTime(timezone=True), nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    trade_metadata = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="trades")


class Order(Base):
    """Pending order model."""
    __tablename__ = "orders"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(String(50), unique=True, index=True, nullable=False)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    symbol = Column(String(20), nullable=False, index=True)
    order_type = Column(String(20), nullable=False)  # buy_limit, sell_limit, buy_stop, sell_stop
    volume = Column(Numeric(10, 2), nullable=False)
    price = Column(Numeric(10, 5), nullable=False)
    stop_loss = Column(Numeric(10, 5), nullable=True)
    take_profit = Column(Numeric(10, 5), nullable=True)
    expiration = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(20), default="pending")  # pending, filled, cancelled, expired
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class Position(Base):
    """Open position model."""
    __tablename__ = "positions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    position_id = Column(String(50), unique=True, index=True, nullable=False)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    symbol = Column(String(20), nullable=False, index=True)
    position_type = Column(String(10), nullable=False)  # buy, sell
    volume = Column(Numeric(10, 2), nullable=False)
    open_price = Column(Numeric(10, 5), nullable=False)
    current_price = Column(Numeric(10, 5), nullable=True)
    stop_loss = Column(Numeric(10, 5), nullable=True)
    take_profit = Column(Numeric(10, 5), nullable=True)
    commission = Column(Numeric(10, 2), default=0)
    swap = Column(Numeric(10, 2), default=0)
    profit = Column(Numeric(10, 2), default=0)
    opened_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
