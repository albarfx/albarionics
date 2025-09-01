"""
End-to-End Integration Tests for MT5 ↔ Python Trading System
Tests the complete trade execution flow from API to database persistence
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pytest
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from trading_system.api.app.core.database import get_async_session
from trading_system.api.app.models.trading import Trade, TradeStatus, OrderType
from trading_system.api.app.models.market_data import Account
from trading_system.api.app.schemas.trading import TradeCreate


class E2ETestFramework:
    """End-to-End Testing Framework for MT5 ↔ API Integration"""
    
    def __init__(self, api_base_url: str = "http://localhost:8000"):
        self.api_base_url = api_base_url
        self.client = httpx.AsyncClient(base_url=api_base_url, timeout=30.0)
        self.test_results: List[Dict] = []
        self.performance_metrics: Dict = {}
        
    async def __aenter__(self):
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def run_complete_test_suite(self) -> Dict:
        """Run the complete end-to-end test suite"""
        print("🚀 Starting End-to-End Integration Test Suite")
        print("=" * 60)
        
        start_time = time.time()
        
        # Test 1: System Health and Connectivity
        await self.test_system_health()
        
        # Test 2: Database Connectivity and Models
        await self.test_database_integration()
        
        # Test 3: API Endpoint Functionality
        await self.test_api_endpoints()
        
        # Test 4: Trade Execution Flow
        await self.test_trade_execution_flow()
        
        # Test 5: Account Management
        await self.test_account_management()
        
        # Test 6: Error Handling and Recovery
        await self.test_error_handling()
        
        # Test 7: Performance Benchmarks
        await self.test_performance_benchmarks()
        
        # Test 8: Data Persistence Validation
        await self.test_data_persistence()
        
        total_time = time.time() - start_time
        
        # Generate comprehensive report
        return await self.generate_test_report(total_time)
    
    async def test_system_health(self):
        """Test 1: System Health and Connectivity"""
        print("\n🏥 Test 1: System Health and Connectivity")
        print("-" * 40)
        
        test_start = time.time()
        
        try:
            # Test API health endpoint
            response = await self.client.get("/api/v1/health")
            
            if response.status_code == 200:
                health_data = response.json()
                print("✅ API Health Check: PASSED")
                print(f"   Status: {health_data.get('status', 'unknown')}")
                print(f"   Timestamp: {health_data.get('timestamp', 'unknown')}")
                
                self.test_results.append({
                    "test": "system_health",
                    "status": "PASSED",
                    "response_time": time.time() - test_start,
                    "details": health_data
                })
            else:
                raise Exception(f"Health check failed with status {response.status_code}")
                
        except Exception as e:
            print(f"❌ API Health Check: FAILED - {str(e)}")
            self.test_results.append({
                "test": "system_health",
                "status": "FAILED",
                "error": str(e),
                "response_time": time.time() - test_start
            })
    
    async def test_database_integration(self):
        """Test 2: Database Connectivity and Models"""
        print("\n💾 Test 2: Database Connectivity and Models")
        print("-" * 40)
        
        test_start = time.time()
        
        try:
            # Test database connection through API
            response = await self.client.get("/api/v1/trades/")
            
            if response.status_code == 200:
                trades_data = response.json()
                print("✅ Database Connection: PASSED")
                print(f"   Response format: {type(trades_data)}")
                print(f"   Data structure: Valid")
                
                # Validate response structure
                required_fields = ["success", "data", "total", "page", "per_page"]
                if all(field in trades_data for field in required_fields):
                    print("✅ Response Schema: PASSED")
                else:
                    raise Exception("Invalid response schema")
                
                self.test_results.append({
                    "test": "database_integration",
                    "status": "PASSED",
                    "response_time": time.time() - test_start,
                    "details": {
                        "total_trades": trades_data.get("total", 0),
                        "schema_valid": True
                    }
                })
            else:
                raise Exception(f"Database test failed with status {response.status_code}")
                
        except Exception as e:
            print(f"❌ Database Integration: FAILED - {str(e)}")
            self.test_results.append({
                "test": "database_integration",
                "status": "FAILED",
                "error": str(e),
                "response_time": time.time() - test_start
            })
    
    async def test_api_endpoints(self):
        """Test 3: API Endpoint Functionality"""
        print("\n🔌 Test 3: API Endpoint Functionality")
        print("-" * 40)
        
        endpoints_to_test = [
            ("GET", "/api/v1/trades/", "Trades List"),
            ("GET", "/api/v1/accounts/", "Accounts List"),
            ("GET", "/api/v1/health", "Health Check"),
        ]
        
        for method, endpoint, description in endpoints_to_test:
            test_start = time.time()
            
            try:
                if method == "GET":
                    response = await self.client.get(endpoint)
                elif method == "POST":
                    response = await self.client.post(endpoint, json={})
                
                if response.status_code in [200, 201]:
                    print(f"✅ {description}: PASSED ({response.status_code})")
                    
                    self.test_results.append({
                        "test": f"api_endpoint_{endpoint.replace('/', '_')}",
                        "status": "PASSED",
                        "response_time": time.time() - test_start,
                        "status_code": response.status_code
                    })
                else:
                    raise Exception(f"Unexpected status code: {response.status_code}")
                    
            except Exception as e:
                print(f"❌ {description}: FAILED - {str(e)}")
                self.test_results.append({
                    "test": f"api_endpoint_{endpoint.replace('/', '_')}",
                    "status": "FAILED",
                    "error": str(e),
                    "response_time": time.time() - test_start
                })
    
    async def test_trade_execution_flow(self):
        """Test 4: Trade Execution Flow"""
        print("\n📈 Test 4: Trade Execution Flow")
        print("-" * 40)
        
        test_start = time.time()
        
        # Create a test trade
        test_trade_data = {
            "symbol": "EURUSD",
            "volume": 0.01,
            "order_type": 0,  # BUY
            "price": 1.1000,
            "stop_loss": 1.0950,
            "take_profit": 1.1050,
            "comment": "E2E Test Trade",
            "magic_number": 99999
        }
        
        try:
            # Step 1: Create trade via API
            print("   Step 1: Creating test trade...")
            response = await self.client.post("/api/v1/trades/", json=test_trade_data)
            
            if response.status_code == 201:
                trade_response = response.json()
                trade_id = trade_response["data"]["id"]
                print(f"   ✅ Trade created with ID: {trade_id}")
                
                # Step 2: Retrieve trade details
                print("   Step 2: Retrieving trade details...")
                get_response = await self.client.get(f"/api/v1/trades/{trade_id}")
                
                if get_response.status_code == 200:
                    trade_details = get_response.json()
                    print("   ✅ Trade details retrieved successfully")
                    
                    # Step 3: Update trade status (simulate MT5 execution)
                    print("   Step 3: Simulating trade execution...")
                    update_data = {
                        "status": "filled",
                        "executed_price": 1.1005,
                        "executed_volume": 0.01,
                        "execution_time": datetime.utcnow().isoformat()
                    }
                    
                    update_response = await self.client.put(f"/api/v1/trades/{trade_id}", json=update_data)
                    
                    if update_response.status_code == 200:
                        print("   ✅ Trade execution simulated successfully")
                        
                        self.test_results.append({
                            "test": "trade_execution_flow",
                            "status": "PASSED",
                            "response_time": time.time() - test_start,
                            "details": {
                                "trade_id": trade_id,
                                "symbol": test_trade_data["symbol"],
                                "volume": test_trade_data["volume"]
                            }
                        })
                    else:
                        raise Exception(f"Trade update failed: {update_response.status_code}")
                else:
                    raise Exception(f"Trade retrieval failed: {get_response.status_code}")
            else:
                raise Exception(f"Trade creation failed: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Trade Execution Flow: FAILED - {str(e)}")
            self.test_results.append({
                "test": "trade_execution_flow",
                "status": "FAILED",
                "error": str(e),
                "response_time": time.time() - test_start
            })
    
    async def test_account_management(self):
        """Test 5: Account Management"""
        print("\n💰 Test 5: Account Management")
        print("-" * 40)
        
        test_start = time.time()
        
        try:
            # Test account creation
            test_account_data = {
                "account_number": "TEST123456",
                "broker": "Test Broker",
                "account_type": "demo",
                "currency": "USD",
                "balance": 10000.00,
                "equity": 10000.00,
                "leverage": 100
            }
            
            print("   Step 1: Creating test account...")
            response = await self.client.post("/api/v1/accounts/", json=test_account_data)
            
            if response.status_code == 201:
                account_response = response.json()
                account_id = account_response["data"]["id"]
                print(f"   ✅ Account created with ID: {account_id}")
                
                # Test account retrieval
                print("   Step 2: Retrieving account details...")
                get_response = await self.client.get(f"/api/v1/accounts/{account_id}")
                
                if get_response.status_code == 200:
                    print("   ✅ Account details retrieved successfully")
                    
                    # Test account balance update
                    print("   Step 3: Updating account balance...")
                    balance_update = {"balance": 9500.00, "equity": 9750.00}
                    
                    update_response = await self.client.put(f"/api/v1/accounts/{account_id}/balance", json=balance_update)
                    
                    if update_response.status_code == 200:
                        print("   ✅ Account balance updated successfully")
                        
                        self.test_results.append({
                            "test": "account_management",
                            "status": "PASSED",
                            "response_time": time.time() - test_start,
                            "details": {
                                "account_id": account_id,
                                "account_number": test_account_data["account_number"]
                            }
                        })
                    else:
                        raise Exception(f"Balance update failed: {update_response.status_code}")
                else:
                    raise Exception(f"Account retrieval failed: {get_response.status_code}")
            else:
                raise Exception(f"Account creation failed: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Account Management: FAILED - {str(e)}")
            self.test_results.append({
                "test": "account_management",
                "status": "FAILED",
                "error": str(e),
                "response_time": time.time() - test_start
            })
    
    async def test_error_handling(self):
        """Test 6: Error Handling and Recovery"""
        print("\n🚨 Test 6: Error Handling and Recovery")
        print("-" * 40)
        
        error_tests = [
            ("Invalid Trade Data", "/api/v1/trades/", {"invalid": "data"}),
            ("Non-existent Trade", "/api/v1/trades/99999", None),
            ("Invalid Account Data", "/api/v1/accounts/", {"invalid": "data"}),
            ("Non-existent Account", "/api/v1/accounts/99999", None),
        ]
        
        for test_name, endpoint, data in error_tests:
            test_start = time.time()
            
            try:
                if data is not None:
                    response = await self.client.post(endpoint, json=data)
                else:
                    response = await self.client.get(endpoint)
                
                # We expect 4xx errors for these tests
                if 400 <= response.status_code < 500:
                    print(f"   ✅ {test_name}: PASSED (Error {response.status_code})")
                    
                    self.test_results.append({
                        "test": f"error_handling_{test_name.lower().replace(' ', '_')}",
                        "status": "PASSED",
                        "response_time": time.time() - test_start,
                        "expected_error": response.status_code
                    })
                else:
                    raise Exception(f"Expected 4xx error, got {response.status_code}")
                    
            except Exception as e:
                print(f"   ❌ {test_name}: FAILED - {str(e)}")
                self.test_results.append({
                    "test": f"error_handling_{test_name.lower().replace(' ', '_')}",
                    "status": "FAILED",
                    "error": str(e),
                    "response_time": time.time() - test_start
                })
    
    async def test_performance_benchmarks(self):
        """Test 7: Performance Benchmarks"""
        print("\n⚡ Test 7: Performance Benchmarks")
        print("-" * 40)
        
        # Test API response times
        endpoints = [
            "/api/v1/health",
            "/api/v1/trades/",
            "/api/v1/accounts/"
        ]
        
        for endpoint in endpoints:
            print(f"   Testing {endpoint}...")
            
            response_times = []
            successful_requests = 0
            
            # Make 10 requests to measure average response time
            for i in range(10):
                start_time = time.time()
                
                try:
                    response = await self.client.get(endpoint)
                    response_time = (time.time() - start_time) * 1000  # Convert to ms
                    
                    if response.status_code == 200:
                        response_times.append(response_time)
                        successful_requests += 1
                        
                except Exception as e:
                    print(f"   Request {i+1} failed: {str(e)}")
            
            if response_times:
                avg_response_time = sum(response_times) / len(response_times)
                min_response_time = min(response_times)
                max_response_time = max(response_times)
                
                print(f"   📊 {endpoint} Performance:")
                print(f"      Average: {avg_response_time:.2f}ms")
                print(f"      Min: {min_response_time:.2f}ms")
                print(f"      Max: {max_response_time:.2f}ms")
                print(f"      Success Rate: {successful_requests}/10")
                
                # Check if performance meets requirements
                performance_status = "PASSED" if avg_response_time < 100 else "WARNING"
                if avg_response_time > 500:
                    performance_status = "FAILED"
                
                print(f"   {performance_status}: {'✅' if performance_status == 'PASSED' else '⚠️' if performance_status == 'WARNING' else '❌'}")
                
                self.performance_metrics[endpoint] = {
                    "average_ms": avg_response_time,
                    "min_ms": min_response_time,
                    "max_ms": max_response_time,
                    "success_rate": successful_requests / 10,
                    "status": performance_status
                }
    
    async def test_data_persistence(self):
        """Test 8: Data Persistence Validation"""
        print("\n💾 Test 8: Data Persistence Validation")
        print("-" * 40)
        
        test_start = time.time()
        
        try:
            # Create a trade and verify it persists
            test_trade = {
                "symbol": "GBPUSD",
                "volume": 0.05,
                "order_type": 1,  # SELL
                "price": 1.2500,
                "stop_loss": 1.2550,
                "take_profit": 1.2450,
                "comment": "Persistence Test",
                "magic_number": 88888
            }
            
            print("   Step 1: Creating trade for persistence test...")
            create_response = await self.client.post("/api/v1/trades/", json=test_trade)
            
            if create_response.status_code == 201:
                trade_data = create_response.json()
                trade_id = trade_data["data"]["id"]
                
                # Wait a moment then retrieve to ensure persistence
                await asyncio.sleep(1)
                
                print("   Step 2: Verifying trade persistence...")
                get_response = await self.client.get(f"/api/v1/trades/{trade_id}")
                
                if get_response.status_code == 200:
                    retrieved_trade = get_response.json()
                    
                    # Verify data integrity
                    original_symbol = test_trade["symbol"]
                    retrieved_symbol = retrieved_trade["data"]["symbol"]
                    
                    if original_symbol == retrieved_symbol:
                        print("   ✅ Data persistence verified")
                        
                        self.test_results.append({
                            "test": "data_persistence",
                            "status": "PASSED",
                            "response_time": time.time() - test_start,
                            "details": {
                                "trade_id": trade_id,
                                "data_integrity": True
                            }
                        })
                    else:
                        raise Exception("Data integrity check failed")
                else:
                    raise Exception(f"Trade retrieval failed: {get_response.status_code}")
            else:
                raise Exception(f"Trade creation failed: {create_response.status_code}")
                
        except Exception as e:
            print(f"❌ Data Persistence: FAILED - {str(e)}")
            self.test_results.append({
                "test": "data_persistence",
                "status": "FAILED",
                "error": str(e),
                "response_time": time.time() - test_start
            })
    
    async def generate_test_report(self, total_time: float) -> Dict:
        """Generate comprehensive test report"""
        print("\n" + "=" * 60)
        print("📊 END-TO-END INTEGRATION TEST REPORT")
        print("=" * 60)
        
        # Calculate summary statistics
        total_tests = len(self.test_results)
        passed_tests = len([t for t in self.test_results if t["status"] == "PASSED"])
        failed_tests = len([t for t in self.test_results if t["status"] == "FAILED"])
        
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        print(f"\n📈 SUMMARY STATISTICS")
        print(f"   Total Tests: {total_tests}")
        print(f"   Passed: {passed_tests} ✅")
        print(f"   Failed: {failed_tests} ❌")
        print(f"   Success Rate: {success_rate:.1f}%")
        print(f"   Total Time: {total_time:.2f}s")
        
        # Performance summary
        if self.performance_metrics:
            print(f"\n⚡ PERFORMANCE SUMMARY")
            for endpoint, metrics in self.performance_metrics.items():
                status_icon = "✅" if metrics["status"] == "PASSED" else "⚠️" if metrics["status"] == "WARNING" else "❌"
                print(f"   {endpoint}: {metrics['average_ms']:.2f}ms avg {status_icon}")
        
        # Failed tests details
        if failed_tests > 0:
            print(f"\n❌ FAILED TESTS DETAILS")
            for test in self.test_results:
                if test["status"] == "FAILED":
                    print(f"   {test['test']}: {test.get('error', 'Unknown error')}")
        
        # Overall assessment
        print(f"\n🎯 OVERALL ASSESSMENT")
        if success_rate >= 90:
            print("   Status: ✅ EXCELLENT - System ready for production")
        elif success_rate >= 75:
            print("   Status: ⚠️ GOOD - Minor issues need attention")
        elif success_rate >= 50:
            print("   Status: ⚠️ FAIR - Several issues need fixing")
        else:
            print("   Status: ❌ POOR - Major issues require immediate attention")
        
        # Generate report data
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "summary": {
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
                "success_rate": success_rate,
                "total_time": total_time
            },
            "performance_metrics": self.performance_metrics,
            "test_results": self.test_results,
            "recommendations": self._generate_recommendations()
        }
        
        return report
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on test results"""
        recommendations = []
        
        # Check success rate
        passed_tests = len([t for t in self.test_results if t["status"] == "PASSED"])
        total_tests = len(self.test_results)
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        if success_rate < 90:
            recommendations.append("Address failed tests before proceeding to production")
        
        # Check performance
        for endpoint, metrics in self.performance_metrics.items():
            if metrics["average_ms"] > 100:
                recommendations.append(f"Optimize {endpoint} performance (current: {metrics['average_ms']:.2f}ms)")
            
            if metrics["success_rate"] < 1.0:
                recommendations.append(f"Improve {endpoint} reliability (current: {metrics['success_rate']*100:.1f}%)")
        
        # General recommendations
        if not recommendations:
            recommendations.append("System performing well - ready for Sprint 1.4 completion")
            recommendations.append("Consider proceeding to Phase 2: Core Trading Features")
        
        return recommendations


# Test execution function
async def run_e2e_tests():
    """Run the complete end-to-end test suite"""
    async with E2ETestFramework() as test_framework:
        report = await test_framework.run_complete_test_suite()
        
        # Save report to file
        with open("e2e_test_report.json", "w") as f:
            json.dump(report, f, indent=2)
        
        print(f"\n💾 Test report saved to: e2e_test_report.json")
        
        return report


if __name__ == "__main__":
    # Run the tests
    asyncio.run(run_e2e_tests())
