#!/usr/bin/env python3
"""
Simple Trade Creation Test
Tests trade creation without relationship loading to isolate the issue.
"""

import asyncio
import requests
import json
import time

async def test_simple_trade_creation():
    """Test trade creation with minimal data."""
    
    print("🧪 SIMPLE TRADE CREATION TEST")
    print("=" * 50)
    
    base_url = "http://127.0.0.1:8000"
    
    # Test data - minimal required fields only
    trade_data = {
        "account_id": "MT5_DEMO_12345",
        "symbol": "EURUSD",
        "order_type": "buy",
        "volume": "0.01",  # Very small volume
        "open_price": "1.0850"
        # Removed optional fields that might cause issues
    }
    
    print(f"Testing endpoint: {base_url}/api/v1/trading/trades")
    print(f"Test data: {json.dumps(trade_data, indent=2)}")
    print()
    
    try:
        print("Sending POST request...")
        start_time = time.time()
        
        response = requests.post(
            f"{base_url}/api/v1/trading/trades",
            json=trade_data,
            timeout=5  # Shorter timeout to fail faster
        )
        
        end_time = time.time()
        response_time = (end_time - start_time) * 1000
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Time: {response_time:.2f}ms")
        
        if response.status_code == 200:
            print("✅ SUCCESS - Trade created!")
            response_data = response.json()
            print(f"Response: {json.dumps(response_data, indent=2)}")
        else:
            print("❌ FAILED - Trade creation failed!")
            print(f"Error Response: {response.text}")
            
    except requests.exceptions.Timeout:
        print("❌ TIMEOUT - Request timed out after 5 seconds")
    except requests.exceptions.ConnectionError:
        print("❌ CONNECTION ERROR - Could not connect to API")
    except Exception as e:
        print(f"❌ ERROR - {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_simple_trade_creation())
