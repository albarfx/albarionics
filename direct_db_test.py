#!/usr/bin/env python3
"""
Direct Database Test
Tests trade creation directly with SQLAlchemy to isolate the issue.
"""

import asyncio
import asyncpg
import json
from datetime import datetime
import uuid

async def test_direct_db_creation():
    """Test trade creation directly in the database."""
    
    print("🔧 DIRECT DATABASE TEST")
    print("=" * 50)
    
    try:
        # Connect directly to PostgreSQL
        conn = await asyncpg.connect(
            host="localhost",
            port=5432,
            user="trading",
            password="password",
            database="trading_dev"
        )
        
        print("✅ Connected to database")
        
        # Generate test data
        trade_id = f"TRADE_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        
        # Insert trade directly with SQL
        insert_query = """
        INSERT INTO trades (
            id, trade_id, account_id, symbol, order_type, volume, open_price, 
            status, opened_at, created_at, updated_at
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11
        ) RETURNING id, trade_id, account_id, symbol, status;
        """
        
        now = datetime.utcnow()
        trade_uuid = uuid.uuid4()
        
        result = await conn.fetchrow(
            insert_query,
            trade_uuid,           # id
            trade_id,             # trade_id
            "MT5_DEMO_12345",     # account_id
            "EURUSD",             # symbol
            "buy",                # order_type
            0.01,                 # volume
            1.0850,               # open_price
            "open",               # status
            now,                  # opened_at
            now,                  # created_at
            now                   # updated_at
        )
        
        print("✅ SUCCESS - Trade created directly in database!")
        print(f"Trade ID: {result['trade_id']}")
        print(f"Account: {result['account_id']}")
        print(f"Symbol: {result['symbol']}")
        print(f"Status: {result['status']}")
        
        # Clean up - delete the test trade
        await conn.execute("DELETE FROM trades WHERE id = $1", trade_uuid)
        print("🧹 Test trade cleaned up")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ ERROR - {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_direct_db_creation())
