#!/usr/bin/env python3
"""
Test the account sync endpoint specifically
"""
import requests
import json

def test_account_sync():
    url = "http://localhost:8000/api/v1/accounts/sync"
    
    account_data = {
        "timestamp": 1693737600,
        "account_info": {
            "login": 123456789,
            "server": "Demo-Server",
            "name": "Test Account",
            "company": "Test Broker",
            "currency": "USD",
            "balance": 10000.0,
            "equity": 10000.0,
            "margin": 0.0,
            "free_margin": 10000.0,
            "margin_level": 0.0,
            "leverage": 100
        },
        "magic_number": 12345,
        "positions_count": 0,
        "orders_count": 0
    }
    
    try:
        response = requests.post(url, json=account_data, timeout=10)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ Account sync working!")
        else:
            print("❌ Account sync failed")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_account_sync()
