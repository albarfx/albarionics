//+------------------------------------------------------------------+
//| TradingBot.mq5                                                   |
//| Main Expert Advisor for MT5 ↔ Python API Communication          |
//| Copyright 2025, Albarionics Trading System                      |
//+------------------------------------------------------------------+
#property copyright "2025, Albarionics Trading System"
#property link      "https://github.com/albarionics/trading-system"
#property version   "1.00"
#property strict

#include <RestClient.mqh>
#include <TradingUtils.mqh>

//+------------------------------------------------------------------+
//| Input Parameters                                                 |
//+------------------------------------------------------------------+
input string   API_BASE_URL = "http://127.0.0.1:8000";     // API Base URL
input string   API_KEY = "";                               // API Authentication Key
input int      API_TIMEOUT = 5000;                         // API Timeout (ms)
input int      HEARTBEAT_INTERVAL = 30;                    // Heartbeat interval (seconds)
input int      MAGIC_NUMBER = 12345;                       // Magic Number
input bool     DEBUG_MODE = true;                          // Enable Debug Logging
input double   MAX_RISK_PERCENT = 2.0;                     // Maximum Risk Per Trade (%)
input int      MAX_POSITIONS = 5;                          // Maximum Open Positions

//+------------------------------------------------------------------+
//| Global Variables                                                 |
//+------------------------------------------------------------------+
RestClient*       g_api_client;                            // API client instance
TradingUtils*     g_trading_utils;                         // Trading utilities instance
datetime          g_last_heartbeat;                        // Last heartbeat timestamp
bool              g_api_connected;                         // API connection status
int               g_error_count;                           // Consecutive error count
string            g_last_error;                            // Last error message

//+------------------------------------------------------------------+
//| Expert initialization function                                   |
//+------------------------------------------------------------------+
int OnInit()
{
   Print("TradingBot EA starting initialization...");
   
   // Initialize API configuration
   ApiConfig config;
   config.base_url = API_BASE_URL;
   config.api_key = API_KEY;
   config.timeout = API_TIMEOUT;
   config.max_retries = 3;
   config.debug_mode = DEBUG_MODE;
   
   // Create API client
   g_api_client = new RestClient(config);
   if(g_api_client == NULL)
   {
      Print("ERROR: Failed to create API client");
      return INIT_FAILED;
   }
   
   // Create trading utilities
   g_trading_utils = new TradingUtils();
   if(g_trading_utils == NULL)
   {
      Print("ERROR: Failed to create trading utilities");
      delete g_api_client;
      return INIT_FAILED;
   }
   
   // Initialize global variables
   g_last_heartbeat = 0;
   g_api_connected = false;
   g_error_count = 0;
   g_last_error = "";
   
   // Test API connection
   if(!TestApiConnection())
   {
      Print("WARNING: API connection test failed - EA will continue but may not function properly");
   }
   
   // Send initial account information
   SendAccountInfo();
   
   // Set up timer for heartbeat
   EventSetTimer(HEARTBEAT_INTERVAL);
   
   Print("TradingBot EA initialized successfully");
   Print("API URL: ", API_BASE_URL);
   Print("Magic Number: ", IntegerToString(MAGIC_NUMBER));
   Print("Max Risk: ", DoubleToString(MAX_RISK_PERCENT, 1), "%");
   Print("Max Positions: ", IntegerToString(MAX_POSITIONS));
   
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//| Expert deinitialization function                                |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   Print("TradingBot EA shutting down. Reason: ", reason);
   
   // Send shutdown notification to API
   SendShutdownNotification(reason);
   
   // Clean up timer
   EventKillTimer();
   
   // Clean up objects
   if(g_api_client != NULL)
   {
      delete g_api_client;
      g_api_client = NULL;
   }
   
   if(g_trading_utils != NULL)
   {
      delete g_trading_utils;
      g_trading_utils = NULL;
   }
   
   Print("TradingBot EA shutdown complete");
}

//+------------------------------------------------------------------+
//| Expert tick function                                             |
//+------------------------------------------------------------------+
void OnTick()
{
   // Check API connection status
   if(!g_api_connected && TimeCurrent() - g_last_heartbeat > HEARTBEAT_INTERVAL * 2)
   {
      if(DEBUG_MODE)
         Print("Attempting to reconnect to API...");
      
      TestApiConnection();
   }
   
   // Process any pending API requests
   ProcessApiRequests();
   
   // Monitor positions and send updates
   MonitorPositions();
}

//+------------------------------------------------------------------+
//| Timer function                                                   |
//+------------------------------------------------------------------+
void OnTimer()
{
   // Send heartbeat to API
   SendHeartbeat();
   
   // Send account information update
   SendAccountInfo();
   
   // Check for API commands
   CheckApiCommands();
}

//+------------------------------------------------------------------+
//| Trade transaction function                                       |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction& trans,
                       const MqlTradeRequest& request,
                       const MqlTradeResult& result)
{
   // Send trade transaction to API
   SendTradeTransaction(trans, request, result);
}

//+------------------------------------------------------------------+
//| Test API Connection                                              |
//+------------------------------------------------------------------+
bool TestApiConnection()
{
   if(g_api_client == NULL)
      return false;
   
   bool connected = g_api_client.TestConnection();
   
   if(connected)
   {
      g_api_connected = true;
      g_error_count = 0;
      g_last_error = "";
      
      if(DEBUG_MODE)
         Print("API connection successful");
   }
   else
   {
      g_api_connected = false;
      g_error_count++;
      g_last_error = g_api_client.GetLastError();
      
      Print("API connection failed: ", g_last_error);
   }
   
   return connected;
}

//+------------------------------------------------------------------+
//| Send Heartbeat                                                   |
//+------------------------------------------------------------------+
void SendHeartbeat()
{
   if(g_api_client == NULL || !g_api_connected)
      return;
   
   string heartbeat_data = "{";
   heartbeat_data += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   heartbeat_data += "\"account\":" + IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) + ",";
   heartbeat_data += "\"server\":\"" + AccountInfoString(ACCOUNT_SERVER) + "\",";
   heartbeat_data += "\"terminal\":\"" + TerminalInfoString(TERMINAL_NAME) + "\",";
   heartbeat_data += "\"ea_version\":\"1.00\",";
   heartbeat_data += "\"positions_count\":" + IntegerToString(PositionsTotal()) + ",";
   heartbeat_data += "\"orders_count\":" + IntegerToString(OrdersTotal());
   heartbeat_data += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/health/basic", heartbeat_data);
   
   if(response.success)
   {
      g_last_heartbeat = TimeCurrent();
      g_error_count = 0;
      
      if(DEBUG_MODE)
         Print("Heartbeat sent successfully");
   }
   else
   {
      g_error_count++;
      g_last_error = response.error;
      
      if(g_error_count > 3)
      {
         g_api_connected = false;
         Print("Lost API connection after ", IntegerToString(g_error_count), " failed heartbeats");
      }
   }
}

//+------------------------------------------------------------------+
//| Send Account Information                                         |
//+------------------------------------------------------------------+
void SendAccountInfo()
{
   if(g_api_client == NULL || g_trading_utils == NULL)
      return;
   
   ApiAccountInfo account = g_trading_utils.GetAccountInfo();
   string account_json = g_trading_utils.AccountInfoToJson(account);
   
   // Add additional metadata
   string full_data = "{";
   full_data += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   full_data += "\"account_info\":" + account_json + ",";
   full_data += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
   full_data += "\"positions_count\":" + IntegerToString(PositionsTotal()) + ",";
   full_data += "\"orders_count\":" + IntegerToString(OrdersTotal());
   full_data += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/accounts/", full_data);
   
   if(response.success)
   {
      if(DEBUG_MODE)
         Print("Account info synchronized successfully");
   }
   else
   {
      Print("Failed to sync account info: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Process API Requests                                             |
//+------------------------------------------------------------------+
void ProcessApiRequests()
{
   if(g_api_client == NULL || !g_api_connected)
      return;
   
   // Check for pending trade execution requests in queue
   string queue_url = "/api/v1/trading/queue/pending?magic_number=" + IntegerToString(MAGIC_NUMBER);
   HttpResponse response = g_api_client.Get(queue_url);
   
   if(response.success && StringLen(response.body) > 10)
   {
      // Parse and execute pending trade requests
      ProcessPendingTradeRequests(response.body);
   }
}

//+------------------------------------------------------------------+
//| Process Pending Trade Requests (New Queue System)               |
//+------------------------------------------------------------------+
void ProcessPendingTradeRequests(string json_data)
{
   if(DEBUG_MODE)
      Print("Processing pending trade requests: ", json_data);
   
   // Parse the response to get the data array
   string data_start = "\"data\":[";
   int data_pos = StringFind(json_data, data_start);
   if(data_pos < 0)
   {
      if(DEBUG_MODE)
         Print("No pending trade requests found");
      return;
   }
   
   // Extract the data array
   int array_start = data_pos + StringLen(data_start);
   int array_end = StringFind(json_data, "]", array_start);
   if(array_end < 0)
      return;
   
   string data_array = StringSubstr(json_data, array_start, array_end - array_start);
   
   if(StringLen(data_array) < 5) // Empty array or minimal content
   {
      if(DEBUG_MODE)
         Print("No pending trade requests to process");
      return;
   }
   
   // Process each trade request in the array
   ProcessTradeRequestsArray(data_array);
}

//+------------------------------------------------------------------+
//| Process Trade Requests Array                                    |
//+------------------------------------------------------------------+
void ProcessTradeRequestsArray(string array_data)
{
   // Simple array parsing - split by objects
   string requests[];
   int request_count = SplitJsonArray(array_data, requests);
   
   for(int i = 0; i < request_count; i++)
   {
      if(StringLen(requests[i]) > 10)
      {
         ProcessSingleTradeRequest(requests[i]);
      }
   }
}

//+------------------------------------------------------------------+
//| Process Single Trade Request                                     |
//+------------------------------------------------------------------+
void ProcessSingleTradeRequest(string json_data)
{
   if(DEBUG_MODE)
      Print("Processing single trade request: ", json_data);
   
   // Enhanced JSON parsing for all order types
   int order_type = (int)ExtractJsonDouble(json_data, "order_type");
   string request_id = ExtractJsonString(json_data, "request_id");
   
   if(DEBUG_MODE)
      Print("Request ID: ", request_id, ", Order Type: ", order_type);
   
   switch(order_type)
   {
      case 0: // Market Buy
      case 1: // Market Sell
         ExecuteMarketOrder(json_data);
         break;
         
      case 2: // Buy Limit
      case 3: // Sell Limit
         ExecuteLimitOrder(json_data);
         break;
         
      case 4: // Buy Stop
      case 5: // Sell Stop
         ExecuteStopOrder(json_data);
         break;
         
      case 6: // Buy Stop Limit
      case 7: // Sell Stop Limit
         ExecuteStopLimitOrder(json_data);
         break;
         
      default:
         Print("Unsupported order type: ", order_type);
         SendOrderError(json_data, "Unsupported order type: " + IntegerToString(order_type));
         break;
   }
   
   // Mark request as completed in queue
   MarkQueueRequestCompleted(request_id, true, "");
}

//+------------------------------------------------------------------+
//| Split JSON Array (Simplified)                                   |
//+------------------------------------------------------------------+
int SplitJsonArray(string array_data, string &requests[])
{
   // Simple JSON object splitting
   ArrayResize(requests, 10); // Max 10 requests at once
   int count = 0;
   int pos = 0;
   
   while(pos < StringLen(array_data) && count < 10)
   {
      // Find start of object
      int obj_start = StringFind(array_data, "{", pos);
      if(obj_start < 0)
         break;
      
      // Find end of object (simplified - assumes no nested objects)
      int obj_end = StringFind(array_data, "}", obj_start);
      if(obj_end < 0)
         break;
      
      // Extract object
      requests[count] = StringSubstr(array_data, obj_start, obj_end - obj_start + 1);
      count++;
      
      pos = obj_end + 1;
   }
   
   return count;
}

//+------------------------------------------------------------------+
//| Mark Queue Request as Completed                                  |
//+------------------------------------------------------------------+
void MarkQueueRequestCompleted(string request_id, bool success, string error)
{
   if(g_api_client == NULL || request_id == "")
      return;
   
   string completion_data = "{";
   completion_data += "\"request_id\":\"" + request_id + "\",";
   completion_data += "\"success\":" + (success ? "true" : "false") + ",";
   completion_data += "\"error\":\"" + error + "\",";
   completion_data += "\"completed_at\":" + IntegerToString(TimeCurrent());
   completion_data += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/trading/queue/complete", completion_data);
   
   if(response.success)
   {
      if(DEBUG_MODE)
         Print("Request ", request_id, " marked as completed");
   }
   else
   {
      Print("Failed to mark request completed: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Process Trade Requests (Legacy - kept for compatibility)        |
//+------------------------------------------------------------------+
void ProcessTradeRequests(string json_data)
{
   // Enhanced JSON parsing for all order types
   int order_type = (int)ExtractJsonDouble(json_data, "order_type");
   
   switch(order_type)
   {
      case 0: // Market Buy
      case 1: // Market Sell
         ExecuteMarketOrder(json_data);
         break;
         
      case 2: // Buy Limit
      case 3: // Sell Limit
         ExecuteLimitOrder(json_data);
         break;
         
      case 4: // Buy Stop
      case 5: // Sell Stop
         ExecuteStopOrder(json_data);
         break;
         
      case 6: // Buy Stop Limit
      case 7: // Sell Stop Limit
         ExecuteStopLimitOrder(json_data);
         break;
         
      default:
         Print("Unsupported order type: ", order_type);
         SendOrderError(json_data, "Unsupported order type: " + IntegerToString(order_type));
         break;
   }
   
   // Mark request as processed
   MarkRequestProcessed(json_data);
}

//+------------------------------------------------------------------+
//| Execute Buy Order                                                |
//+------------------------------------------------------------------+
void ExecuteBuyOrder(string json_data)
{
   if(g_trading_utils == NULL)
      return;
   
   // Parse basic trade parameters (simplified)
   string symbol = ExtractJsonString(json_data, "symbol");
   double volume = ExtractJsonDouble(json_data, "volume");
   double stop_loss = ExtractJsonDouble(json_data, "stop_loss");
   double take_profit = ExtractJsonDouble(json_data, "take_profit");
   
   if(symbol == "" || volume <= 0)
   {
      Print("Invalid trade parameters in buy order");
      return;
   }
   
   // Check position limits
   if(PositionsTotal() >= MAX_POSITIONS)
   {
      Print("Maximum positions limit reached: ", IntegerToString(MAX_POSITIONS));
      return;
   }
   
   // Create trade request
   ApiTradeRequest request;
   request.symbol = symbol;
   request.volume = volume;
   request.order_type = ORDER_TYPE_BUY;
   request.price = 0; // Market order
   request.stop_loss = stop_loss;
   request.take_profit = take_profit;
   request.comment = "API Buy Order";
   request.magic_number = MAGIC_NUMBER;
   request.expiration = 0;
   
   // Execute trade
   ApiTradeResult result = g_trading_utils.ExecuteMarketOrder(request);
   
   // Send result back to API
   SendTradeResult(result);
   
   if(result.success)
   {
      Print("Buy order executed successfully. Ticket: ", result.ticket);
   }
   else
   {
      Print("Buy order failed: ", result.error);
   }
}

//+------------------------------------------------------------------+
//| Execute Sell Order                                               |
//+------------------------------------------------------------------+
void ExecuteSellOrder(string json_data)
{
   if(g_trading_utils == NULL)
      return;
   
   // Parse basic trade parameters (simplified)
   string symbol = ExtractJsonString(json_data, "symbol");
   double volume = ExtractJsonDouble(json_data, "volume");
   double stop_loss = ExtractJsonDouble(json_data, "stop_loss");
   double take_profit = ExtractJsonDouble(json_data, "take_profit");
   
   if(symbol == "" || volume <= 0)
   {
      Print("Invalid trade parameters in sell order");
      return;
   }
   
   // Check position limits
   if(PositionsTotal() >= MAX_POSITIONS)
   {
      Print("Maximum positions limit reached: ", IntegerToString(MAX_POSITIONS));
      return;
   }
   
   // Create trade request
   ApiTradeRequest request;
   request.symbol = symbol;
   request.volume = volume;
   request.order_type = ORDER_TYPE_SELL;
   request.price = 0; // Market order
   request.stop_loss = stop_loss;
   request.take_profit = take_profit;
   request.comment = "API Sell Order";
   request.magic_number = MAGIC_NUMBER;
   request.expiration = 0;
   
   // Execute trade
   ApiTradeResult result = g_trading_utils.ExecuteMarketOrder(request);
   
   // Send result back to API
   SendTradeResult(result);
   
   if(result.success)
   {
      Print("Sell order executed successfully. Ticket: ", result.ticket);
   }
   else
   {
      Print("Sell order failed: ", result.error);
   }
}

//+------------------------------------------------------------------+
//| Execute Market Order (Universal)                                 |
//+------------------------------------------------------------------+
void ExecuteMarketOrder(string json_data)
{
   if(g_trading_utils == NULL)
      return;
   
   // Parse trade parameters
   string symbol = ExtractJsonString(json_data, "symbol");
   double volume = ExtractJsonDouble(json_data, "volume");
   int order_type = (int)ExtractJsonDouble(json_data, "order_type");
   double stop_loss = ExtractJsonDouble(json_data, "stop_loss");
   double take_profit = ExtractJsonDouble(json_data, "take_profit");
   string comment = ExtractJsonString(json_data, "comment");
   
   if(symbol == "" || volume <= 0)
   {
      Print("Invalid market order parameters");
      SendOrderError(json_data, "Invalid market order parameters");
      return;
   }
   
   // Check position limits
   if(PositionsTotal() >= MAX_POSITIONS)
   {
      Print("Maximum positions limit reached: ", IntegerToString(MAX_POSITIONS));
      SendOrderError(json_data, "Maximum positions limit reached");
      return;
   }
   
   // Create trade request
   ApiTradeRequest request;
   request.symbol = symbol;
   request.volume = volume;
   request.order_type = order_type;
   request.price = 0; // Market order
   request.stop_loss = stop_loss;
   request.take_profit = take_profit;
   request.comment = (comment == "") ? "API Market Order" : comment;
   request.magic_number = MAGIC_NUMBER;
   request.expiration = 0;
   
   // Execute trade using enhanced method
   ApiTradeResult result = g_trading_utils.ExecuteOrderByType(request);
   
   // Send result back to API
   SendTradeResult(result);
   
   if(result.success)
   {
      Print("Market order executed successfully. Ticket: ", result.ticket, ", Type: ", order_type);
   }
   else
   {
      Print("Market order failed: ", result.error);
   }
}

//+------------------------------------------------------------------+
//| Execute Limit Order                                              |
//+------------------------------------------------------------------+
void ExecuteLimitOrder(string json_data)
{
   if(g_trading_utils == NULL)
      return;
   
   // Parse trade parameters
   string symbol = ExtractJsonString(json_data, "symbol");
   double volume = ExtractJsonDouble(json_data, "volume");
   int order_type = (int)ExtractJsonDouble(json_data, "order_type");
   double price = ExtractJsonDouble(json_data, "price");
   double stop_loss = ExtractJsonDouble(json_data, "stop_loss");
   double take_profit = ExtractJsonDouble(json_data, "take_profit");
   string comment = ExtractJsonString(json_data, "comment");
   datetime expiration = (datetime)ExtractJsonDouble(json_data, "expiration");
   
   if(symbol == "" || volume <= 0 || price <= 0)
   {
      Print("Invalid limit order parameters");
      SendOrderError(json_data, "Invalid limit order parameters - missing symbol, volume, or price");
      return;
   }
   
   // Create trade request
   ApiTradeRequest request;
   request.symbol = symbol;
   request.volume = volume;
   request.order_type = order_type;
   request.price = price;
   request.stop_loss = stop_loss;
   request.take_profit = take_profit;
   request.comment = (comment == "") ? "API Limit Order" : comment;
   request.magic_number = MAGIC_NUMBER;
   request.expiration = expiration;
   
   // Execute limit order
   ApiTradeResult result = g_trading_utils.ExecuteLimitOrder(request);
   
   // Send result back to API
   SendTradeResult(result);
   
   if(result.success)
   {
      Print("Limit order placed successfully. Ticket: ", result.ticket, ", Price: ", price);
   }
   else
   {
      Print("Limit order failed: ", result.error);
   }
}

//+------------------------------------------------------------------+
//| Execute Stop Order                                               |
//+------------------------------------------------------------------+
void ExecuteStopOrder(string json_data)
{
   if(g_trading_utils == NULL)
      return;
   
   // Parse trade parameters
   string symbol = ExtractJsonString(json_data, "symbol");
   double volume = ExtractJsonDouble(json_data, "volume");
   int order_type = (int)ExtractJsonDouble(json_data, "order_type");
   double price = ExtractJsonDouble(json_data, "price");
   double stop_loss = ExtractJsonDouble(json_data, "stop_loss");
   double take_profit = ExtractJsonDouble(json_data, "take_profit");
   string comment = ExtractJsonString(json_data, "comment");
   datetime expiration = (datetime)ExtractJsonDouble(json_data, "expiration");
   
   if(symbol == "" || volume <= 0 || price <= 0)
   {
      Print("Invalid stop order parameters");
      SendOrderError(json_data, "Invalid stop order parameters - missing symbol, volume, or price");
      return;
   }
   
   // Create trade request
   ApiTradeRequest request;
   request.symbol = symbol;
   request.volume = volume;
   request.order_type = order_type;
   request.price = price;
   request.stop_loss = stop_loss;
   request.take_profit = take_profit;
   request.comment = (comment == "") ? "API Stop Order" : comment;
   request.magic_number = MAGIC_NUMBER;
   request.expiration = expiration;
   
   // Execute stop order
   ApiTradeResult result = g_trading_utils.ExecuteStopOrder(request);
   
   // Send result back to API
   SendTradeResult(result);
   
   if(result.success)
   {
      Print("Stop order placed successfully. Ticket: ", result.ticket, ", Price: ", price);
   }
   else
   {
      Print("Stop order failed: ", result.error);
   }
}

//+------------------------------------------------------------------+
//| Execute Stop Limit Order                                         |
//+------------------------------------------------------------------+
void ExecuteStopLimitOrder(string json_data)
{
   if(g_trading_utils == NULL)
      return;
   
   // Parse trade parameters
   string symbol = ExtractJsonString(json_data, "symbol");
   double volume = ExtractJsonDouble(json_data, "volume");
   int order_type = (int)ExtractJsonDouble(json_data, "order_type");
   double price = ExtractJsonDouble(json_data, "price");
   double stop_loss = ExtractJsonDouble(json_data, "stop_loss");
   double take_profit = ExtractJsonDouble(json_data, "take_profit");
   string comment = ExtractJsonString(json_data, "comment");
   datetime expiration = (datetime)ExtractJsonDouble(json_data, "expiration");
   
   if(symbol == "" || volume <= 0 || price <= 0)
   {
      Print("Invalid stop limit order parameters");
      SendOrderError(json_data, "Invalid stop limit order parameters - missing symbol, volume, or price");
      return;
   }
   
   // Create trade request
   ApiTradeRequest request;
   request.symbol = symbol;
   request.volume = volume;
   request.order_type = order_type;
   request.price = price;
   request.stop_loss = stop_loss;
   request.take_profit = take_profit;
   request.comment = (comment == "") ? "API Stop Limit Order" : comment;
   request.magic_number = MAGIC_NUMBER;
   request.expiration = expiration;
   
   // Execute stop limit order
   ApiTradeResult result = g_trading_utils.ExecuteStopLimitOrder(request);
   
   // Send result back to API
   SendTradeResult(result);
   
   if(result.success)
   {
      Print("Stop limit order placed successfully. Ticket: ", result.ticket, ", Price: ", price);
   }
   else
   {
      Print("Stop limit order failed: ", result.error);
   }
}

//+------------------------------------------------------------------+
//| Send Order Error                                                 |
//+------------------------------------------------------------------+
void SendOrderError(string json_data, string error_message)
{
   if(g_api_client == NULL)
      return;
   
   string request_id = ExtractJsonString(json_data, "request_id");
   
   string error_json = "{";
   error_json += "\"success\":false,";
   error_json += "\"ticket\":0,";
   error_json += "\"price\":0,";
   error_json += "\"volume\":0,";
   error_json += "\"error\":\"" + error_message + "\",";
   error_json += "\"retcode\":0,";
   error_json += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   error_json += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
   error_json += "\"request_id\":\"" + request_id + "\"";
   error_json += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/trading/execution-results", error_json);
   
   if(!response.success)
   {
      Print("Failed to send order error: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Send Trade Result                                                |
//+------------------------------------------------------------------+
void SendTradeResult(const ApiTradeResult &result)
{
   if(g_api_client == NULL)
      return;
   
   string result_json = "{";
   result_json += "\"success\":" + (result.success ? "true" : "false") + ",";
   result_json += "\"ticket\":" + IntegerToString(result.ticket) + ",";
   result_json += "\"price\":" + DoubleToString(result.price, 5) + ",";
   result_json += "\"volume\":" + DoubleToString(result.volume, 2) + ",";
   result_json += "\"error\":\"" + result.error + "\",";
   result_json += "\"retcode\":" + IntegerToString(result.retcode) + ",";
   result_json += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   result_json += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER);
   result_json += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/trading/execution-results", result_json);
   
   if(!response.success)
   {
      Print("Failed to send trade result: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Monitor Positions                                                |
//+------------------------------------------------------------------+
void MonitorPositions()
{
   static datetime last_position_update = 0;
   
   // Update positions every 10 seconds
   if(TimeCurrent() - last_position_update < 10)
      return;
   
   last_position_update = TimeCurrent();
   
   // Send position updates to API
   SendPositionUpdates();
}

//+------------------------------------------------------------------+
//| Send Position Updates                                            |
//+------------------------------------------------------------------+
void SendPositionUpdates()
{
   if(g_api_client == NULL || g_trading_utils == NULL)
      return;
   
   string positions_json = "[";
   bool first = true;
   
   for(int i = 0; i < PositionsTotal(); i++)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0)
      {
         ApiPositionInfo position;
         if(g_trading_utils.GetPositionInfo(ticket, position))
         {
            if(!first)
               positions_json += ",";
            
            positions_json += g_trading_utils.PositionInfoToJson(position);
            first = false;
         }
      }
   }
   
   positions_json += "]";
   
   string full_data = "{";
   full_data += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   full_data += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
   full_data += "\"positions\":" + positions_json;
   full_data += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/trading/positions/sync", full_data);
   
   if(!response.success && DEBUG_MODE)
   {
      Print("Failed to sync positions: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Send Trade Transaction                                           |
//+------------------------------------------------------------------+
void SendTradeTransaction(const MqlTradeTransaction& trans,
                         const MqlTradeRequest& request,
                         const MqlTradeResult& result)
{
   if(g_api_client == NULL)
      return;
   
   // Only send transactions for our magic number
   if(request.magic != MAGIC_NUMBER)
      return;
   
   string transaction_json = "{";
   transaction_json += "\"type\":" + IntegerToString(trans.type) + ",";
   transaction_json += "\"deal\":" + IntegerToString(trans.deal) + ",";
   transaction_json += "\"order\":" + IntegerToString(trans.order) + ",";
   transaction_json += "\"symbol\":\"" + trans.symbol + "\",";
   transaction_json += "\"volume\":" + DoubleToString(trans.volume, 2) + ",";
   transaction_json += "\"price\":" + DoubleToString(trans.price, 5) + ",";
   transaction_json += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   transaction_json += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
   transaction_json += "\"retcode\":" + IntegerToString(result.retcode);
   transaction_json += "}";
   
   HttpResponse response = g_api_client.Post("/api/v1/trading/transactions", transaction_json);
   
   if(!response.success && DEBUG_MODE)
   {
      Print("Failed to send transaction: ", response.error);
   }
}

//+------------------------------------------------------------------+
//| Check API Commands                                               |
//+------------------------------------------------------------------+
void CheckApiCommands()
{
   if(g_api_client == NULL || !g_api_connected)
      return;
   
   HttpResponse response = g_api_client.Get("/api/v1/commands?magic=" + IntegerToString(MAGIC_NUMBER));
   
   if(response.success && StringLen(response.body) > 10)
   {
      ProcessApiCommands(response.body);
   }
}

//+------------------------------------------------------------------+
//| Process API Commands                                             |
//+------------------------------------------------------------------+
void ProcessApiCommands(string json_data)
{
   // Process various API commands
   if(StringFind(json_data, "\"command\":\"close_all\"") >= 0)
   {
      CloseAllPositions();
   }
   else if(StringFind(json_data, "\"command\":\"emergency_stop\"") >= 0)
   {
      EmergencyStop();
   }
}

//+------------------------------------------------------------------+
//| Close All Positions                                              |
//+------------------------------------------------------------------+
void CloseAllPositions()
{
   Print("Closing all positions by API command...");
   
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0 && PositionSelectByTicket(ticket))
      {
         if(PositionGetInteger(POSITION_MAGIC) == MAGIC_NUMBER)
         {
            if(g_trading_utils != NULL)
            {
               ApiTradeResult result = g_trading_utils.ClosePosition(ticket);
               if(result.success)
               {
                  Print("Position ", ticket, " closed successfully");
               }
               else
               {
                  Print("Failed to close position ", ticket, ": ", result.error);
               }
            }
         }
      }
   }
}

//+------------------------------------------------------------------+
//| Emergency Stop                                                   |
//+------------------------------------------------------------------+
void EmergencyStop()
{
   Print("EMERGENCY STOP activated by API command!");
   
   // Close all positions
   CloseAllPositions();
   
   // Cancel all pending orders
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(ticket > 0 && OrderSelect(ticket))
      {
         if(OrderGetInteger(ORDER_MAGIC) == MAGIC_NUMBER)
         {
            if(g_trading_utils != NULL)
            {
               ApiTradeResult result = g_trading_utils.CancelOrder(ticket);
               if(result.success)
               {
                  Print("Order ", ticket, " cancelled successfully");
               }
            }
         }
      }
   }
   
   // Disable further trading
   g_api_connected = false;
   
   Print("Emergency stop completed - EA disabled");
}

//+------------------------------------------------------------------+
//| Send Shutdown Notification                                       |
//+------------------------------------------------------------------+
void SendShutdownNotification(int reason)
{
   if(g_api_client == NULL)
      return;
   
   string shutdown_data = "{";
   shutdown_data += "\"timestamp\":" + IntegerToString(TimeCurrent()) + ",";
   shutdown_data += "\"reason\":" + IntegerToString(reason) + ",";
   shutdown_data += "\"magic_number\":" + IntegerToString(MAGIC_NUMBER) + ",";
   shutdown_data += "\"final_positions\":" + IntegerToString(PositionsTotal()) + ",";
   shutdown_data += "\"final_orders\":" + IntegerToString(OrdersTotal());
   shutdown_data += "}";
   
      g_api_client.Post("/api/v1/shutdown", shutdown_data);
}

//+------------------------------------------------------------------+
//| Mark Request as Processed                                        |
//+------------------------------------------------------------------+
void MarkRequestProcessed(string json_data)
{
   // Extract request ID and mark as processed
   string request_id = ExtractJsonString(json_data, "request_id");
   if(request_id != "")
   {
      string processed_data = "{\"request_id\":\"" + request_id + "\",\"processed\":true}";
      g_api_client.Post("/api/v1/requests/processed", processed_data);
   }
}

//+------------------------------------------------------------------+
//| Extract String from JSON (Simplified)                           |
//+------------------------------------------------------------------+
string ExtractJsonString(string json, string key)
{
   string search_pattern = "\"" + key + "\":\"";
   int start_pos = StringFind(json, search_pattern);
   if(start_pos < 0)
      return "";
   
   start_pos += StringLen(search_pattern);
   int end_pos = StringFind(json, "\"", start_pos);
   if(end_pos < 0)
      return "";
   
   return StringSubstr(json, start_pos, end_pos - start_pos);
}

//+------------------------------------------------------------------+
//| Extract Double from JSON (Simplified)                           |
//+------------------------------------------------------------------+
double ExtractJsonDouble(string json, string key)
{
   string search_pattern = "\"" + key + "\":";
   int start_pos = StringFind(json, search_pattern);
   if(start_pos < 0)
      return 0;
   
   start_pos += StringLen(search_pattern);
   int end_pos = StringFind(json, ",", start_pos);
   if(end_pos < 0)
      end_pos = StringFind(json, "}", start_pos);
   if(end_pos < 0)
      return 0;
   
   string value_str = StringSubstr(json, start_pos, end_pos - start_pos);
   StringReplace(value_str, " ", "");
   
   return StringToDouble(value_str);
}
