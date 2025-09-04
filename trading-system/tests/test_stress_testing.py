"""
Comprehensive Stress Testing Suite for MT5 Trading System
Sprint 6.1: Stress Testing Implementation

This module provides stress testing capabilities to identify system breaking points
and validate resilience under extreme conditions.
"""

import asyncio
import time
import json
import psutil
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import aiohttp
import pytest
from concurrent.futures import ThreadPoolExecutor
import threading
import random

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class StressTestResult:
    """Stress test result data structure"""
    test_name: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float
    breaking_point_reached: bool
    breaking_point_metric: str
    breaking_point_value: float
    max_concurrent_requests: int
    max_requests_per_second: float
    system_recovery_time: float
    errors_encountered: List[str]
    system_metrics_at_break: Dict[str, Any]
    recommendations: List[str]

@dataclass
class SystemResourceSnapshot:
    """System resource snapshot at specific moment"""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_used_gb: float
    disk_io_read_mb_per_sec: float
    disk_io_write_mb_per_sec: float
    network_sent_mb_per_sec: float
    network_recv_mb_per_sec: float
    open_connections: int
    load_average: Tuple[float, float, float]

class StressTestRunner:
    """Advanced stress testing framework"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None
        self.monitoring_active = False
        self.resource_snapshots: List[SystemResourceSnapshot] = []
        self.breaking_point_detected = False
        self.recovery_start_time: Optional[datetime] = None
        
    async def __aenter__(self):
        """Async context manager entry"""
        connector = aiohttp.TCPConnector(
            limit=2000,  # High connection limit for stress testing
            limit_per_host=500,
            ttl_dns_cache=300,
            use_dns_cache=True,
            keepalive_timeout=30
        )
        
        timeout = aiohttp.ClientTimeout(
            total=60,  # Longer timeout for stress conditions
            connect=10,
            sock_read=30
        )
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
            
    def start_resource_monitoring(self):
        """Start intensive system resource monitoring"""
        self.monitoring_active = True
        self.resource_snapshots = []
        self.breaking_point_detected = False
        
        def monitor():
            previous_disk_io = psutil.disk_io_counters()
            previous_network_io = psutil.net_io_counters()
            previous_time = time.time()
            
            while self.monitoring_active:
                try:
                    current_time = time.time()
                    time_delta = current_time - previous_time
                    
                    # Get current system metrics
                    cpu_percent = psutil.cpu_percent(interval=0.1)
                    memory = psutil.virtual_memory()
                    current_disk_io = psutil.disk_io_counters()
                    current_network_io = psutil.net_io_counters()
                    
                    # Calculate rates
                    disk_read_rate = 0
                    disk_write_rate = 0
                    network_sent_rate = 0
                    network_recv_rate = 0
                    
                    if previous_disk_io and current_disk_io and time_delta > 0:
                        disk_read_rate = (current_disk_io.read_bytes - previous_disk_io.read_bytes) / (1024 * 1024 * time_delta)
                        disk_write_rate = (current_disk_io.write_bytes - previous_disk_io.write_bytes) / (1024 * 1024 * time_delta)
                        
                    if previous_network_io and current_network_io and time_delta > 0:
                        network_sent_rate = (current_network_io.bytes_sent - previous_network_io.bytes_sent) / (1024 * 1024 * time_delta)
                        network_recv_rate = (current_network_io.bytes_recv - previous_network_io.bytes_recv) / (1024 * 1024 * time_delta)
                    
                    # Get connection count (approximate)
                    try:
                        connections = len(psutil.net_connections())
                    except (psutil.AccessDenied, psutil.NoSuchProcess):
                        connections = 0
                        
                    # Get load average (Unix-like systems)
                    try:
                        load_avg = psutil.getloadavg()
                    except AttributeError:
                        load_avg = (0.0, 0.0, 0.0)  # Windows doesn't have load average
                    
                    snapshot = SystemResourceSnapshot(
                        timestamp=datetime.now(),
                        cpu_percent=cpu_percent,
                        memory_percent=memory.percent,
                        memory_used_gb=memory.used / (1024 * 1024 * 1024),
                        disk_io_read_mb_per_sec=disk_read_rate,
                        disk_io_write_mb_per_sec=disk_write_rate,
                        network_sent_mb_per_sec=network_sent_rate,
                        network_recv_mb_per_sec=network_recv_rate,
                        open_connections=connections,
                        load_average=load_avg
                    )
                    
                    self.resource_snapshots.append(snapshot)
                    
                    # Check for breaking point conditions
                    if not self.breaking_point_detected:
                        if (cpu_percent > 95 or 
                            memory.percent > 95 or 
                            connections > 1000):
                            self.breaking_point_detected = True
                            self.recovery_start_time = datetime.now()
                            logger.warning(f"Breaking point detected: CPU={cpu_percent}%, Memory={memory.percent}%, Connections={connections}")
                    
                    # Update previous values
                    previous_disk_io = current_disk_io
                    previous_network_io = current_network_io
                    previous_time = current_time
                    
                    time.sleep(0.5)  # High frequency monitoring
                    
                except Exception as e:
                    logger.error(f"Error in resource monitoring: {e}")
                    time.sleep(1)
                    
        # Start monitoring thread
        self.monitor_thread = threading.Thread(target=monitor, daemon=True)
        self.monitor_thread.start()
        
    def stop_resource_monitoring(self):
        """Stop system resource monitoring"""
        self.monitoring_active = False
        
    async def make_stress_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request with stress testing considerations"""
        start_time = time.time()
        
        try:
            url = f"{self.base_url}{endpoint}"
            async with self.session.request(method, url, **kwargs) as response:
                # Read response but don't store large responses to save memory
                if response.content_length and response.content_length > 1024:
                    await response.read()
                    response_data = f"<large_response_{response.content_length}_bytes>"
                else:
                    response_data = await response.text()
                    
                end_time = time.time()
                
                return {
                    'success': response.status < 400,
                    'status_code': response.status,
                    'response_time': end_time - start_time,
                    'response_size': response.content_length or 0,
                    'error': None
                }
                
        except asyncio.TimeoutError:
            end_time = time.time()
            return {
                'success': False,
                'status_code': 0,
                'response_time': end_time - start_time,
                'response_size': 0,
                'error': 'Timeout'
            }
        except aiohttp.ClientError as e:
            end_time = time.time()
            return {
                'success': False,
                'status_code': 0,
                'response_time': end_time - start_time,
                'response_size': 0,
                'error': f'ClientError: {str(e)}'
            }
        except Exception as e:
            end_time = time.time()
            return {
                'success': False,
                'status_code': 0,
                'response_time': end_time - start_time,
                'response_size': 0,
                'error': f'Exception: {str(e)}'
            }

class TradingStressTests:
    """Trading system specific stress tests"""
    
    def __init__(self, runner: StressTestRunner):
        self.runner = runner
        
    async def test_connection_exhaustion(self) -> StressTestResult:
        """Test system behavior under connection exhaustion"""
        logger.info("Starting connection exhaustion stress test")
        
        self.runner.start_resource_monitoring()
        start_time = datetime.now()
        
        max_concurrent = 0
        max_rps = 0
        breaking_point_reached = False
        breaking_point_metric = ""
        breaking_point_value = 0
        errors = []
        
        # Gradually increase concurrent connections
        for concurrency in range(10, 1000, 20):
            logger.info(f"Testing with {concurrency} concurrent connections")
            
            batch_start = time.time()
            
            # Create concurrent requests
            tasks = []
            for _ in range(concurrency):
                task = self.runner.make_stress_request('GET', '/api/v1/health/basic')
                tasks.append(task)
                
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            batch_end = time.time()
            batch_duration = batch_end - batch_start
            
            # Analyze results
            successful_requests = sum(1 for r in results if isinstance(r, dict) and r.get('success', False))
            failed_requests = len(results) - successful_requests
            error_rate = (failed_requests / len(results)) * 100
            rps = len(results) / batch_duration if batch_duration > 0 else 0
            
            max_concurrent = max(max_concurrent, concurrency)
            max_rps = max(max_rps, rps)
            
            # Collect errors
            for result in results:
                if isinstance(result, dict) and result.get('error'):
                    errors.append(result['error'])
                elif isinstance(result, Exception):
                    errors.append(str(result))
                    
            # Check for breaking point
            if error_rate > 50 or self.runner.breaking_point_detected:
                breaking_point_reached = True
                breaking_point_metric = "connection_exhaustion"
                breaking_point_value = concurrency
                logger.warning(f"Breaking point reached at {concurrency} concurrent connections")
                break
                
            # Brief pause between batches
            await asyncio.sleep(1)
            
        end_time = datetime.now()
        self.runner.stop_resource_monitoring()
        
        # Calculate recovery time
        recovery_time = 0
        if self.runner.recovery_start_time:
            recovery_time = (end_time - self.runner.recovery_start_time).total_seconds()
            
        # Get system metrics at breaking point
        system_metrics = {}
        if self.runner.resource_snapshots:
            last_snapshot = self.runner.resource_snapshots[-1]
            system_metrics = {
                'cpu_percent': last_snapshot.cpu_percent,
                'memory_percent': last_snapshot.memory_percent,
                'memory_used_gb': last_snapshot.memory_used_gb,
                'open_connections': last_snapshot.open_connections,
                'load_average': last_snapshot.load_average
            }
            
        recommendations = [
            "Consider implementing connection pooling",
            "Add rate limiting to prevent connection exhaustion",
            "Monitor connection metrics in production",
            "Implement circuit breaker pattern"
        ]
        
        return StressTestResult(
            test_name="Connection Exhaustion Test",
            start_time=start_time,
            end_time=end_time,
            duration_seconds=(end_time - start_time).total_seconds(),
            breaking_point_reached=breaking_point_reached,
            breaking_point_metric=breaking_point_metric,
            breaking_point_value=breaking_point_value,
            max_concurrent_requests=max_concurrent,
            max_requests_per_second=max_rps,
            system_recovery_time=recovery_time,
            errors_encountered=list(set(errors))[:20],  # Unique errors, limited to 20
            system_metrics_at_break=system_metrics,
            recommendations=recommendations
        )
        
    async def test_memory_exhaustion(self) -> StressTestResult:
        """Test system behavior under memory pressure"""
        logger.info("Starting memory exhaustion stress test")
        
        self.runner.start_resource_monitoring()
        start_time = datetime.now()
        
        max_concurrent = 0
        max_rps = 0
        breaking_point_reached = False
        breaking_point_metric = ""
        breaking_point_value = 0
        errors = []
        
        # Create large payloads to consume memory
        large_payload = {'data': 'x' * 10000}  # 10KB payload
        
        # Gradually increase memory pressure
        for batch_size in range(50, 2000, 50):
            logger.info(f"Testing with {batch_size} large payload requests")
            
            batch_start = time.time()
            
            # Create requests with large payloads
            tasks = []
            for _ in range(batch_size):
                task = self.runner.make_stress_request(
                    'POST', 
                    '/api/v1/health/basic',
                    json=large_payload
                )
                tasks.append(task)
                
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            batch_end = time.time()
            batch_duration = batch_end - batch_start
            
            # Analyze results
            successful_requests = sum(1 for r in results if isinstance(r, dict) and r.get('success', False))
            failed_requests = len(results) - successful_requests
            error_rate = (failed_requests / len(results)) * 100
            rps = len(results) / batch_duration if batch_duration > 0 else 0
            
            max_concurrent = max(max_concurrent, batch_size)
            max_rps = max(max_rps, rps)
            
            # Collect errors
            for result in results:
                if isinstance(result, dict) and result.get('error'):
                    errors.append(result['error'])
                elif isinstance(result, Exception):
                    errors.append(str(result))
                    
            # Check memory usage
            current_memory = psutil.virtual_memory().percent
            if current_memory > 90 or error_rate > 30:
                breaking_point_reached = True
                breaking_point_metric = "memory_exhaustion"
                breaking_point_value = current_memory
                logger.warning(f"Breaking point reached at {current_memory}% memory usage")
                break
                
            await asyncio.sleep(2)  # Allow memory to be processed
            
        end_time = datetime.now()
        self.runner.stop_resource_monitoring()
        
        # Calculate recovery time
        recovery_time = 0
        if self.runner.recovery_start_time:
            recovery_time = (end_time - self.runner.recovery_start_time).total_seconds()
            
        # Get system metrics at breaking point
        system_metrics = {}
        if self.runner.resource_snapshots:
            last_snapshot = self.runner.resource_snapshots[-1]
            system_metrics = {
                'cpu_percent': last_snapshot.cpu_percent,
                'memory_percent': last_snapshot.memory_percent,
                'memory_used_gb': last_snapshot.memory_used_gb,
                'disk_io_write_mb_per_sec': last_snapshot.disk_io_write_mb_per_sec
            }
            
        recommendations = [
            "Implement request size limits",
            "Add memory usage monitoring and alerts",
            "Consider implementing request queuing",
            "Optimize memory usage in request processing"
        ]
        
        return StressTestResult(
            test_name="Memory Exhaustion Test",
            start_time=start_time,
            end_time=end_time,
            duration_seconds=(end_time - start_time).total_seconds(),
            breaking_point_reached=breaking_point_reached,
            breaking_point_metric=breaking_point_metric,
            breaking_point_value=breaking_point_value,
            max_concurrent_requests=max_concurrent,
            max_requests_per_second=max_rps,
            system_recovery_time=recovery_time,
            errors_encountered=list(set(errors))[:20],
            system_metrics_at_break=system_metrics,
            recommendations=recommendations
        )
        
    async def test_cpu_saturation(self) -> StressTestResult:
        """Test system behavior under CPU saturation"""
        logger.info("Starting CPU saturation stress test")
        
        self.runner.start_resource_monitoring()
        start_time = datetime.now()
        
        max_concurrent = 0
        max_rps = 0
        breaking_point_reached = False
        breaking_point_metric = ""
        breaking_point_value = 0
        errors = []
        
        # Create CPU-intensive requests
        for concurrency in range(20, 500, 20):
            logger.info(f"Testing with {concurrency} CPU-intensive requests")
            
            batch_start = time.time()
            
            # Mix of different endpoints to create CPU load
            endpoints = [
                '/api/v1/advanced-risk/health',
                '/api/v1/performance/health',
                '/api/v1/strategies/health',
                '/api/v1/market-data/symbols'
            ]
            
            tasks = []
            for i in range(concurrency):
                endpoint = endpoints[i % len(endpoints)]
                task = self.runner.make_stress_request('GET', endpoint)
                tasks.append(task)
                
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            batch_end = time.time()
            batch_duration = batch_end - batch_start
            
            # Analyze results
            successful_requests = sum(1 for r in results if isinstance(r, dict) and r.get('success', False))
            failed_requests = len(results) - successful_requests
            error_rate = (failed_requests / len(results)) * 100
            rps = len(results) / batch_duration if batch_duration > 0 else 0
            
            max_concurrent = max(max_concurrent, concurrency)
            max_rps = max(max_rps, rps)
            
            # Collect errors
            for result in results:
                if isinstance(result, dict) and result.get('error'):
                    errors.append(result['error'])
                elif isinstance(result, Exception):
                    errors.append(str(result))
                    
            # Check CPU usage
            current_cpu = psutil.cpu_percent(interval=1)
            if current_cpu > 95 or error_rate > 40:
                breaking_point_reached = True
                breaking_point_metric = "cpu_saturation"
                breaking_point_value = current_cpu
                logger.warning(f"Breaking point reached at {current_cpu}% CPU usage")
                break
                
            await asyncio.sleep(1)
            
        end_time = datetime.now()
        self.runner.stop_resource_monitoring()
        
        # Calculate recovery time
        recovery_time = 0
        if self.runner.recovery_start_time:
            recovery_time = (end_time - self.runner.recovery_start_time).total_seconds()
            
        # Get system metrics at breaking point
        system_metrics = {}
        if self.runner.resource_snapshots:
            last_snapshot = self.runner.resource_snapshots[-1]
            system_metrics = {
                'cpu_percent': last_snapshot.cpu_percent,
                'memory_percent': last_snapshot.memory_percent,
                'load_average': last_snapshot.load_average,
                'open_connections': last_snapshot.open_connections
            }
            
        recommendations = [
            "Implement CPU usage monitoring and alerts",
            "Consider horizontal scaling for CPU-intensive operations",
            "Optimize algorithms for better CPU efficiency",
            "Implement request throttling during high CPU usage"
        ]
        
        return StressTestResult(
            test_name="CPU Saturation Test",
            start_time=start_time,
            end_time=end_time,
            duration_seconds=(end_time - start_time).total_seconds(),
            breaking_point_reached=breaking_point_reached,
            breaking_point_metric=breaking_point_metric,
            breaking_point_value=breaking_point_value,
            max_concurrent_requests=max_concurrent,
            max_requests_per_second=max_rps,
            system_recovery_time=recovery_time,
            errors_encountered=list(set(errors))[:20],
            system_metrics_at_break=system_metrics,
            recommendations=recommendations
        )
        
    async def test_rapid_burst_traffic(self) -> StressTestResult:
        """Test system behavior under rapid burst traffic"""
        logger.info("Starting rapid burst traffic stress test")
        
        self.runner.start_resource_monitoring()
        start_time = datetime.now()
        
        max_concurrent = 0
        max_rps = 0
        breaking_point_reached = False
        breaking_point_metric = ""
        breaking_point_value = 0
        errors = []
        
        # Create rapid bursts of traffic
        for burst_size in range(100, 2000, 100):
            logger.info(f"Testing burst of {burst_size} requests")
            
            burst_start = time.time()
            
            # Create all requests simultaneously (burst)
            tasks = []
            for _ in range(burst_size):
                endpoint = random.choice([
                    '/api/v1/health/basic',
                    '/api/v1/trading/accounts',
                    '/api/v1/market-data/symbols'
                ])
                task = self.runner.make_stress_request('GET', endpoint)
                tasks.append(task)
                
            # Execute all requests at once
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            burst_end = time.time()
            burst_duration = burst_end - burst_start
            
            # Analyze results
            successful_requests = sum(1 for r in results if isinstance(r, dict) and r.get('success', False))
            failed_requests = len(results) - successful_requests
            error_rate = (failed_requests / len(results)) * 100
            rps = len(results) / burst_duration if burst_duration > 0 else 0
            
            max_concurrent = max(max_concurrent, burst_size)
            max_rps = max(max_rps, rps)
            
            # Collect errors
            for result in results:
                if isinstance(result, dict) and result.get('error'):
                    errors.append(result['error'])
                elif isinstance(result, Exception):
                    errors.append(str(result))
                    
            # Check for breaking point
            if error_rate > 25 or rps < 50:  # If RPS drops too low, system is struggling
                breaking_point_reached = True
                breaking_point_metric = "burst_traffic_overload"
                breaking_point_value = burst_size
                logger.warning(f"Breaking point reached at burst size {burst_size}")
                break
                
            # Wait between bursts
            await asyncio.sleep(3)
            
        end_time = datetime.now()
        self.runner.stop_resource_monitoring()
        
        # Calculate recovery time
        recovery_time = 0
        if self.runner.recovery_start_time:
            recovery_time = (end_time - self.runner.recovery_start_time).total_seconds()
            
        # Get system metrics at breaking point
        system_metrics = {}
        if self.runner.resource_snapshots:
            last_snapshot = self.runner.resource_snapshots[-1]
            system_metrics = {
                'cpu_percent': last_snapshot.cpu_percent,
                'memory_percent': last_snapshot.memory_percent,
                'network_recv_mb_per_sec': last_snapshot.network_recv_mb_per_sec,
                'open_connections': last_snapshot.open_connections
            }
            
        recommendations = [
            "Implement rate limiting to handle traffic bursts",
            "Add request queuing for burst traffic management",
            "Consider auto-scaling based on traffic patterns",
            "Implement circuit breaker for overload protection"
        ]
        
        return StressTestResult(
            test_name="Rapid Burst Traffic Test",
            start_time=start_time,
            end_time=end_time,
            duration_seconds=(end_time - start_time).total_seconds(),
            breaking_point_reached=breaking_point_reached,
            breaking_point_metric=breaking_point_metric,
            breaking_point_value=breaking_point_value,
            max_concurrent_requests=max_concurrent,
            max_requests_per_second=max_rps,
            system_recovery_time=recovery_time,
            errors_encountered=list(set(errors))[:20],
            system_metrics_at_break=system_metrics,
            recommendations=recommendations
        )

class StressTestReporter:
    """Stress test results reporting and analysis"""
    
    @staticmethod
    def print_results(result: StressTestResult):
        """Print formatted stress test results"""
        print(f"\n{'='*70}")
        print(f"STRESS TEST RESULTS: {result.test_name}")
        print(f"{'='*70}")
        print(f"Test Duration: {result.duration_seconds:.2f} seconds")
        print(f"Breaking Point Reached: {'YES' if result.breaking_point_reached else 'NO'}")
        
        if result.breaking_point_reached:
            print(f"Breaking Point Metric: {result.breaking_point_metric}")
            print(f"Breaking Point Value: {result.breaking_point_value}")
            print(f"System Recovery Time: {result.system_recovery_time:.2f} seconds")
            
        print(f"Maximum Concurrent Requests: {result.max_concurrent_requests}")
        print(f"Maximum Requests/Second: {result.max_requests_per_second:.2f}")
        
        if result.system_metrics_at_break:
            print(f"\nSystem Metrics at Breaking Point:")
            for metric, value in result.system_metrics_at_break.items():
                if isinstance(value, float):
                    print(f"  {metric}: {value:.2f}")
                else:
                    print(f"  {metric}: {value}")
                    
        if result.errors_encountered:
            print(f"\nErrors Encountered ({len(result.errors_encountered)}):")
            for i, error in enumerate(result.errors_encountered[:10], 1):
                print(f"  {i}. {error}")
                
        if result.recommendations:
            print(f"\nRecommendations:")
            for i, rec in enumerate(result.recommendations, 1):
                print(f"  {i}. {rec}")
                
        print(f"{'='*70}\n")
        
    @staticmethod
    def save_results_json(result: StressTestResult, filename: str):
        """Save stress test results to JSON file"""
        with open(filename, 'w') as f:
            json.dump(asdict(result), f, indent=2, default=str)
            
    @staticmethod
    def generate_stress_report(results: List[StressTestResult]) -> str:
        """Generate comprehensive stress testing report"""
        report = []
        report.append("COMPREHENSIVE STRESS TESTING REPORT")
        report.append("=" * 60)
        report.append(f"Total Tests: {len(results)}")
        report.append(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        breaking_points = []
        for result in results:
            report.append(f"Test: {result.test_name}")
            report.append(f"  Duration: {result.duration_seconds:.2f}s")
            report.append(f"  Breaking Point: {'YES' if result.breaking_point_reached else 'NO'}")
            
            if result.breaking_point_reached:
                report.append(f"  Breaking Point: {result.breaking_point_metric} = {result.breaking_point_value}")
                report.append(f"  Recovery Time: {result.system_recovery_time:.2f}s")
                breaking_points.append({
                    'test': result.test_name,
                    'metric': result.breaking_point_metric,
                    'value': result.breaking_point_value
                })
                
            report.append(f"  Max Concurrent: {result.max_concurrent_requests}")
            report.append(f"  Max RPS: {result.max_requests_per_second:.2f}")
            report.append("")
            
        if breaking_points:
            report.append("SYSTEM BREAKING POINTS SUMMARY:")
            report.append("-" * 40)
            for bp in breaking_points:
                report.append(f"  {bp['test']}: {bp['metric']} = {bp['value']}")
            report.append("")
            
        report.append("OVERALL RECOMMENDATIONS:")
        report.append("-" * 30)
        all_recommendations = set()
        for result in results:
            all_recommendations.update(result.recommendations)
            
        for i, rec in enumerate(sorted(all_recommendations), 1):
            report.append(f"  {i}. {rec}")
            
        return "\n".join(report)

# Test execution functions
async def run_comprehensive_stress_tests():
    """Run comprehensive stress testing suite"""
    results = []
    
    async with StressTestRunner() as runner:
        stress_tests = TradingStressTests(runner)
        
        # Test 1: Connection Exhaustion
        result = await stress_tests.test_connection_exhaustion()
        results.append(result)
        StressTestReporter.print_results(result)
        
        # Test 2: Memory Exhaustion
        result = await stress_tests.test_memory_exhaustion()
        results.append(result)
        StressTestReporter.print_results(result)
        
        # Test 3: CPU Saturation
        result = await stress_tests.test_cpu_saturation()
        results.append(result)
        StressTestReporter.print_results(result)
        
        # Test 4: Rapid Burst Traffic
        result = await stress_tests.test_rapid_burst_traffic()
        results.append(result)
        StressTestReporter.print_results(result)
        
    # Generate comprehensive report
    report = StressTestReporter.generate_stress_report(results)
    print(report)
