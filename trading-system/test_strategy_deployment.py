#!/usr/bin/env python3
"""
Test script to debug strategy deployment issues
"""

import requests
import json
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_strategy_deployment():
    """Test strategy deployment and capture detailed errors"""
    
    url = "http://localhost:8000/api/v1/advanced-strategies/strategies"
    
    payload = {
        "name": "test_market_maker",
        "strategy_type": "market_making",
        "symbols": ["EURUSD"],
        "timeframes": ["M1"],
        "parameters": {
            "spread_threshold": 0.0001,
            "position_size": 0.01,
            "max_positions": 2,
            "risk_per_trade": 0.02
        }
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    try:
        logger.info("Making POST request to create strategy...")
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
            logger.error(f"Strategy deployment failed with status {response.status_code}")
            return False
        else:
            logger.info("Strategy deployment successful!")
            return True
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return False

if __name__ == "__main__":
    print("Testing strategy deployment...")
    success = test_strategy_deployment()
    print(f"Test result: {'SUCCESS' if success else 'FAILED'}")
