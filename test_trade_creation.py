#!/usr/bin/env python3
"""
Test script for MT5 integration - Trade creation endpoint testing.
This script tests the core trade execution functionality.
"""

import requests
import json
import time
from datetime import datetime

def test_trade_creation():
    """Test trade creation endpoint."""
    base_url = "http://127.0.0.1:8000"
    
    # Test data for trade creation
    trade_data = {
        "account_id": "MT5_DEMO_12345",
        "symbol": "EURUSD",
        "order_type": "buy",
        "volume": "0.10",
        "open_price": "1.0850",
        "stop_loss": "1.0800",
        "take_profit": "1.0900"
    }
    
    print("=" * 60)
    print("MT5 INTEGRATION TEST - TRADE CREATION")
    print("=" * 60)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"Testing endpoint: {base_url}/api/v1/trading/trades")
    print(f"Test data: {json.dumps(trade_data, indent=2)}")
    print()
    
    try:
        # Test trade creation
        print("Testing POST /api/v1/trading/trades...")
        start_time = time.time()
        
        response = requests.post(
            f"{base_url}/api/v1/trading/trades",
            json=trade_data,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        response_time = (time.time() - start_time) * 1000  # Convert to ms
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Time: {response_time:.2f}ms")
        print(f"Response Headers: {dict(response.headers)}")
        print()
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SUCCESS - Trade creation successful!")
            print(f"Response: {json.dumps(result, indent=2, default=str)}")
            
            # Extract trade ID for further testing
            if result.get('success') and result.get('data'):
                trade_id = result['data'].get('id')
                print(f"Created Trade ID: {trade_id}")
                return trade_id
                
        else:
            print("❌ FAILED - Trade creation failed!")
            print(f"Status Code: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error Response: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Raw Response: {response.text}")
                
    except requests.exceptions.RequestException as e:
        print(f"❌ REQUEST ERROR: {e}")
    except Exception as e:
        print(f"❌ UNEXPECTED ERROR: {e}")
    
    return None

def test_order_creation():
    """Test order creation endpoint."""
    base_url = "http://127.0.0.1:8000"
    
    # Test data for order creation
    order_data = {
        "account_id": "MT5_DEMO_12345",
        "symbol": "GBPUSD",
        "order_type": "buy_limit",
        "volume": "0.20",
        "price": "1.2500",
        "stop_loss": "1.2450",
        "take_profit": "1.2600"
    }
    
    print("\n" + "=" * 60)
    print("MT5 INTEGRATION TEST - ORDER CREATION")
    print("=" * 60)
    print(f"Testing endpoint: {base_url}/api/v1/trading/orders")
    print(f"Test data: {json.dumps(order_data, indent=2)}")
    print()
    
    try:
        print("Testing POST /api/v1/trading/orders...")
        start_time = time.time()
        
        response = requests.post(
            f"{base_url}/api/v1/trading/orders",
            json=order_data,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        response_time = (time.time() - start_time) * 1000
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Time: {response_time:.2f}ms")
        print()
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SUCCESS - Order creation successful!")
            print(f"Response: {json.dumps(result, indent=2, default=str)}")
            
            if result.get('success') and result.get('data'):
                order_id = result['data'].get('id')
                print(f"Created Order ID: {order_id}")
                return order_id
                
        else:
            print("❌ FAILED - Order creation failed!")
            print(f"Status Code: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error Response: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Raw Response: {response.text}")
                
    except requests.exceptions.RequestException as e:
        print(f"❌ REQUEST ERROR: {e}")
    except Exception as e:
        print(f"❌ UNEXPECTED ERROR: {e}")
    
    return None

def test_trading_status():
    """Test trading status endpoint."""
    base_url = "http://127.0.0.1:8000"
    
    print("\n" + "=" * 60)
    print("MT5 INTEGRATION TEST - TRADING STATUS")
    print("=" * 60)
    
    try:
        print("Testing GET /api/v1/trading/status...")
        start_time = time.time()
        
        response = requests.get(
            f"{base_url}/api/v1/trading/status",
            timeout=10
        )
        
        response_time = (time.time() - start_time) * 1000
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Time: {response_time:.2f}ms")
        print()
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SUCCESS - Trading status retrieved!")
            print(f"Response: {json.dumps(result, indent=2, default=str)}")
        else:
            print("❌ FAILED - Trading status failed!")
            print(f"Status Code: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error Response: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Raw Response: {response.text}")
                
    except requests.exceptions.RequestException as e:
        print(f"❌ REQUEST ERROR: {e}")
    except Exception as e:
        print(f"❌ UNEXPECTED ERROR: {e}")

if __name__ == "__main__":
    print("Starting MT5 Integration Testing...")
    print(f"Test started at: {datetime.now().isoformat()}")
    
    # Test trade creation (core functionality)
    trade_id = test_trade_creation()
    
    # Test order creation
    order_id = test_order_creation()
    
    # Test trading status
    test_trading_status()
    
    print("\n" + "=" * 60)
    print("MT5 INTEGRATION TEST SUMMARY")
    print("=" * 60)
    print(f"Trade Creation: {'✅ SUCCESS' if trade_id else '❌ FAILED'}")
    print(f"Order Creation: {'✅ SUCCESS' if order_id else '❌ FAILED'}")
    print(f"Test completed at: {datetime.now().isoformat()}")
    print("=" * 60)
