#!/usr/bin/env python3
"""
Database initialization script for the MT5 Trading System.
Creates all tables defined in SQLAlchemy models.
"""

import sys
import os
import asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Add the parent directory to the path so we can import from app
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import Base, get_database_url
from app.models import trading, risk, auth, market_data, performance, notifications, advanced_risk, dynamic_position_sizing, execution_quality, market_session


def create_tables():
    """Create all database tables."""
    try:
        # Get database URL
        database_url = get_database_url()
        print(f"Connecting to database: {database_url.split('@')[1] if '@' in database_url else database_url}")
        
        # Create engine
        engine = create_engine(database_url)
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version()"))
            version = result.fetchone()[0]
            print(f"Connected to PostgreSQL: {version}")
        
        # Create all tables
        print("Creating database tables...")
        Base.metadata.create_all(bind=engine)
        print("✓ All tables created successfully!")
        
        # Create a test session to verify everything works
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        session = SessionLocal()
        
        # Test basic query
        result = session.execute(text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'"))
        table_count = result.fetchone()[0]
        print(f"✓ Database initialized with {table_count} tables")
        
        session.close()
        return True
        
    except Exception as e:
        print(f"✗ Database initialization failed: {str(e)}")
        return False


if __name__ == "__main__":
    print("MT5 Trading System - Database Initialization")
    print("=" * 50)
    
    success = create_tables()
    
    if success:
        print("\n✓ Database initialization completed successfully!")
        sys.exit(0)
    else:
        print("\n✗ Database initialization failed!")
        sys.exit(1)
