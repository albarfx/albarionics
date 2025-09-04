"""
Comprehensive Load Testing Suite for MT5 Trading System
Sprint 6.1: Load Testing Implementation

This module provides comprehensive load testing capabilities for validating
system performance under realistic trading loads.
"""

import asyncio
import time
import json
import statistics
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import aiohttp
import pytest
import psutil
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class LoadTestResult:
    """Load test result data structure"""
    test_name: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float
    total_requests: int
    successful_requests: int
    failed_requests: int
    average_response_time: float
    min_response_time: float
    max_response_time: float
    p95_response_time: float
    p99_response_time: float
    requests_per_second: float
    error_rate: float
    errors: List[str]
    system_metrics: Dict[str, Any]

@dataclass
class SystemMetrics:
    """System resource utilization metrics"""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    disk_io_read_mb: float
    disk_io_write_mb: float
    network_sent_mb: float
    network_recv_mb: float

class LoadTestRunner:
    """Comprehensive load testing framework"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None
        self.system_metrics: List[SystemMetrics] = []
        self.monitoring_active = False
        
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            connector=aiohttp.TCPConnector(limit=1000, limit_per_host=100)
        )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
            
    def start_system_monitoring(self):
        """Start system resource monitoring"""
        self.monitoring_active = True
        self.system_metrics = []
        
        def monitor():
            while self.monitoring_active:
                try:
                    # Get system metrics
                    cpu_percent = psutil.cpu_percent(interval=1)
                    memory = psutil.virtual_memory()
                    disk_io = psutil.disk_io_counters()
                    network_io = psutil.net_io_counters()
                    
                    metrics = SystemMetrics(
                        timestamp=datetime.now(),
                        cpu_percent=cpu_percent,
                        memory_percent=memory.percent,
                        memory_used_mb=memory.used / (1024 * 1024),
                        disk_io_read_mb=disk_io.read_bytes / (1024 * 1024) if disk_io else 0,
                        disk_io_write_mb=disk_io.write_bytes / (1024 * 1024) if disk_io else 0,
                        network_sent_mb=network_io.bytes_sent / (1024 * 1024) if network_io else 0,
                        network_recv_mb=network_io.bytes_recv / (1024 * 1024) if network_io else 0
                    )
                    
                    self.system_metrics.append(metrics)
                    time.sleep(1)
                    
                except Exception as e:
                    logger.error(f"Error monitoring system metrics: {e}")
                    
        # Start monitoring in background thread
        import threading
        self.monitor_thread = threading.Thread(target=monitor, daemon=True)
        self.monitor_thread.start()
        
    def stop_system_monitoring(self):
        """Stop system resource monitoring"""
        self.monitoring_active = False
        
    async def make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request with timing"""
        start_time = time.time()
        
        try:
            url = f"{self.base_url}{endpoint}"
            async with self.session.request(method, url, **kwargs) as response:
                response_data = await response.text()
                end_time = time.time()
                
                return {
                    'success': True,
                    'status_code': response.status,
                    'response_time': end_time - start_time,
                    'response_data': response_data,
                    'error': None
                }
                
        except Exception as e:
            end_time = time.time()
            return {
                'success': False,
                'status_code': 0,
                'response_time': end_time - start_time,
                'response_data': None,
                'error': str(e)
            }
            
    async def run_concurrent_requests(
        self,
        method: str,
        endpoint: str,
        num_requests: int,
        concurrency: int = 10,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Run concurrent requests with specified concurrency"""
        semaphore = asyncio.Semaphore(concurrency)
        
        async def bounded_request():
            async with semaphore:
                return await self.make_request(method, endpoint, **kwargs)
                
        tasks = [bounded_request() for _ in range(num_requests)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        processed_results = []
        for result in results:
            if isinstance(result, Exception):
                processed_results.append({
                    'success': False,
                    'status_code': 0,
                    'response_time': 0,
                    'response_data': None,
                    'error': str(result)
                })
            else:
                processed_results.append(result)
                
        return processed_results
        
    def analyze_results(self, test_name: str, results: List[Dict[str, Any]], start_time: datetime, end_time: datetime) -> LoadTestResult:
        """Analyze load test results"""
        total_requests = len(results)
        successful_requests = sum(1 for r in results if r['success'])
        failed_requests = total_requests - successful_requests
        
        # Response time analysis
        response_times = [r['response_time'] for r in results if r['success']]
        
        if response_times:
            avg_response_time = statistics.mean(response_times)
            min_response_time = min(response_times)
            max_response_time = max(response_times)
            p95_response_time = statistics.quantiles(response_times, n=20)[18]  # 95th percentile
            p99_response_time = statistics.quantiles(response_times, n=100)[98]  # 99th percentile
        else:
            avg_response_time = min_response_time = max_response_time = 0
            p95_response_time = p99_response_time = 0
            
        duration = (end_time - start_time).total_seconds()
        requests_per_second = total_requests / duration if duration > 0 else 0
        error_rate = (failed_requests / total_requests) * 100 if total_requests > 0 else 0
        
        # Collect errors
        errors = [r['error'] for r in results if r['error']]
        
        # System metrics summary
        system_metrics_summary = {}
        if self.system_metrics:
            system_metrics_summary = {
                'avg_cpu_percent': statistics.mean([m.cpu_percent for m in self.system_metrics]),
                'max_cpu_percent': max([m.cpu_percent for m in self.system_metrics]),
                'avg_memory_percent': statistics.mean([m.memory_percent for m in self.system_metrics]),
                'max_memory_percent': max([m.memory_percent for m in self.system_metrics]),
                'avg_memory_used_mb': statistics.mean([m.memory_used_mb for m in self.system_metrics]),
                'max_memory_used_mb': max([m.memory_used_mb for m in self.system_metrics])
            }
            
        return LoadTestResult(
            test_name=test_name,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            average_response_time=avg_response_time,
            min_response_time=min_response_time,
            max_response_time=max_response_time,
            p95_response_time=p95_response_time,
            p99_response_time=p99_response_time,
            requests_per_second=requests_per_second,
            error_rate=error_rate,
            errors=errors[:10],  # Limit to first 10 errors
            system_metrics=system_metrics_summary
        )

class TradingLoadTests:
    """Trading-specific load tests"""
    
    def __init__(self, runner: LoadTestRunner):
        self.runner = runner
        
    async def test_api_health_load(self, num_requests: int = 1000, concurrency: int = 50) -> LoadTestResult:
        """Test API health endpoint under load"""
        logger.info(f"Starting API health load test: {num_requests} requests, {concurrency} concurrent")
        
        self.runner.start_system_monitoring()
        start_time = datetime.now()
        
        results = await self.runner.run_concurrent_requests(
            method='GET',
            endpoint='/api/v1/health/basic',
            num_requests=num_requests,
            concurrency=concurrency
        )
        
        end_time = datetime.now()
        self.runner.stop_system_monitoring()
        
        return self.runner.analyze_results("API Health Load Test", results, start_time, end_time)
        
    async def test_trading_endpoints_load(self, num_requests: int = 500, concurrency: int = 25) -> LoadTestResult:
        """Test trading endpoints under load"""
        logger.info(f"Starting trading endpoints load test: {num_requests} requests, {concurrency} concurrent")
        
        self.runner.start_system_monitoring()
        start_time = datetime.now()
        
        # Mix of different trading endpoints
        endpoints = [
            '/api/v1/trading/accounts',
            '/api/v1/trading/positions',
            '/api/v1/trading/orders',
            '/api/v1/trading/queue/status'
        ]
        
        all_results = []
        requests_per_endpoint = num_requests // len(endpoints)
        
        for endpoint in endpoints:
            results = await self.runner.run_concurrent_requests(
                method='GET',
                endpoint=endpoint,
                num_requests=requests_per_endpoint,
                concurrency=concurrency // len(endpoints)
            )
            all_results.extend(results)
            
        end_time = datetime.now()
        self.runner.stop_system_monitoring()
        
        return self.runner.analyze_results("Trading Endpoints Load Test", all_results, start_time, end_time)
        
    async def test_market_data_load(self, num_requests: int = 2000, concurrency: int = 100) -> LoadTestResult:
        """Test market data endpoints under high load"""
        logger.info(f"Starting market data load test: {num_requests} requests, {concurrency} concurrent")
        
        self.runner.start_system_monitoring()
        start_time = datetime.now()
        
        results = await self.runner.run_concurrent_requests(
            method='GET',
            endpoint='/api/v1/market-data/symbols',
            num_requests=num_requests,
            concurrency=concurrency
        )
        
        end_time = datetime.now()
        self.runner.stop_system_monitoring()
        
        return self.runner.analyze_results("Market Data Load Test", results, start_time, end_time)
        
    async def test_risk_management_load(self, num_requests: int = 300, concurrency: int = 15) -> LoadTestResult:
        """Test risk management endpoints under load"""
        logger.info(f"Starting risk management load test: {num_requests} requests, {concurrency} concurrent")
        
        self.runner.start_system_monitoring()
        start_time = datetime.now()
        
        # Test risk calculation endpoints
        endpoints = [
            '/api/v1/advanced-risk/health',
            '/api/v1/advanced-risk/methods'
        ]
        
        all_results = []
        requests_per_endpoint = num_requests // len(endpoints)
        
        for endpoint in endpoints:
            results = await self.runner.run_concurrent_requests(
                method='GET',
                endpoint=endpoint,
                num_requests=requests_per_endpoint,
                concurrency=concurrency // len(endpoints)
            )
            all_results.extend(results)
            
        end_time = datetime.now()
        self.runner.stop_system_monitoring()
        
        return self.runner.analyze_results("Risk Management Load Test", all_results, start_time, end_time)
        
    async def test_sustained_load(self, duration_minutes: int = 10, requests_per_minute: int = 600) -> LoadTestResult:
        """Test sustained load over extended period"""
        logger.info(f"Starting sustained load test: {duration_minutes} minutes, {requests_per_minute} req/min")
        
        self.runner.start_system_monitoring()
        start_time = datetime.now()
        end_time_target = start_time + timedelta(minutes=duration_minutes)
        
        all_results = []
        
        while datetime.now() < end_time_target:
            batch_start = datetime.now()
            
            # Run batch of requests
            results = await self.runner.run_concurrent_requests(
                method='GET',
                endpoint='/api/v1/health/basic',
                num_requests=requests_per_minute // 6,  # 6 batches per minute (10 seconds each)
                concurrency=20
            )
            
            all_results.extend(results)
            
            # Wait for next batch (10 seconds)
            batch_duration = (datetime.now() - batch_start).total_seconds()
            sleep_time = max(0, 10 - batch_duration)
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
                
        end_time = datetime.now()
        self.runner.stop_system_monitoring()
        
        return self.runner.analyze_results("Sustained Load Test", all_results, start_time, end_time)

class LoadTestReporter:
    """Load test results reporting"""
    
    @staticmethod
    def print_results(result: LoadTestResult):
        """Print formatted test results"""
        print(f"\n{'='*60}")
        print(f"LOAD TEST RESULTS: {result.test_name}")
        print(f"{'='*60}")
        print(f"Test Duration: {result.duration_seconds:.2f} seconds")
        print(f"Total Requests: {result.total_requests}")
        print(f"Successful Requests: {result.successful_requests}")
        print(f"Failed Requests: {result.failed_requests}")
        print(f"Success Rate: {((result.successful_requests / result.total_requests) * 100):.2f}%")
        print(f"Error Rate: {result.error_rate:.2f}%")
        print(f"Requests/Second: {result.requests_per_second:.2f}")
        print(f"\nResponse Times (ms):")
        print(f"  Average: {result.average_response_time * 1000:.2f}")
        print(f"  Minimum: {result.min_response_time * 1000:.2f}")
        print(f"  Maximum: {result.max_response_time * 1000:.2f}")
        print(f"  95th Percentile: {result.p95_response_time * 1000:.2f}")
        print(f"  99th Percentile: {result.p99_response_time * 1000:.2f}")
        
        if result.system_metrics:
            print(f"\nSystem Metrics:")
            print(f"  Average CPU: {result.system_metrics.get('avg_cpu_percent', 0):.2f}%")
            print(f"  Maximum CPU: {result.system_metrics.get('max_cpu_percent', 0):.2f}%")
            print(f"  Average Memory: {result.system_metrics.get('avg_memory_percent', 0):.2f}%")
            print(f"  Maximum Memory: {result.system_metrics.get('max_memory_percent', 0):.2f}%")
            
        if result.errors:
            print(f"\nFirst 10 Errors:")
            for i, error in enumerate(result.errors[:10], 1):
                print(f"  {i}. {error}")
                
        print(f"{'='*60}\n")
        
    @staticmethod
    def save_results_json(result: LoadTestResult, filename: str):
        """Save results to JSON file"""
        with open(filename, 'w') as f:
            json.dump(asdict(result), f, indent=2, default=str)
            
    @staticmethod
    def generate_summary_report(results: List[LoadTestResult]) -> str:
        """Generate summary report for multiple tests"""
        report = []
        report.append("COMPREHENSIVE LOAD TESTING SUMMARY")
        report.append("=" * 50)
        report.append(f"Total Tests: {len(results)}")
        report.append(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        for result in results:
            report.append(f"Test: {result.test_name}")
            report.append(f"  Duration: {result.duration_seconds:.2f}s")
            report.append(f"  Requests: {result.total_requests}")
            report.append(f"  Success Rate: {((result.successful_requests / result.total_requests) * 100):.2f}%")
            report.append(f"  Avg Response Time: {result.average_response_time * 1000:.2f}ms")
            report.append(f"  95th Percentile: {result.p95_response_time * 1000:.2f}ms")
            report.append(f"  Requests/Second: {result.requests_per_second:.2f}")
            report.append("")
            
        return "\n".join(report)

# Test execution functions
async def run_comprehensive_load_tests():
    """Run comprehensive load testing suite"""
    results = []
    
    async with LoadTestRunner() as runner:
        trading_tests = TradingLoadTests(runner)
        
        # Test 1: API Health Load Test
        result = await trading_tests.test_api_health_load(num_requests=1000, concurrency=50)
        results.append(result)
        LoadTestReporter.print_results(result)
        
        # Test 2: Trading Endpoints Load Test
        result = await trading_tests.test_trading_endpoints_load(num_requests=500, concurrency=25)
        results.append(result)
        LoadTestReporter.print_results(result)
        
        # Test 3: Market Data Load Test
        result = await trading_tests.test_market_data_load(num_requests=2000, concurrency=100)
        results.append(result)
        LoadTestReporter.print_results(result)
        
        # Test 4: Risk Management Load Test
        result = await trading_tests.test_risk_management_load(num_requests=300, concurrency=15)
        results.append(result)
        LoadTestReporter.print_results(result)
        
        # Test 5: Sustained Load Test (5 minutes)
        result = await trading_tests.test_sustained_load(duration_minutes=5, requests_per_minute=600)
        results.append(result)
        LoadTestReporter.print_results(result)
        
    # Generate summary report
    summary = LoadTestReporter.generate_summary_report(results)
    print(summary)
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i, result in enumerate(results):
        LoadTestReporter.save_results_json(result, f"load_test_result_{i+1}_{timestamp}.json")
        
    with open(f"load_test_summary_{timestamp}.txt", 'w') as f:
        f.write(summary)
        
    return results

# Pytest integration
@pytest.mark.asyncio
async def test_api_health_performance():
    """Test API health endpoint performance"""
    async with LoadTestRunner() as runner:
        trading_tests = TradingLoadTests(runner)
        result = await trading_tests.test_api_health_load(num_requests=100, concurrency=10)
        
        # Performance assertions
        assert result.error_rate < 1.0, f"Error rate too high: {result.error_rate}%"
        assert result.average_response_time < 0.1, f"Average response time too high: {result.average_response_time * 1000:.2f}ms"
        assert result.p95_response_time < 0.2, f"95th percentile too high: {result.p95_response_time * 1000:.2f}ms"

@pytest.mark.asyncio
async def test_trading_endpoints_performance():
    """Test trading endpoints performance"""
    async with LoadTestRunner() as runner:
        trading_tests = TradingLoadTests(runner)
        result = await trading_tests.test_trading_endpoints_load(num_requests=100, concurrency=10)
        
        # Performance assertions
        assert result.error_rate < 5.0, f"Error rate too high: {result.error_rate}%"
        assert result.average_response_time < 0.15, f"Average response time too high: {result.average_response_time * 1000:.2f}ms"

if __name__ == "__main__":
    # Run comprehensive load tests
    asyncio.run(run_comprehensive_load_tests())
