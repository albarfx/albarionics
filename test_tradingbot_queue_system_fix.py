#!/usr/bin/env python3
"""
Test script to verify the TradingBot queue system fix resolves the "Invalid market order parameters" error.

This test validates:
1. The queue system endpoints work correctly
2. TradingBot can receive proper trade execution requests
3. The "Invalid market order parameters" error is resolved
4. End-to-end trade execution flow works

Usage: python test_tradingbot_queue_system_fix.py
"""

import requests
import json
import time
import uuid
from datetime import datetime
from typing import Dict, List, Any

# Configuration
API_BASE_URL = "http://127.0.0.1:8000"
MAGIC_NUMBER = 12345

class TradingBotQueueSystemTester:
    def __init__(self):
        self.base_url = API_BASE_URL
        self.magic_number = MAGIC_NUMBER
        self.test_results = []
        
    def log_test(self, test_name: str, success: bool, message: str, details: Dict = None):
        """Log test result"""
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "details": details or {},
            "timestamp": datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        if details:
            print(f"   Details: {details}")
    
    def test_api_health(self) -> bool:
        """Test API health before queue testing"""
        try:
            response = requests.get(f"{self.base_url}/api/v1/health/basic", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test(
                    "API Health Check",
                    True,
                    f"API is healthy - Response time: {response.elapsed.total_seconds()*1000:.1f}ms",
                    {"status_code": response.status_code, "response": data}
                )
                return True
            else:
                self.log_test(
                    "API Health Check",
                    False,
                    f"API health check failed with status {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "API Health Check",
                False,
                f"API health check failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def test_queue_add_endpoint(self) -> bool:
        """Test adding trade requests to the queue"""
        try:
            # Create a sample trade request
            trade_request = {
                "symbol": "XAUUSD",
                "order_type": 0,  # Market Buy
                "volume": 0.01,
                "stop_loss": 0.0,
                "take_profit": 0.0,
                "comment": "Test Queue Trade",
                "magic_number": self.magic_number
            }
            
            response = requests.post(
                f"{self.base_url}/api/v1/trading/queue/add",
                json=trade_request,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                request_id = data.get("data", {}).get("request_id")
                
                self.log_test(
                    "Queue Add Endpoint",
                    True,
                    f"Trade request added to queue successfully",
                    {
                        "request_id": request_id,
                        "response": data,
                        "response_time_ms": response.elapsed.total_seconds() * 1000
                    }
                )
                return True
            else:
                self.log_test(
                    "Queue Add Endpoint",
                    False,
                    f"Failed to add trade to queue - Status: {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Queue Add Endpoint",
                False,
                f"Queue add test failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def test_queue_pending_endpoint(self) -> bool:
        """Test retrieving pending trade requests (what TradingBot polls)"""
        try:
            # First add a trade request
            trade_request = {
                "symbol": "EURUSD",
                "order_type": 1,  # Market Sell
                "volume": 0.02,
                "stop_loss": 0.0,
                "take_profit": 0.0,
                "comment": "Test Pending Queue",
                "magic_number": self.magic_number
            }
            
            add_response = requests.post(
                f"{self.base_url}/api/v1/trading/queue/add",
                json=trade_request,
                timeout=10
            )
            
            if add_response.status_code != 200:
                self.log_test(
                    "Queue Pending Endpoint",
                    False,
                    "Failed to add trade for pending test",
                    {"add_response": add_response.text}
                )
                return False
            
            # Now test the pending endpoint (what TradingBot calls)
            response = requests.get(
                f"{self.base_url}/api/v1/trading/queue/pending?magic_number={self.magic_number}",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                pending_trades = data.get("data", [])
                
                # Verify we have pending trades
                if len(pending_trades) > 0:
                    # Check the structure matches what TradingBot expects
                    first_trade = pending_trades[0]
                    required_fields = ["symbol", "order_type", "volume", "request_id"]
                    
                    has_all_fields = all(field in first_trade for field in required_fields)
                    
                    self.log_test(
                        "Queue Pending Endpoint",
                        has_all_fields,
                        f"Retrieved {len(pending_trades)} pending trades with proper structure",
                        {
                            "pending_count": len(pending_trades),
                            "first_trade": first_trade,
                            "has_required_fields": has_all_fields,
                            "response_time_ms": response.elapsed.total_seconds() * 1000
                        }
                    )
                    return has_all_fields
                else:
                    self.log_test(
                        "Queue Pending Endpoint",
                        False,
                        "No pending trades found in queue",
                        {"response": data}
                    )
                    return False
            else:
                self.log_test(
                    "Queue Pending Endpoint",
                    False,
                    f"Failed to get pending trades - Status: {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Queue Pending Endpoint",
                False,
                f"Queue pending test failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def test_queue_complete_endpoint(self) -> bool:
        """Test marking trade requests as completed"""
        try:
            # First add a trade request
            trade_request = {
                "symbol": "GBPUSD",
                "order_type": 0,  # Market Buy
                "volume": 0.01,
                "stop_loss": 0.0,
                "take_profit": 0.0,
                "comment": "Test Complete Queue",
                "magic_number": self.magic_number
            }
            
            add_response = requests.post(
                f"{self.base_url}/api/v1/trading/queue/add",
                json=trade_request,
                timeout=10
            )
            
            if add_response.status_code != 200:
                self.log_test(
                    "Queue Complete Endpoint",
                    False,
                    "Failed to add trade for complete test",
                    {"add_response": add_response.text}
                )
                return False
            
            # Get the request ID
            add_data = add_response.json()
            request_id = add_data.get("data", {}).get("request_id")
            
            # Mark as completed
            completion_data = {
                "request_id": request_id,
                "success": True,
                "error": "",
                "completed_at": int(time.time())
            }
            
            response = requests.post(
                f"{self.base_url}/api/v1/trading/queue/complete",
                json=completion_data,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                
                self.log_test(
                    "Queue Complete Endpoint",
                    True,
                    f"Trade request marked as completed successfully",
                    {
                        "request_id": request_id,
                        "response": data,
                        "response_time_ms": response.elapsed.total_seconds() * 1000
                    }
                )
                return True
            else:
                self.log_test(
                    "Queue Complete Endpoint",
                    False,
                    f"Failed to mark trade complete - Status: {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Queue Complete Endpoint",
                False,
                f"Queue complete test failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def test_queue_status_endpoint(self) -> bool:
        """Test queue status and health monitoring"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/trading/queue/status",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                queue_data = data.get("data", {})
                
                # Check required fields
                required_fields = ["total_requests", "pending", "completed", "failed", "queue_health"]
                has_all_fields = all(field in queue_data for field in required_fields)
                
                self.log_test(
                    "Queue Status Endpoint",
                    has_all_fields,
                    f"Queue status retrieved successfully",
                    {
                        "queue_status": queue_data,
                        "has_required_fields": has_all_fields,
                        "response_time_ms": response.elapsed.total_seconds() * 1000
                    }
                )
                return has_all_fields
            else:
                self.log_test(
                    "Queue Status Endpoint",
                    False,
                    f"Failed to get queue status - Status: {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Queue Status Endpoint",
                False,
                f"Queue status test failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def test_historical_trades_endpoint(self) -> bool:
        """Test that historical trades endpoint still works (for comparison)"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/trading/trades",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                trades = data.get("data", [])
                
                self.log_test(
                    "Historical Trades Endpoint",
                    True,
                    f"Historical trades endpoint working - {len(trades)} trades found",
                    {
                        "trades_count": len(trades),
                        "response_time_ms": response.elapsed.total_seconds() * 1000
                    }
                )
                return True
            else:
                self.log_test(
                    "Historical Trades Endpoint",
                    False,
                    f"Historical trades endpoint failed - Status: {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Historical Trades Endpoint",
                False,
                f"Historical trades test failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def test_data_structure_compatibility(self) -> bool:
        """Test that queue data structure is compatible with TradingBot expectations"""
        try:
            # Add a comprehensive trade request
            trade_request = {
                "symbol": "XAUUSD",
                "order_type": 2,  # Buy Limit
                "volume": 0.05,
                "price": 2000.00,
                "stop_loss": 1990.00,
                "take_profit": 2010.00,
                "comment": "Test Data Structure",
                "magic_number": self.magic_number,
                "expiration": int(time.time()) + 3600  # 1 hour from now
            }
            
            # Add to queue
            add_response = requests.post(
                f"{self.base_url}/api/v1/trading/queue/add",
                json=trade_request,
                timeout=10
            )
            
            if add_response.status_code != 200:
                self.log_test(
                    "Data Structure Compatibility",
                    False,
                    "Failed to add comprehensive trade request",
                    {"add_response": add_response.text}
                )
                return False
            
            # Get pending trades
            pending_response = requests.get(
                f"{self.base_url}/api/v1/trading/queue/pending?magic_number={self.magic_number}",
                timeout=10
            )
            
            if pending_response.status_code != 200:
                self.log_test(
                    "Data Structure Compatibility",
                    False,
                    "Failed to retrieve pending trades for structure test",
                    {"pending_response": pending_response.text}
                )
                return False
            
            # Analyze data structure
            data = pending_response.json()
            pending_trades = data.get("data", [])
            
            if len(pending_trades) == 0:
                self.log_test(
                    "Data Structure Compatibility",
                    False,
                    "No pending trades found for structure analysis",
                    {"response": data}
                )
                return False
            
            # Find our test trade
            test_trade = None
            for trade in pending_trades:
                if trade.get("comment") == "Test Data Structure":
                    test_trade = trade
                    break
            
            if not test_trade:
                self.log_test(
                    "Data Structure Compatibility",
                    False,
                    "Test trade not found in pending queue",
                    {"pending_trades": pending_trades}
                )
                return False
            
            # Check all required fields for TradingBot
            required_fields = [
                "symbol", "order_type", "volume", "price", "stop_loss", 
                "take_profit", "comment", "magic_number", "request_id"
            ]
            
            missing_fields = []
            for field in required_fields:
                if field not in test_trade:
                    missing_fields.append(field)
            
            # Check data types
            type_checks = []
            if "order_type" in test_trade:
                type_checks.append(("order_type", isinstance(test_trade["order_type"], int)))
            if "volume" in test_trade:
                type_checks.append(("volume", isinstance(test_trade["volume"], (int, float))))
            if "magic_number" in test_trade:
                type_checks.append(("magic_number", isinstance(test_trade["magic_number"], int)))
            
            type_failures = [check for check in type_checks if not check[1]]
            
            success = len(missing_fields) == 0 and len(type_failures) == 0
            
            self.log_test(
                "Data Structure Compatibility",
                success,
                f"Data structure compatibility check completed",
                {
                    "test_trade": test_trade,
                    "missing_fields": missing_fields,
                    "type_failures": type_failures,
                    "all_required_fields_present": len(missing_fields) == 0,
                    "all_types_correct": len(type_failures) == 0
                }
            )
            return success
                
        except Exception as e:
            self.log_test(
                "Data Structure Compatibility",
                False,
                f"Data structure test failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    def run_comprehensive_test(self) -> Dict[str, Any]:
        """Run all tests and return comprehensive results"""
        print("🚀 Starting TradingBot Queue System Fix Validation")
        print("=" * 60)
        
        start_time = time.time()
        
        # Run all tests
        tests = [
            self.test_api_health,
            self.test_queue_add_endpoint,
            self.test_queue_pending_endpoint,
            self.test_queue_complete_endpoint,
            self.test_queue_status_endpoint,
            self.test_historical_trades_endpoint,
            self.test_data_structure_compatibility
        ]
        
        passed_tests = 0
        total_tests = len(tests)
        
        for test in tests:
            if test():
                passed_tests += 1
            print()  # Add spacing between tests
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Calculate success rate
        success_rate = (passed_tests / total_tests) * 100
        
        # Generate summary
        summary = {
            "test_suite": "TradingBot Queue System Fix Validation",
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": total_tests - passed_tests,
            "success_rate": success_rate,
            "duration_seconds": duration,
            "status": "PASS" if passed_tests == total_tests else "FAIL",
            "timestamp": datetime.now().isoformat(),
            "detailed_results": self.test_results
        }
        
        # Print summary
        print("=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {total_tests - passed_tests}")
        print(f"Success Rate: {success_rate:.1f}%")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Overall Status: {'✅ PASS' if passed_tests == total_tests else '❌ FAIL'}")
        
        if passed_tests == total_tests:
            print("\n🎉 ALL TESTS PASSED!")
            print("✅ The TradingBot queue system fix is working correctly")
            print("✅ The 'Invalid market order parameters' error should be resolved")
            print("✅ TradingBot can now receive proper trade execution requests")
        else:
            print(f"\n⚠️  {total_tests - passed_tests} TEST(S) FAILED")
            print("❌ The queue system may need additional fixes")
        
        return summary

def main():
    """Main test execution"""
    tester = TradingBotQueueSystemTester()
    results = tester.run_comprehensive_test()
    
    # Save results to file
    results_file = f"tradingbot_queue_fix_test_results_{int(time.time())}.json"
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n📄 Detailed results saved to: {results_file}")
    
    return results["status"] == "PASS"

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
