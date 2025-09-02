#!/usr/bin/env python3
"""
Test script for the new execution-results endpoint
"""
import requests
import json

def test_execution_results_endpoint():
    """Test the new execution-results endpoint"""
    
    # API endpoint
    url = "http://localhost:8000/api/v1/trading/execution-results"
    
    # Test data - simulating TradingBot execution result
    test_data = {
        "success": True,
        "ticket": 12345,
        "price": 1.2345,
        "volume": 0.1,
        "error": "",
        "retcode": 10009,
        "timestamp": 1693737600,
        "magic_number": 12345
    }
    
    print("🧪 Testing execution-results endpoint...")
    print(f"URL: {url}")
    print(f"Data: {json.dumps(test_data, indent=2)}")
    
    try:
        # Send POST request
        response = requests.post(url, json=test_data, timeout=10)
        
        print(f"\n📊 Response Status: {response.status_code}")
        print(f"📊 Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            print("✅ SUCCESS: Execution results endpoint working!")
            try:
                response_data = response.json()
                print(f"📋 Response Data: {json.dumps(response_data, indent=2)}")
            except:
                print(f"📋 Response Text: {response.text}")
        else:
            print(f"❌ FAILED: Status {response.status_code}")
            print(f"📋 Response: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ CONNECTION ERROR: {e}")
        return False
    
    # Test error case
    print("\n🧪 Testing error case...")
    error_data = {
        "success": False,
        "ticket": 0,
        "price": 0,
        "volume": 0,
        "error": "Invalid market order parameters",
        "retcode": 0,
        "timestamp": 1693737600,
        "magic_number": 12345
    }
    
    try:
        response = requests.post(url, json=error_data, timeout=10)
        print(f"📊 Error Case Status: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ SUCCESS: Error case handled correctly!")
            try:
                response_data = response.json()
                print(f"📋 Error Response: {json.dumps(response_data, indent=2)}")
            except:
                print(f"📋 Error Response Text: {response.text}")
        else:
            print(f"❌ FAILED: Error case status {response.status_code}")
            print(f"📋 Error Response: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ ERROR CASE CONNECTION ERROR: {e}")
    
    return True

if __name__ == "__main__":
    print("🚀 TradingBot Execution Results Endpoint Test")
    print("=" * 50)
    test_execution_results_endpoint()
    print("\n✨ Test completed!")
