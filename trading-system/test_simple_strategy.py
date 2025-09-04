#!/usr/bin/env python3
"""
Test script to test simple strategy deployment without ML
"""

import requests
import json
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_simple_strategy_deployment():
    """Test simple strategy deployment without ML"""
    
    url = "http://localhost:8000/api/v1/advanced-strategies/strategies"
    
    # Create a simple strategy that doesn't use ML
    payload = {
        "name": "test_simple_strategy",
        "strategy_type": "mean_reversion",  # Try mean reversion instead
        "symbols": ["EURUSD"],
        "timeframes": ["M1"],
        "parameters": {
            "lookback_period": 20,
            "entry_threshold": 2.0,
            "exit_threshold": 0.5,
            "position_size": 0.01,
            "max_positions": 1,
            "risk_per_trade": 0.02
        }
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    try:
        logger.info("Making POST request to create simple strategy...")
        logger.info(f"URL: {url}")
        logger.info(f"Payload: {json.dumps(payload, indent=2)}")
        
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        
        logger.info(f"Response Status Code: {response.status_code}")
        logger.info(f"Response Headers: {dict(response.headers)}")
        
        try:
            response_json = response.json()
            logger.info(f"Response JSON: {json.dumps(response_json, indent=2)}")
        except:
            logger.info(f"Response Text: {response.text}")
        
        if response.status_code != 200:
            logger.error(f"Simple strategy deployment failed with status {response.status_code}")
            return False
        else:
            logger.info("Simple strategy deployment successful!")
            return True
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return False

if __name__ == "__main__":
    print("Testing simple strategy deployment...")
    success = test_simple_strategy_deployment()
    print(f"Test result: {'SUCCESS' if success else 'FAILED'}")
