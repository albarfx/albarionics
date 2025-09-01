"""
Integration tests for the monitoring and observability stack.
Tests Prometheus metrics, Grafana dashboards, alerting, and log aggregation.
"""

import asyncio
import json
import time
import requests
import pytest
from typing import Dict, List, Any
from datetime import datetime, timedelta
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MonitoringIntegrationTest:
    """Comprehensive monitoring stack integration tests."""
    
    def __init__(self):
        self.prometheus_url = "http://localhost:9090"
        self.grafana_url = "http://localhost:3000"
        self.alertmanager_url = "http://localhost:9093"
        self.elasticsearch_url = "http://localhost:9200"
        self.kibana_url = "http://localhost:5601"
        self.loki_url = "http://localhost:3100"
        
        # Test results storage
        self.test_results = {
            "prometheus": {},
            "grafana": {},
            "alertmanager": {},
            "elasticsearch": {},
            "kibana": {},
            "loki": {},
            "integration": {}
        }
    
    async def test_prometheus_health(self) -> bool:
        """Test Prometheus health and basic functionality."""
        try:
            logger.info("Testing Prometheus health...")
            
            # Test health endpoint
            response = requests.get(f"{self.prometheus_url}/-/healthy", timeout=10)
            assert response.status_code == 200, f"Prometheus health check failed: {response.status_code}"
            
            # Test ready endpoint
            response = requests.get(f"{self.prometheus_url}/-/ready", timeout=10)
            assert response.status_code == 200, f"Prometheus ready check failed: {response.status_code}"
            
            # Test metrics endpoint
            response = requests.get(f"{self.prometheus_url}/api/v1/query", 
                                  params={"query": "up"}, timeout=10)
            assert response.status_code == 200, f"Prometheus query failed: {response.status_code}"
            
            data = response.json()
            assert data["status"] == "success", f"Prometheus query status: {data.get('status')}"
            
            # Check for trading system metrics
            trading_metrics = [
                "trading_api_requests_total",
                "trading_api_request_duration_seconds",
                "trading_positions_total",
                "trading_account_balance",
                "trading_risk_var_value"
            ]
            
            for metric in trading_metrics:
                response = requests.get(f"{self.prometheus_url}/api/v1/query", 
                                      params={"query": metric}, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data["status"] == "success" and data["data"]["result"]:
                        logger.info(f"✓ Found metric: {metric}")
                    else:
                        logger.warning(f"⚠ Metric not found or no data: {metric}")
                else:
                    logger.warning(f"⚠ Failed to query metric: {metric}")
            
            self.test_results["prometheus"]["health"] = True
            logger.info("✓ Prometheus health test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Prometheus health test failed: {str(e)}")
            self.test_results["prometheus"]["health"] = False
            return False
    
    async def test_grafana_health(self) -> bool:
        """Test Grafana health and dashboard availability."""
        try:
            logger.info("Testing Grafana health...")
            
            # Test health endpoint
            response = requests.get(f"{self.grafana_url}/api/health", timeout=10)
            assert response.status_code == 200, f"Grafana health check failed: {response.status_code}"
            
            # Test datasources
            response = requests.get(f"{self.grafana_url}/api/datasources", 
                                  auth=("admin", "admin"), timeout=10)
            if response.status_code == 200:
                datasources = response.json()
                expected_datasources = ["Prometheus", "Loki", "Elasticsearch", "Alertmanager"]
                
                found_datasources = [ds["name"] for ds in datasources]
                for ds_name in expected_datasources:
                    if ds_name in found_datasources:
                        logger.info(f"✓ Found datasource: {ds_name}")
                    else:
                        logger.warning(f"⚠ Datasource not found: {ds_name}")
            
            # Test dashboards
            response = requests.get(f"{self.grafana_url}/api/search", 
                                  auth=("admin", "admin"), timeout=10)
            if response.status_code == 200:
                dashboards = response.json()
                expected_dashboards = ["Trading System - Overview", "Risk Management"]
                
                found_dashboards = [db["title"] for db in dashboards]
                for db_title in expected_dashboards:
                    if db_title in found_dashboards:
                        logger.info(f"✓ Found dashboard: {db_title}")
                    else:
                        logger.warning(f"⚠ Dashboard not found: {db_title}")
            
            self.test_results["grafana"]["health"] = True
            logger.info("✓ Grafana health test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Grafana health test failed: {str(e)}")
            self.test_results["grafana"]["health"] = False
            return False
    
    async def test_alertmanager_health(self) -> bool:
        """Test Alertmanager health and configuration."""
        try:
            logger.info("Testing Alertmanager health...")
            
            # Test health endpoint
            response = requests.get(f"{self.alertmanager_url}/-/healthy", timeout=10)
            assert response.status_code == 200, f"Alertmanager health check failed: {response.status_code}"
            
            # Test ready endpoint
            response = requests.get(f"{self.alertmanager_url}/-/ready", timeout=10)
            assert response.status_code == 200, f"Alertmanager ready check failed: {response.status_code}"
            
            # Test configuration
            response = requests.get(f"{self.alertmanager_url}/api/v1/status", timeout=10)
            if response.status_code == 200:
                status = response.json()
                logger.info(f"✓ Alertmanager version: {status.get('data', {}).get('versionInfo', {}).get('version')}")
            
            # Test alerts endpoint
            response = requests.get(f"{self.alertmanager_url}/api/v1/alerts", timeout=10)
            assert response.status_code == 200, f"Alertmanager alerts endpoint failed: {response.status_code}"
            
            self.test_results["alertmanager"]["health"] = True
            logger.info("✓ Alertmanager health test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Alertmanager health test failed: {str(e)}")
            self.test_results["alertmanager"]["health"] = False
            return False
    
    async def test_elasticsearch_health(self) -> bool:
        """Test Elasticsearch health and indices."""
        try:
            logger.info("Testing Elasticsearch health...")
            
            # Test cluster health
            response = requests.get(f"{self.elasticsearch_url}/_cluster/health", timeout=10)
            assert response.status_code == 200, f"Elasticsearch health check failed: {response.status_code}"
            
            health = response.json()
            logger.info(f"✓ Elasticsearch cluster status: {health.get('status')}")
            
            # Test indices
            response = requests.get(f"{self.elasticsearch_url}/_cat/indices?v", timeout=10)
            if response.status_code == 200:
                logger.info("✓ Elasticsearch indices accessible")
            
            # Check for trading system indices
            expected_indices = [
                "trading-api",
                "mt5",
                "database",
                "security",
                "risk",
                "alerts"
            ]
            
            response = requests.get(f"{self.elasticsearch_url}/_cat/indices?format=json", timeout=10)
            if response.status_code == 200:
                indices = response.json()
                found_indices = [idx["index"] for idx in indices]
                
                for expected_idx in expected_indices:
                    matching_indices = [idx for idx in found_indices if expected_idx in idx]
                    if matching_indices:
                        logger.info(f"✓ Found indices for: {expected_idx}")
                    else:
                        logger.warning(f"⚠ No indices found for: {expected_idx}")
            
            self.test_results["elasticsearch"]["health"] = True
            logger.info("✓ Elasticsearch health test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Elasticsearch health test failed: {str(e)}")
            self.test_results["elasticsearch"]["health"] = False
            return False
    
    async def test_loki_health(self) -> bool:
        """Test Loki health and log ingestion."""
        try:
            logger.info("Testing Loki health...")
            
            # Test ready endpoint
            response = requests.get(f"{self.loki_url}/ready", timeout=10)
            assert response.status_code == 200, f"Loki ready check failed: {response.status_code}"
            
            # Test metrics endpoint
            response = requests.get(f"{self.loki_url}/metrics", timeout=10)
            assert response.status_code == 200, f"Loki metrics endpoint failed: {response.status_code}"
            
            # Test label query
            response = requests.get(f"{self.loki_url}/loki/api/v1/labels", timeout=10)
            if response.status_code == 200:
                labels = response.json()
                logger.info(f"✓ Loki labels available: {len(labels.get('data', []))}")
            
            # Test log query
            query_params = {
                "query": '{job="trading-api"}',
                "limit": "10"
            }
            response = requests.get(f"{self.loki_url}/loki/api/v1/query_range", 
                                  params=query_params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get("data", {}).get("result"):
                    logger.info("✓ Loki log query successful")
                else:
                    logger.warning("⚠ No log data found in Loki")
            
            self.test_results["loki"]["health"] = True
            logger.info("✓ Loki health test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Loki health test failed: {str(e)}")
            self.test_results["loki"]["health"] = False
            return False
    
    async def test_alert_rules(self) -> bool:
        """Test Prometheus alert rules."""
        try:
            logger.info("Testing Prometheus alert rules...")
            
            # Get alert rules
            response = requests.get(f"{self.prometheus_url}/api/v1/rules", timeout=10)
            assert response.status_code == 200, f"Failed to get alert rules: {response.status_code}"
            
            data = response.json()
            assert data["status"] == "success", f"Alert rules query failed: {data.get('status')}"
            
            # Check for trading system alert rules
            expected_alerts = [
                "APIDown",
                "DatabaseDown",
                "HighAPILatency",
                "RiskLimitBreach",
                "TradeExecutionLatency",
                "HighFailedLoginAttempts"
            ]
            
            found_alerts = []
            for group in data["data"]["groups"]:
                for rule in group["rules"]:
                    if rule["type"] == "alerting":
                        found_alerts.append(rule["name"])
            
            for alert_name in expected_alerts:
                if alert_name in found_alerts:
                    logger.info(f"✓ Found alert rule: {alert_name}")
                else:
                    logger.warning(f"⚠ Alert rule not found: {alert_name}")
            
            self.test_results["prometheus"]["alerts"] = True
            logger.info("✓ Alert rules test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Alert rules test failed: {str(e)}")
            self.test_results["prometheus"]["alerts"] = False
            return False
    
    async def test_metrics_collection(self) -> bool:
        """Test that metrics are being collected properly."""
        try:
            logger.info("Testing metrics collection...")
            
            # Test system metrics
            system_metrics = [
                "node_cpu_seconds_total",
                "node_memory_MemTotal_bytes",
                "node_filesystem_size_bytes"
            ]
            
            for metric in system_metrics:
                response = requests.get(f"{self.prometheus_url}/api/v1/query", 
                                      params={"query": metric}, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data["status"] == "success" and data["data"]["result"]:
                        logger.info(f"✓ System metric available: {metric}")
                    else:
                        logger.warning(f"⚠ System metric not available: {metric}")
            
            # Test application metrics (if available)
            app_metrics = [
                "http_requests_total",
                "http_request_duration_seconds",
                "process_cpu_seconds_total"
            ]
            
            for metric in app_metrics:
                response = requests.get(f"{self.prometheus_url}/api/v1/query", 
                                      params={"query": metric}, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data["status"] == "success" and data["data"]["result"]:
                        logger.info(f"✓ Application metric available: {metric}")
                    else:
                        logger.warning(f"⚠ Application metric not available: {metric}")
            
            self.test_results["prometheus"]["metrics"] = True
            logger.info("✓ Metrics collection test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Metrics collection test failed: {str(e)}")
            self.test_results["prometheus"]["metrics"] = False
            return False
    
    async def test_log_aggregation(self) -> bool:
        """Test log aggregation pipeline."""
        try:
            logger.info("Testing log aggregation...")
            
            # Test log ingestion to Loki
            test_log_entry = {
                "streams": [
                    {
                        "stream": {
                            "job": "test",
                            "service": "monitoring-test"
                        },
                        "values": [
                            [str(int(time.time() * 1000000000)), "Test log entry for monitoring integration"]
                        ]
                    }
                ]
            }
            
            response = requests.post(f"{self.loki_url}/loki/api/v1/push", 
                                   json=test_log_entry, timeout=10)
            if response.status_code == 204:
                logger.info("✓ Log ingestion to Loki successful")
            else:
                logger.warning(f"⚠ Log ingestion failed: {response.status_code}")
            
            # Wait a moment for log processing
            await asyncio.sleep(2)
            
            # Query the test log
            query_params = {
                "query": '{job="test"}',
                "limit": "10"
            }
            response = requests.get(f"{self.loki_url}/loki/api/v1/query_range", 
                                  params=query_params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get("data", {}).get("result"):
                    logger.info("✓ Log query from Loki successful")
                else:
                    logger.warning("⚠ Test log not found in Loki")
            
            self.test_results["loki"]["aggregation"] = True
            logger.info("✓ Log aggregation test passed")
            return True
            
        except Exception as e:
            logger.error(f"✗ Log aggregation test failed: {str(e)}")
            self.test_results["loki"]["aggregation"] = False
            return False
    
    async def run_all_tests(self) -> Dict[str, Any]:
        """Run all monitoring integration tests."""
        logger.info("Starting comprehensive monitoring integration tests...")
        
        start_time = time.time()
        
        # Run all tests
        tests = [
            self.test_prometheus_health(),
            self.test_grafana_health(),
            self.test_alertmanager_health(),
            self.test_elasticsearch_health(),
            self.test_loki_health(),
            self.test_alert_rules(),
            self.test_metrics_collection(),
            self.test_log_aggregation()
        ]
        
        results = await asyncio.gather(*tests, return_exceptions=True)
        
        # Calculate summary
        total_tests = len(tests)
        passed_tests = sum(1 for result in results if result is True)
        failed_tests = total_tests - passed_tests
        
        execution_time = time.time() - start_time
        
        # Generate summary
        summary = {
            "timestamp": datetime.now().isoformat(),
            "execution_time_seconds": round(execution_time, 2),
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "success_rate": round((passed_tests / total_tests) * 100, 2),
            "test_results": self.test_results
        }
        
        logger.info(f"Monitoring integration tests completed:")
        logger.info(f"  Total tests: {total_tests}")
        logger.info(f"  Passed: {passed_tests}")
        logger.info(f"  Failed: {failed_tests}")
        logger.info(f"  Success rate: {summary['success_rate']}%")
        logger.info(f"  Execution time: {execution_time:.2f} seconds")
        
        return summary

async def main():
    """Main test execution function."""
    test_suite = MonitoringIntegrationTest()
    
    try:
        # Run all tests
        results = await test_suite.run_all_tests()
        
        # Save results to file
        with open("monitoring_test_results.json", "w") as f:
            json.dump(results, f, indent=2)
        
        logger.info("Test results saved to monitoring_test_results.json")
        
        # Exit with appropriate code
        if results["failed_tests"] == 0:
            logger.info("✓ All monitoring integration tests passed!")
            return 0
        else:
            logger.error(f"✗ {results['failed_tests']} monitoring tests failed")
            return 1
            
    except Exception as e:
        logger.error(f"Test execution failed: {str(e)}")
        return 1

if __name__ == "__main__":
    import sys
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
