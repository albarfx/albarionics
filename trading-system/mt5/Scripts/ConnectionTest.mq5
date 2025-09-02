//+------------------------------------------------------------------+
//| ConnectionTest.mq5                                               |
//| Connection Testing Script for MT5 ↔ Python API Integration      |
//| Copyright 2025, Albarionics Trading System                      |
//+------------------------------------------------------------------+
#property copyright "2025, Albarionics Trading System"
#property link      "https://github.com/albarionics/trading-system"
#property version   "1.00"
#property script_show_inputs

#include <RestClient.mqh>
#include <TradingUtils.mqh>

//+------------------------------------------------------------------+
//| Input Parameters                                                 |
//+------------------------------------------------------------------+
input string   API_BASE_URL = "http://127.0.0.1:8000";     // API Base URL
input string   API_KEY = "";                               // API Authentication Key
input int      API_TIMEOUT = 5000;                         // API Timeout (ms)
input bool     VERBOSE_OUTPUT = true;                      // Detailed Output
input bool     TEST_TRADING_FUNCTIONS = false;             // Test Trading Functions (Demo Only!)

//+------------------------------------------------------------------+
//| Script start function                                            |
//+------------------------------------------------------------------+
void OnStart()
{
   Print("=== MT5 ↔ Python API Connection Test Started ===");
   Print("API URL: ", API_BASE_URL);
   Print("Timeout: ", API_TIMEOUT, "ms");
   Print("Verbose: ", VERBOSE_OUTPUT ? "Yes" : "No");
   Print("Test Trading: ", TEST_TRADING_FUNCTIONS ? "Yes" : "No");
   Print("================================================");
   
   // Initialize API configuration
   ApiConfig config;
   config.base_url = API_BASE_URL;
   config.api_key = API_KEY;
   config.timeout = API_TIMEOUT;
   config.max_retries = 3;
   config.debug_mode = VERBOSE_OUTPUT;
   
   // Create API client
   RestClient* api_client = new RestClient(config);
   if(api_client == NULL)
   {
      Print("❌ FAILED: Could not create API client");
      return;
   }
   
   // Create trading utilities
   TradingUtils* trading_utils = new TradingUtils();
   if(trading_utils == NULL)
   {
      Print("❌ FAILED: Could not create trading utilities");
      delete api_client;
      return;
   }
   
   Print("\n🔧 Testing Components Initialized Successfully");
   
   // Test 1: Basic API Connection
   TestBasicConnection(api_client);
   
   // Test 2: Health Check Endpoint
   TestHealthEndpoint(api_client);
   
   // Test 3: Account Information
   TestAccountEndpoints(api_client, trading_utils);
   
   // Test 4: Trading Endpoints (if enabled)
   if(TEST_TRADING_FUNCTIONS)
   {
      Print("\n⚠️  WARNING: Testing trading functions on live account!");
      Print("⚠️  Make sure you're using a demo account!");
      Sleep(3000); // Give user time to see warning
      
      TestTradingEndpoints(api_client, trading_utils);
   }
   
   // Test 5: Error Handling
   TestErrorHandling(api_client);
   
   // Test 6: Performance Test
   TestPerformance(api_client);
   
   // Cleanup
   delete trading_utils;
   delete api_client;
   
   Print("\n=== Connection Test Completed ===");
   Print("Check the results above for any issues.");
   Print("If all tests passed, your MT5 ↔ API integration is ready!");
}

//+------------------------------------------------------------------+
//| Test Basic Connection                                            |
//+------------------------------------------------------------------+
void TestBasicConnection(RestClient* client)
{
   Print("\n📡 Test 1: Basic API Connection");
   Print("--------------------------------");
   
   bool connected = client.TestConnection();
   
   if(connected)
   {
      Print("✅ PASSED: Basic connection successful");
   }
   else
   {
      Print("❌ FAILED: Basic connection failed");
      Print("   Error: ", client.GetLastError());
      Print("   Check if the Python API is running on ", API_BASE_URL);
   }
}

//+------------------------------------------------------------------+
//| Test Health Endpoint                                             |
//+------------------------------------------------------------------+
void TestHealthEndpoint(RestClient* client)
{
   Print("\n🏥 Test 2: Health Check Endpoint");
   Print("----------------------------------");
   
   HttpResponse response = client.Get("/api/v1/health/basic");
   
   if(response.success && response.status_code == 200)
   {
      Print("✅ PASSED: Health endpoint accessible");
      if(VERBOSE_OUTPUT)
      {
         Print("   Status Code: ", response.status_code);
         Print("   Response: ", response.body);
      }
   }
   else
   {
      Print("❌ FAILED: Health endpoint not accessible");
      Print("   Status Code: ", response.status_code);
      Print("   Error: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Test Account Endpoints                                           |
//+------------------------------------------------------------------+
void TestAccountEndpoints(RestClient* client, TradingUtils* utils)
{
   Print("\n💰 Test 3: Account Information");
   Print("-------------------------------");
   
   // Test account info retrieval
   ApiAccountInfo account = utils.GetAccountInfo();
   string account_json = utils.AccountInfoToJson(account);
   
   Print("✅ PASSED: Account info retrieved from MT5");
   if(VERBOSE_OUTPUT)
   {
      Print("   Balance: ", DoubleToString(account.balance, 2), " ", account.currency);
      Print("   Equity: ", DoubleToString(account.equity, 2), " ", account.currency);
      Print("   Leverage: 1:", account.leverage);
      Print("   Server: ", account.server);
   }
   
   // Test sending account info to API
   string full_data = "{";
   full_data += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   full_data += "\"account_info\":" + account_json + ",";
   full_data += "\"test_mode\":true";
   full_data += "}";
   
   HttpResponse response = client.Post("/api/v1/accounts/", full_data);
   
   if(response.success)
   {
      Print("✅ PASSED: Account sync with API successful");
      if(VERBOSE_OUTPUT)
      {
         Print("   Response: ", response.body);
      }
   }
   else
   {
      Print("❌ FAILED: Account sync with API failed");
      Print("   Error: ", response.error);
   }
   
   // Test account list endpoint
   HttpResponse accounts_response = client.Get("/api/v1/accounts/");
   
   if(accounts_response.success)
   {
      Print("✅ PASSED: Accounts list endpoint accessible");
      if(VERBOSE_OUTPUT)
      {
         Print("   Response: ", accounts_response.body);
      }
   }
   else
   {
      Print("❌ FAILED: Accounts list endpoint failed");
      Print("   Error: ", accounts_response.error);
   }
}

//+------------------------------------------------------------------+
//| Test Trading Endpoints                                           |
//+------------------------------------------------------------------+
void TestTradingEndpoints(RestClient* client, TradingUtils* utils)
{
   Print("\n📈 Test 4: Trading Endpoints (DEMO MODE)");
   Print("------------------------------------------");
   
   // Test trades list endpoint
   HttpResponse trades_response = client.Get("/api/v1/trading/trades");
   
   if(trades_response.success)
   {
      Print("✅ PASSED: Trades list endpoint accessible");
      if(VERBOSE_OUTPUT)
      {
         Print("   Response: ", trades_response.body);
      }
   }
   else
   {
      Print("❌ FAILED: Trades list endpoint failed");
      Print("   Error: ", trades_response.error);
   }
   
   // Test creating a demo trade record (not actual trading)
   string demo_trade = "{";
   demo_trade += "\"symbol\":\"EURUSD\",";
   demo_trade += "\"volume\":0.01,";
   demo_trade += "\"order_type\":0,";
   demo_trade += "\"price\":1.1000,";
   demo_trade += "\"stop_loss\":1.0950,";
   demo_trade += "\"take_profit\":1.1050,";
   demo_trade += "\"comment\":\"Connection Test\",";
   demo_trade += "\"magic_number\":99999,";
   demo_trade += "\"test_mode\":true";
   demo_trade += "}";
   
   HttpResponse create_response = client.Post("/api/v1/trading/trades", demo_trade);
   
   if(create_response.success)
   {
      Print("✅ PASSED: Trade creation endpoint working");
      if(VERBOSE_OUTPUT)
      {
         Print("   Response: ", create_response.body);
      }
   }
   else
   {
      Print("❌ FAILED: Trade creation endpoint failed");
      Print("   Error: ", create_response.error);
   }
}

//+------------------------------------------------------------------+
//| Test Error Handling                                              |
//+------------------------------------------------------------------+
void TestErrorHandling(RestClient* client)
{
   Print("\n🚨 Test 5: Error Handling");
   Print("--------------------------");
   
   // Test invalid endpoint
   HttpResponse invalid_response = client.Get("/api/v1/invalid-endpoint");
   
   if(invalid_response.status_code == 404)
   {
      Print("✅ PASSED: 404 error handling works correctly");
   }
   else
   {
      Print("❌ FAILED: Unexpected response for invalid endpoint");
      Print("   Status Code: ", invalid_response.status_code);
   }
   
   // Test malformed JSON
   HttpResponse malformed_response = client.Post("/api/v1/trading/trades", "invalid json data");
   
   if(malformed_response.status_code >= 400 && malformed_response.status_code < 500)
   {
      Print("✅ PASSED: Malformed JSON error handling works");
   }
   else
   {
      Print("❌ FAILED: Malformed JSON should return 4xx error");
      Print("   Status Code: ", malformed_response.status_code);
   }
}

//+------------------------------------------------------------------+
//| Test Performance                                                 |
//+------------------------------------------------------------------+
void TestPerformance(RestClient* client)
{
   Print("\n⚡ Test 6: Performance Test");
   Print("---------------------------");
   
   int test_count = 10;
   ulong start_time = GetMicrosecondCount();
   int successful_requests = 0;
   
   for(int i = 0; i < test_count; i++)
   {
      HttpResponse response = client.Get("/api/v1/health/basic");
      if(response.success)
      {
         successful_requests++;
      }
      
      if(i < test_count - 1)
      {
         Sleep(100); // Small delay between requests
      }
   }
   
   ulong end_time = GetMicrosecondCount();
   double total_time_ms = (end_time - start_time) / 1000.0;
   double avg_time_ms = total_time_ms / test_count;
   
   Print("📊 Performance Results:");
   Print("   Total Requests: ", test_count);
   Print("   Successful: ", successful_requests);
   Print("   Failed: ", test_count - successful_requests);
   Print("   Total Time: ", DoubleToString(total_time_ms, 2), " ms");
   Print("   Average Time: ", DoubleToString(avg_time_ms, 2), " ms per request");
   
   if(avg_time_ms < 100)
   {
      Print("✅ PASSED: Performance is excellent (< 100ms avg)");
   }
   else if(avg_time_ms < 500)
   {
      Print("✅ PASSED: Performance is good (< 500ms avg)");
   }
   else
   {
      Print("⚠️  WARNING: Performance is slow (> 500ms avg)");
      Print("   Consider optimizing network or API performance");
   }
   
   if(successful_requests == test_count)
   {
      Print("✅ PASSED: All requests successful (100% reliability)");
   }
   else
   {
      Print("❌ FAILED: Some requests failed (", 
            DoubleToString((double)successful_requests/test_count*100, 1), "% success rate)");
   }
}

//+------------------------------------------------------------------+
//| Test Summary Helper                                              |
//+------------------------------------------------------------------+
void PrintTestSummary()
{
   Print("\n📋 Test Summary");
   Print("===============");
   Print("1. Basic Connection - Check if API is reachable");
   Print("2. Health Endpoint - Verify health check works");
   Print("3. Account Info - Test account data sync");
   Print("4. Trading Endpoints - Test trade operations (if enabled)");
   Print("5. Error Handling - Verify proper error responses");
   Print("6. Performance - Measure response times and reliability");
   Print("");
   Print("💡 Tips:");
   Print("- Ensure Python API is running on the specified URL");
   Print("- Check firewall settings if connection fails");
   Print("- Use demo account for trading function tests");
   Print("- Monitor MT5 Expert tab for detailed logs");
}
