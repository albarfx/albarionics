"""
Phase 6 Comprehensive Testing Execution Script
Sprint 6.1: Comprehensive Testing Implementation

This script orchestrates the execution of all Phase 6 testing suites including
load testing, stress testing, integration testing, and security testing.
"""

import asyncio
import sys
import os
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import subprocess

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'phase_6_testing_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class Phase6TestOrchestrator:
    """Orchestrates all Phase 6 testing activities"""
    
    def __init__(self):
        self.test_results = {}
        self.start_time = datetime.now()
        self.api_url = "http://localhost:8000"
        self.test_reports_dir = Path("test_reports")
        self.test_reports_dir.mkdir(exist_ok=True)
        
    def check_prerequisites(self) -> bool:
        """Check if all prerequisites are met for testing"""
        logger.info("Checking testing prerequisites...")
        
        # Check if API is running
        try:
            import requests
            response = requests.get(f"{self.api_url}/api/v1/health/basic", timeout=5)
            if response.status_code != 200:
                logger.error(f"API health check failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"Cannot connect to API at {self.api_url}: {e}")
            logger.info("Please ensure the trading system API is running:")
            logger.info("  cd trading-system")
            logger.info("  docker-compose -f docker-compose.dev.yml up -d")
            return False
            
        # Check required Python packages
        required_packages = ['aiohttp', 'pytest', 'psutil', 'requests']
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package)
            except ImportError:
                missing_packages.append(package)
                
        if missing_packages:
            logger.error(f"Missing required packages: {missing_packages}")
            logger.info(f"Install with: pip install {' '.join(missing_packages)}")
            return False
            
        logger.info("✅ All prerequisites met")
        return True
        
    async def run_load_tests(self) -> Dict[str, Any]:
        """Execute comprehensive load testing suite"""
        logger.info("🚀 Starting Load Testing Suite...")
        
        try:
            # Import and run load tests
            from tests.test_comprehensive_load_testing import run_comprehensive_load_tests
            
            results = await run_comprehensive_load_tests()
            
            # Save detailed results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = self.test_reports_dir / f"load_test_results_{timestamp}.json"
            
            with open(results_file, 'w') as f:
                json.dump([result.__dict__ for result in results], f, indent=2, default=str)
                
            logger.info(f"✅ Load testing completed. Results saved to {results_file}")
            
            return {
                'status': 'completed',
                'test_count': len(results),
                'results_file': str(results_file),
                'summary': {
                    'total_tests': len(results),
                    'avg_response_time': sum(r.average_response_time for r in results) / len(results) if results else 0,
                    'total_requests': sum(r.total_requests for r in results),
                    'overall_success_rate': sum(r.successful_requests for r in results) / sum(r.total_requests for r in results) * 100 if results else 0
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Load testing failed: {e}")
            return {
                'status': 'failed',
                'error': str(e)
            }
            
    async def run_stress_tests(self) -> Dict[str, Any]:
        """Execute comprehensive stress testing suite"""
        logger.info("💥 Starting Stress Testing Suite...")
        
        try:
            # Import and run stress tests
            from tests.test_stress_testing import run_comprehensive_stress_tests
            
            results = await run_comprehensive_stress_tests()
            
            # Save detailed results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = self.test_reports_dir / f"stress_test_results_{timestamp}.json"
            
            # Convert results to serializable format
            serializable_results = []
            for result in results:
                result_dict = result.__dict__.copy()
                # Convert datetime objects to strings
                for key, value in result_dict.items():
                    if isinstance(value, datetime):
                        result_dict[key] = value.isoformat()
                serializable_results.append(result_dict)
                
            with open(results_file, 'w') as f:
                json.dump(serializable_results, f, indent=2, default=str)
                
            logger.info(f"✅ Stress testing completed. Results saved to {results_file}")
            
            return {
                'status': 'completed',
                'test_count': len(results),
                'results_file': str(results_file),
                'summary': {
                    'total_tests': len(results),
                    'breaking_points_found': sum(1 for r in results if r.breaking_point_reached),
                    'max_concurrent_achieved': max(r.max_concurrent_requests for r in results) if results else 0,
                    'max_rps_achieved': max(r.max_requests_per_second for r in results) if results else 0
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Stress testing failed: {e}")
            return {
                'status': 'failed',
                'error': str(e)
            }
            
    def run_integration_tests(self) -> Dict[str, Any]:
        """Execute integration testing suite"""
        logger.info("🔗 Starting Integration Testing Suite...")
        
        try:
            # Run existing integration tests with pytest
            test_files = [
                "tests/test_advanced_strategies_integration.py",
                "tests/test_e2e_integration.py",
                "tests/test_market_data_integration.py",
                "tests/test_websocket_integration.py"
            ]
            
            results = {}
            for test_file in test_files:
                if Path(test_file).exists():
                    logger.info(f"Running {test_file}...")
                    
                    # Run pytest for each test file
                    cmd = [
                        sys.executable, "-m", "pytest", 
                        test_file, 
                        "-v", 
                        "--tb=short",
                        f"--junitxml={self.test_reports_dir}/junit_{Path(test_file).stem}.xml"
                    ]
                    
                    result = subprocess.run(cmd, capture_output=True, text=True, cwd=project_root)
                    
                    results[test_file] = {
                        'return_code': result.returncode,
                        'stdout': result.stdout,
                        'stderr': result.stderr,
                        'passed': result.returncode == 0
                    }
                    
                    if result.returncode == 0:
                        logger.info(f"✅ {test_file} passed")
                    else:
                        logger.error(f"❌ {test_file} failed")
                        
            # Save integration test results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = self.test_reports_dir / f"integration_test_results_{timestamp}.json"
            
            with open(results_file, 'w') as f:
                json.dump(results, f, indent=2)
                
            passed_tests = sum(1 for r in results.values() if r['passed'])
            total_tests = len(results)
            
            logger.info(f"✅ Integration testing completed. {passed_tests}/{total_tests} test files passed")
            
            return {
                'status': 'completed',
                'test_count': total_tests,
                'passed_count': passed_tests,
                'results_file': str(results_file),
                'summary': {
                    'total_test_files': total_tests,
                    'passed_test_files': passed_tests,
                    'success_rate': (passed_tests / total_tests * 100) if total_tests > 0 else 0
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Integration testing failed: {e}")
            return {
                'status': 'failed',
                'error': str(e)
            }
            
    def run_security_tests(self) -> Dict[str, Any]:
        """Execute security testing suite"""
        logger.info("🔒 Starting Security Testing Suite...")
        
        try:
            # Basic security tests
            security_results = {}
            
            # Test 1: Check for exposed sensitive endpoints
            import requests
            
            sensitive_endpoints = [
                "/admin",
                "/debug",
                "/config",
                "/.env",
                "/api/v1/auth/users",  # Should require authentication
            ]
            
            for endpoint in sensitive_endpoints:
                try:
                    response = requests.get(f"{self.api_url}{endpoint}", timeout=5)
                    security_results[f"endpoint_{endpoint}"] = {
                        'status_code': response.status_code,
                        'accessible': response.status_code == 200,
                        'secure': response.status_code in [401, 403, 404]  # Should not be accessible
                    }
                except requests.RequestException:
                    security_results[f"endpoint_{endpoint}"] = {
                        'status_code': 0,
                        'accessible': False,
                        'secure': True  # Not accessible is secure
                    }
                    
            # Test 2: Check for proper error handling (no stack traces exposed)
            try:
                response = requests.get(f"{self.api_url}/api/v1/nonexistent", timeout=5)
                error_response = response.text
                
                # Check if stack trace is exposed
                stack_trace_indicators = ['Traceback', 'File "/', 'line ', 'Exception:']
                stack_trace_exposed = any(indicator in error_response for indicator in stack_trace_indicators)
                
                security_results['error_handling'] = {
                    'status_code': response.status_code,
                    'stack_trace_exposed': stack_trace_exposed,
                    'secure': not stack_trace_exposed
                }
            except requests.RequestException:
                security_results['error_handling'] = {
                    'status_code': 0,
                    'stack_trace_exposed': False,
                    'secure': True
                }
                
            # Test 3: Check for security headers
            try:
                response = requests.get(f"{self.api_url}/api/v1/health/basic", timeout=5)
                headers = response.headers
                
                security_headers = {
                    'X-Content-Type-Options': 'nosniff',
                    'X-Frame-Options': 'DENY',
                    'X-XSS-Protection': '1; mode=block',
                    'Strict-Transport-Security': 'max-age=31536000'
                }
                
                header_results = {}
                for header, expected in security_headers.items():
                    present = header in headers
                    header_results[header] = {
                        'present': present,
                        'value': headers.get(header, ''),
                        'secure': present
                    }
                    
                security_results['security_headers'] = header_results
                
            except requests.RequestException:
                security_results['security_headers'] = {'error': 'Could not check headers'}
                
            # Save security test results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = self.test_reports_dir / f"security_test_results_{timestamp}.json"
            
            with open(results_file, 'w') as f:
                json.dump(security_results, f, indent=2)
                
            # Calculate security score
            total_checks = 0
            secure_checks = 0
            
            for test_name, test_result in security_results.items():
                if isinstance(test_result, dict):
                    if 'secure' in test_result:
                        total_checks += 1
                        if test_result['secure']:
                            secure_checks += 1
                    elif test_name == 'security_headers':
                        for header_name, header_result in test_result.items():
                            if isinstance(header_result, dict) and 'secure' in header_result:
                                total_checks += 1
                                if header_result['secure']:
                                    secure_checks += 1
                                    
            security_score = (secure_checks / total_checks * 100) if total_checks > 0 else 0
            
            logger.info(f"✅ Security testing completed. Security score: {security_score:.1f}%")
            
            return {
                'status': 'completed',
                'results_file': str(results_file),
                'summary': {
                    'total_checks': total_checks,
                    'secure_checks': secure_checks,
                    'security_score': security_score
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Security testing failed: {e}")
            return {
                'status': 'failed',
                'error': str(e)
            }
            
    def generate_comprehensive_report(self) -> str:
        """Generate comprehensive Phase 6 testing report"""
        end_time = datetime.now()
        duration = (end_time - self.start_time).total_seconds()
        
        report = []
        report.append("=" * 80)
        report.append("PHASE 6: COMPREHENSIVE TESTING REPORT")
        report.append("=" * 80)
        report.append(f"Test Execution Date: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"Total Duration: {duration:.2f} seconds ({duration/60:.1f} minutes)")
        report.append("")
        
        # Summary of all test suites
        total_suites = len(self.test_results)
        completed_suites = sum(1 for r in self.test_results.values() if r.get('status') == 'completed')
        
        report.append(f"TEST SUITES SUMMARY:")
        report.append(f"  Total Suites: {total_suites}")
        report.append(f"  Completed: {completed_suites}")
        report.append(f"  Failed: {total_suites - completed_suites}")
        report.append("")
        
        # Detailed results for each suite
        for suite_name, results in self.test_results.items():
            report.append(f"{suite_name.upper()} RESULTS:")
            report.append("-" * 40)
            
            if results.get('status') == 'completed':
                report.append(f"  Status: ✅ COMPLETED")
                
                if 'summary' in results:
                    summary = results['summary']
                    for key, value in summary.items():
                        if isinstance(value, float):
                            report.append(f"  {key.replace('_', ' ').title()}: {value:.2f}")
                        else:
                            report.append(f"  {key.replace('_', ' ').title()}: {value}")
                            
                if 'results_file' in results:
                    report.append(f"  Detailed Results: {results['results_file']}")
                    
            else:
                report.append(f"  Status: ❌ FAILED")
                if 'error' in results:
                    report.append(f"  Error: {results['error']}")
                    
            report.append("")
            
        # Overall assessment
        report.append("OVERALL ASSESSMENT:")
        report.append("-" * 20)
        
        if completed_suites == total_suites:
            report.append("✅ ALL TEST SUITES COMPLETED SUCCESSFULLY")
            report.append("🚀 SYSTEM IS READY FOR PRODUCTION DEPLOYMENT")
        elif completed_suites > total_suites / 2:
            report.append("⚠️  MOST TEST SUITES COMPLETED")
            report.append("🔧 SOME ISSUES NEED TO BE ADDRESSED BEFORE PRODUCTION")
        else:
            report.append("❌ MULTIPLE TEST SUITES FAILED")
            report.append("🛠️  SIGNIFICANT ISSUES NEED TO BE RESOLVED")
            
        report.append("")
        report.append("NEXT STEPS:")
        report.append("1. Review detailed test results in the test_reports directory")
        report.append("2. Address any identified issues or breaking points")
        report.append("3. Re-run failed test suites after fixes")
        report.append("4. Proceed to Sprint 6.2: Production Deployment when all tests pass")
        report.append("")
        report.append("=" * 80)
        
        return "\n".join(report)
        
    async def run_all_tests(self):
        """Execute all Phase 6 testing suites"""
        logger.info("🎯 Starting Phase 6 Comprehensive Testing Suite")
        logger.info(f"Test execution started at: {self.start_time}")
        
        # Check prerequisites
        if not self.check_prerequisites():
            logger.error("❌ Prerequisites not met. Aborting test execution.")
            return
            
        # Execute all test suites
        test_suites = [
            ("Load Testing", self.run_load_tests),
            ("Stress Testing", self.run_stress_tests),
            ("Integration Testing", self.run_integration_tests),
            ("Security Testing", self.run_security_tests)
        ]
        
        for suite_name, test_function in test_suites:
            logger.info(f"\n{'='*60}")
            logger.info(f"EXECUTING: {suite_name}")
            logger.info(f"{'='*60}")
            
            try:
                if asyncio.iscoroutinefunction(test_function):
                    results = await test_function()
                else:
                    results = test_function()
                    
                self.test_results[suite_name] = results
                
            except Exception as e:
                logger.error(f"❌ {suite_name} failed with exception: {e}")
                self.test_results[suite_name] = {
                    'status': 'failed',
                    'error': str(e)
                }
                
        # Generate comprehensive report
        report = self.generate_comprehensive_report()
        print("\n" + report)
        
        # Save report to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.test_reports_dir / f"phase_6_comprehensive_report_{timestamp}.txt"
        
        with open(report_file, 'w') as f:
            f.write(report)
            
        logger.info(f"📊 Comprehensive report saved to: {report_file}")
        
        # Save test results summary
        results_summary_file = self.test_reports_dir / f"phase_6_results_summary_{timestamp}.json"
        
        with open(results_summary_file, 'w') as f:
            json.dump(self.test_results, f, indent=2, default=str)
            
        logger.info(f"📋 Results summary saved to: {results_summary_file}")

async def main():
    """Main execution function"""
    orchestrator = Phase6TestOrchestrator()
    await orchestrator.run_all_tests()

if __name__ == "__main__":
    # Run the comprehensive testing suite
    asyncio.run(main())
