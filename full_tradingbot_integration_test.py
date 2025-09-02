#!/usr/bin/env python3
"""
Full TradingBot Integration Test
Simulates complete MT5 TradingBot ↔ API communication flow
"""
import requests
import json
import time
import random
from datetime import datetime
from typing import Dict, List, Any

class TradingBotIntegrationTest:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.magic_number = 12345
        self.test_results = []
        self.session = requests.Session()
        
    def log_test(self, test_name: str, success: bool, details: str, response_time: float = 0):
        """Log test results"""
        result = {
            "test_name": test_name,
            "success": success,
            "details": details,
            "response_time_ms": round(response_time * 1000, 2),
            "timestamp": datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {details} ({result['response_time_ms']}ms)")
        
    def test_api_health(self) -> bool:
        """Test API health endpoint"""
        print("\n🔍 Phase 1: API Health Check")
        print("=" * 50)
        
        try:
            start_time = time.time()
            response = self.session.get(f"{self.base_url}/api/v1/health/basic", timeout=5)
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("API Health Check", True, f"API healthy: {data.get('service')}", response_time)
                return True
            else:
                self.log_test("API Health Check", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test("API Health Check", False, f"Connection error: {str(e)}")
            return False
    
    def test_heartbeat_simulation(self) -> bool:
        """Simulate TradingBot heartbeat"""
        print("\n💓 Phase 2: Heartbeat & Communication Testing")
        print("=" * 50)
        
        heartbeat_data = {
            "timestamp": int(time.time()),
            "account": 123456789,
            "server": "Demo-Server",
            "terminal": "MetaTrader 5",
            "ea_version": "1.00",
            "positions_count": 0,
            "orders_count": 0
        }
        
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/api/v1/health/basic",
                json=heartbeat_data,
                timeout=5
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                self.log_test("Heartbeat Simulation", True, "Heartbeat accepted", response_time)
                return True
            else:
                self.log_test("Heartbeat Simulation", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test("Heartbeat Simulation", False, f"Error: {str(e)}")
            return False
    
    def test_account_sync(self) -> bool:
        """Test account information synchronization"""
        account_data = {
            "timestamp": int(time.time()),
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
            "magic_number": self.magic_number,
            "positions_count": 0,
            "orders_count": 0
        }
        
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/api/v1/accounts/sync",
                json=account_data,
                timeout=5
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                self.log_test("Account Sync", True, "Account info synchronized", response_time)
                return True
            else:
                self.log_test("Account Sync", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test("Account Sync", False, f"Error: {str(e)}")
            return False
    
    def test_market_order_execution(self, order_type: str, symbol: str = "EURUSD") -> bool:
        """Test market order execution simulation"""
        print(f"\n📈 Phase 3: {order_type} Market Order Testing")
        print("=" * 50)
        
        # Simulate order execution result from TradingBot
        execution_result = {
            "success": True,
            "ticket": random.randint(100000, 999999),
            "price": round(random.uniform(1.0500, 1.1000), 5),
            "volume": 0.1,
            "error": "",
            "retcode": 10009,  # TRADE_RETCODE_DONE
            "timestamp": int(time.time()),
            "magic_number": self.magic_number
        }
        
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/api/v1/trading/execution-results",
                json=execution_result,
                timeout=5
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                self.log_test(
                    f"{order_type} Market Order",
                    True,
                    f"Order executed - Ticket: {execution_result['ticket']}, Price: {execution_result['price']}",
                    response_time
                )
                return True
            else:
                self.log_test(f"{order_type} Market Order", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test(f"{order_type} Market Order", False, f"Error: {str(e)}")
            return False
    
    def test_order_error_handling(self) -> bool:
        """Test error handling for failed orders"""
        print("\n⚠️ Phase 4: Error Handling Testing")
        print("=" * 50)
        
        # Simulate failed order execution
        error_result = {
            "success": False,
            "ticket": 0,
            "price": 0.0,
            "volume": 0.0,
            "error": "Invalid market order parameters - insufficient margin",
            "retcode": 10019,  # TRADE_RETCODE_NO_MONEY
            "timestamp": int(time.time()),
            "magic_number": self.magic_number
        }
        
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/api/v1/trading/execution-results",
                json=error_result,
                timeout=5
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                self.log_test(
                    "Error Handling",
                    True,
                    f"Error properly handled: {error_result['error']}",
                    response_time
                )
                return True
            else:
                self.log_test("Error Handling", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test("Error Handling", False, f"Error: {str(e)}")
            return False
    
    def test_position_sync(self) -> bool:
        """Test position synchronization"""
        positions_data = {
            "timestamp": int(time.time()),
            "magic_number": self.magic_number,
            "positions": [
                {
                    "ticket": 123456,
                    "symbol": "EURUSD",
                    "type": 0,  # Buy
                    "volume": 0.1,
                    "price_open": 1.0850,
                    "price_current": 1.0855,
                    "profit": 5.0,
                    "swap": 0.0,
                    "commission": -0.5,
                    "comment": "Test Position"
                }
            ]
        }
        
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/api/v1/trading/positions/sync",
                json=positions_data,
                timeout=5
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                self.log_test("Position Sync", True, "Positions synchronized", response_time)
                return True
            else:
                self.log_test("Position Sync", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test("Position Sync", False, f"Error: {str(e)}")
            return False
    
    def test_transaction_reporting(self) -> bool:
        """Test transaction reporting"""
        transaction_data = {
            "type": 0,  # TRADE_TRANSACTION_DEAL_ADD
            "deal": 123456,
            "order": 123455,
            "symbol": "EURUSD",
            "volume": 0.1,
            "price": 1.0850,
            "timestamp": int(time.time()),
            "magic_number": self.magic_number,
            "retcode": 10009
        }
        
        try:
            start_time = time.time()
            response = self.session.post(
                f"{self.base_url}/api/v1/trading/transactions",
                json=transaction_data,
                timeout=5
            )
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                self.log_test("Transaction Reporting", True, "Transaction reported", response_time)
                return True
            else:
                self.log_test("Transaction Reporting", False, f"Status: {response.status_code}", response_time)
                return False
                
        except Exception as e:
            self.log_test("Transaction Reporting", False, f"Error: {str(e)}")
            return False
    
    def test_performance_load(self, num_requests: int = 10) -> bool:
        """Test system performance under load"""
        print(f"\n⚡ Phase 5: Performance Testing ({num_requests} requests)")
        print("=" * 50)
        
        response_times = []
        success_count = 0
        
        for i in range(num_requests):
            execution_result = {
                "success": True,
                "ticket": random.randint(100000, 999999),
                "price": round(random.uniform(1.0500, 1.1000), 5),
                "volume": 0.1,
                "error": "",
                "retcode": 10009,
                "timestamp": int(time.time()),
                "magic_number": self.magic_number
            }
            
            try:
                start_time = time.time()
                response = self.session.post(
                    f"{self.base_url}/api/v1/trading/execution-results",
                    json=execution_result,
                    timeout=5
                )
                response_time = time.time() - start_time
                response_times.append(response_time)
                
                if response.status_code == 200:
                    success_count += 1
                    
            except Exception as e:
                print(f"Request {i+1} failed: {e}")
        
        if response_times:
            avg_response_time = sum(response_times) / len(response_times)
            min_response_time = min(response_times)
            max_response_time = max(response_times)
            success_rate = (success_count / num_requests) * 100
            
            self.log_test(
                "Performance Load Test",
                success_rate >= 95,
                f"Success rate: {success_rate:.1f}%, Avg: {avg_response_time*1000:.1f}ms, Min: {min_response_time*1000:.1f}ms, Max: {max_response_time*1000:.1f}ms",
                avg_response_time
            )
            
            return success_rate >= 95
        else:
            self.log_test("Performance Load Test", False, "No successful requests")
            return False
    
    def run_full_integration_test(self) -> Dict[str, Any]:
        """Run complete TradingBot integration test suite"""
        print("🚀 TradingBot Full Integration Test Suite")
        print("=" * 60)
        print(f"Target API: {self.base_url}")
        print(f"Magic Number: {self.magic_number}")
        print(f"Test Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Execute test phases
        tests = [
            ("API Health", self.test_api_health),
            ("Heartbeat", self.test_heartbeat_simulation),
            ("Account Sync", self.test_account_sync),
            ("Buy Order", lambda: self.test_market_order_execution("BUY")),
            ("Sell Order", lambda: self.test_market_order_execution("SELL")),
            ("Error Handling", self.test_order_error_handling),
            ("Position Sync", self.test_position_sync),
            ("Transaction Reporting", self.test_transaction_reporting),
            ("Performance Load", self.test_performance_load)
        ]
        
        passed_tests = 0
        total_tests = len(tests)
        
        for test_name, test_func in tests:
            try:
                if test_func():
                    passed_tests += 1
                time.sleep(0.5)  # Brief pause between tests
            except Exception as e:
                self.log_test(test_name, False, f"Test exception: {str(e)}")
        
        # Generate summary
        success_rate = (passed_tests / total_tests) * 100
        
        print(f"\n📊 Test Summary")
        print("=" * 50)
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {total_tests - passed_tests}")
        print(f"Success Rate: {success_rate:.1f}%")
        
        # Calculate performance metrics
        response_times = [r['response_time_ms'] for r in self.test_results if r['response_time_ms'] > 0]
        if response_times:
            avg_response = sum(response_times) / len(response_times)
            print(f"Average Response Time: {avg_response:.1f}ms")
        
        overall_success = success_rate >= 90
        status = "✅ INTEGRATION SUCCESSFUL" if overall_success else "❌ INTEGRATION ISSUES DETECTED"
        print(f"\n🎯 Overall Result: {status}")
        
        return {
            "success": overall_success,
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "success_rate": success_rate,
            "test_results": self.test_results,
            "average_response_time": avg_response if response_times else 0
        }

def main():
    """Main test execution"""
    tester = TradingBotIntegrationTest()
    results = tester.run_full_integration_test()
    
    # Save detailed results
    with open("tradingbot_integration_test_results.json", "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\n📄 Detailed results saved to: tradingbot_integration_test_results.json")
    
    return 0 if results["success"] else 1

if __name__ == "__main__":
    exit(main())
