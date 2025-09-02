import requests
import json
import time

# Test the current API endpoint that TradingBot is calling
def test_current_endpoint():
    """Test what the TradingBot currently receives from GET /api/v1/trading/trades"""
    
    print("🔍 Testing current TradingBot API call...")
    print("=" * 60)
    
    try:
        # This is what the TradingBot is currently calling
        response = requests.get("http://localhost:8000/api/v1/trading/trades")
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        print(f"Response Length: {len(response.text)}")
        
        if response.status_code == 200:
            try:
                data = response.json()
                print(f"JSON Data: {json.dumps(data, indent=2)}")
                
                # Check if this contains trade execution parameters
                if isinstance(data, dict) and 'data' in data:
                    trades = data.get('data', [])
                    print(f"Number of trades returned: {len(trades)}")
                    
                    if len(trades) > 0:
                        print("Sample trade data:")
                        print(json.dumps(trades[0], indent=2))
                    else:
                        print("❌ No trade data - this is why TradingBot gets 'Invalid market order parameters'")
                        print("   TradingBot expects trade execution requests, but gets empty trade list")
                
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error: {e}")
                
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")

def test_trade_creation():
    """Test creating a trade that TradingBot should be able to process"""
    
    print("\n🔧 Testing trade creation...")
    print("=" * 60)
    
    # Sample trade data for XAUUSD (Gold)
    trade_data = {
        "account_id": "MT5_DEMO_12345",
        "symbol": "XAUUSD",
        "order_type": "buy",
        "volume": "0.01",  # Small volume for Gold
        "open_price": "2650.50"  # Approximate Gold price
    }
    
    try:
        response = requests.post(
            "http://localhost:8000/api/v1/trading/trades",
            json=trade_data,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ Trade created successfully")
            return response.json()
        else:
            print(f"❌ Trade creation failed: {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
    
    return None

def analyze_issue():
    """Analyze the root cause of the TradingBot issue"""
    
    print("\n📊 Issue Analysis")
    print("=" * 60)
    
    print("🔍 Root Cause Analysis:")
    print("1. TradingBot calls ProcessApiRequests() every tick")
    print("2. ProcessApiRequests() makes GET /api/v1/trading/trades")
    print("3. This endpoint returns existing trades from database (empty list)")
    print("4. TradingBot tries to parse empty response as trade execution request")
    print("5. JSON parsing fails -> 'Invalid market order parameters' error")
    print()
    
    print("💡 The Problem:")
    print("- TradingBot expects: Trade execution requests to process")
    print("- API returns: Historical trade records from database")
    print("- Mismatch causes: JSON parsing failure and error message")
    print()
    
    print("🔧 Solution Options:")
    print("1. Create a separate endpoint for pending trade requests")
    print("2. Modify TradingBot to use a different communication method")
    print("3. Add a queue system for trade execution requests")
    print("4. Use WebSocket for real-time trade request communication")

if __name__ == "__main__":
    print("🚀 TradingBot Issue Diagnostic Test")
    print("=" * 60)
    print("Testing the 'Invalid market order parameters' error")
    print()
    
    # Test what TradingBot currently receives
    test_current_endpoint()
    
    # Test trade creation
    test_trade_creation()
    
    # Analyze the issue
    analyze_issue()
    
    print("\n✅ Diagnostic complete!")
    print("The issue is clear: TradingBot expects trade execution requests")
    print("but the API endpoint returns historical trade data instead.")
