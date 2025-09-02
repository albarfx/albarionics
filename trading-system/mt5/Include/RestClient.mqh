//+------------------------------------------------------------------+
//| RestClient.mqh                                                   |
//| HTTP REST Client Library for MT5 ↔ Python API Communication     |
//| Copyright 2025, Albarionics Trading System                      |
//+------------------------------------------------------------------+
#property copyright "2025, Albarionics Trading System"
#property link      "https://github.com/albarionics/trading-system"
#property version   "1.00"
#property strict

#include <Trade\Trade.mqh>

//+------------------------------------------------------------------+
//| HTTP Response Structure                                          |
//+------------------------------------------------------------------+
struct HttpResponse
{
   int               status_code;      // HTTP status code
   string            body;             // Response body
   string            error;            // Error message if any
   bool              success;          // Request success flag
   
   // Copy constructor to fix deprecated assignment operator warning
   HttpResponse(const HttpResponse &other)
   {
      status_code = other.status_code;
      body = other.body;
      error = other.error;
      success = other.success;
   }
   
   // Default constructor
   HttpResponse()
   {
      status_code = 0;
      body = "";
      error = "";
      success = false;
   }
};

//+------------------------------------------------------------------+
//| API Configuration Structure                                      |
//+------------------------------------------------------------------+
struct ApiConfig
{
   string            base_url;         // API base URL
   string            api_key;          // API authentication key
   int               timeout;          // Request timeout in milliseconds
   int               max_retries;      // Maximum retry attempts
   bool              debug_mode;       // Enable debug logging
};

//+------------------------------------------------------------------+
//| RestClient Class - Main HTTP Client                             |
//+------------------------------------------------------------------+
class RestClient
{
private:
   ApiConfig         m_config;         // API configuration
   string            m_user_agent;     // User agent string
   
   // Private methods
   string            BuildHeaders(string content_type = "application/json");
   string            UrlEncode(string text);
   bool              ValidateResponse(const HttpResponse &response);
   void              LogRequest(string method, string url, string data = "");
   void              LogResponse(const HttpResponse &response);

public:
   // Constructor
                     RestClient(const ApiConfig &config);
                     
   // HTTP Methods
   HttpResponse      Get(string endpoint, string params = "");
   HttpResponse      Post(string endpoint, string data);
   HttpResponse      Put(string endpoint, string data);
   HttpResponse      Delete(string endpoint);
   
   // Utility Methods
   bool              TestConnection();
   string            GetLastError();
   void              SetDebugMode(bool enabled);
   
   // Configuration
   void              UpdateConfig(const ApiConfig &config);
   ApiConfig         GetConfig() const { return m_config; }
};

//+------------------------------------------------------------------+
//| Constructor                                                      |
//+------------------------------------------------------------------+
RestClient::RestClient(const ApiConfig &config)
{
   m_config = config;
   m_user_agent = "MT5-RestClient/1.0 (MQL5; " + TerminalInfoString(TERMINAL_NAME) + ")";
   
   if(m_config.debug_mode)
   {
      Print("RestClient initialized with base URL: ", m_config.base_url);
   }
}

//+------------------------------------------------------------------+
//| GET Request                                                      |
//+------------------------------------------------------------------+
HttpResponse RestClient::Get(string endpoint, string params = "")
{
   HttpResponse response;
   string url = m_config.base_url + endpoint;
   
   if(StringLen(params) > 0)
   {
      url += (StringFind(url, "?") >= 0) ? "&" + params : "?" + params;
   }
   
   string headers = BuildHeaders();
   char data[], result[];
   string result_headers;
   
   LogRequest("GET", url);
   
   uint timeout = (uint)(m_config.timeout > 0 ? m_config.timeout : 5000);
   int res = WebRequest("GET", url, headers, timeout, data, result, result_headers);
   
   response.status_code = res;
   
   if(res == 200 || res == 201)
   {
      response.body = CharArrayToString(result);
      response.success = true;
   }
   else if(res == -1)
   {
      response.error = "WebRequest error: " + IntegerToString((int)GetLastError());
      response.success = false;
   }
   else
   {
      response.body = CharArrayToString(result);
      response.error = "HTTP Error " + IntegerToString(res);
      response.success = false;
   }
   
   LogResponse(response);
   return response;
}

//+------------------------------------------------------------------+
//| POST Request                                                     |
//+------------------------------------------------------------------+
HttpResponse RestClient::Post(string endpoint, string data)
{
   HttpResponse response;
   string url = m_config.base_url + endpoint;
   string headers = BuildHeaders("application/json");
   
   char post_data[], result[];
   string result_headers;
   
   StringToCharArray(data, post_data, 0, StringLen(data));
   
   LogRequest("POST", url, data);
   
   uint timeout = (uint)(m_config.timeout > 0 ? m_config.timeout : 5000);
   int res = WebRequest("POST", url, headers, timeout, post_data, result, result_headers);
   
   response.status_code = res;
   
   if(res == 200 || res == 201)
   {
      response.body = CharArrayToString(result);
      response.success = true;
   }
   else if(res == -1)
   {
      response.error = "WebRequest error: " + IntegerToString((int)GetLastError());
      response.success = false;
   }
   else
   {
      response.body = CharArrayToString(result);
      response.error = "HTTP Error " + IntegerToString(res);
      response.success = false;
   }

   LogResponse(response);
   return response;
}

//+------------------------------------------------------------------+
//| PUT Request                                                      |
//+------------------------------------------------------------------+
HttpResponse RestClient::Put(string endpoint, string data)
{
   HttpResponse response;
   string url = m_config.base_url + endpoint;
   string headers = BuildHeaders("application/json");
   
   char put_data[], result[];
   string result_headers;
   
   StringToCharArray(data, put_data, 0, StringLen(data));
   
   LogRequest("PUT", url, data);
   
   uint timeout = (uint)(m_config.timeout > 0 ? m_config.timeout : 5000);
   int res = WebRequest("PUT", url, headers, timeout, put_data, result, result_headers);
   
   response.status_code = res;
   
   if(res == 200 || res == 201)
   {
      response.body = CharArrayToString(result);
      response.success = true;
   }
   else if(res == -1)
   {
      response.error = "WebRequest error: " + IntegerToString((int)GetLastError());
      response.success = false;
   }
   else
   {
      response.body = CharArrayToString(result);
      response.error = "HTTP Error " + IntegerToString(res);
      response.success = false;
   }

   LogResponse(response);
   return response;
}

//+------------------------------------------------------------------+
//| DELETE Request                                                   |
//+------------------------------------------------------------------+
HttpResponse RestClient::Delete(string endpoint)
{
   HttpResponse response;
   string url = m_config.base_url + endpoint;
   string headers = BuildHeaders();
   
   char data[], result[];
   string result_headers;
   
   LogRequest("DELETE", url);
   
   uint timeout = (uint)(m_config.timeout > 0 ? m_config.timeout : 5000);
   int res = WebRequest("DELETE", url, headers, timeout, data, result, result_headers);
   
   response.status_code = res;
   
   if(res == 200 || res == 204)
   {
      response.body = CharArrayToString(result);
      response.success = true;
   }
   else if(res == -1)
   {
      response.error = "WebRequest error: " + IntegerToString((int)GetLastError());
      response.success = false;
   }
   else
   {
      response.body = CharArrayToString(result);
      response.error = "HTTP Error " + IntegerToString(res);
      response.success = false;
   }
   
   LogResponse(response);
   return response;
}

//+------------------------------------------------------------------+
//| Build HTTP Headers                                              |
//+------------------------------------------------------------------+
string RestClient::BuildHeaders(string content_type = "application/json")
{
   string headers = "";
   
   headers += "User-Agent: " + m_user_agent + "\r\n";
   headers += "Content-Type: " + content_type + "\r\n";
   headers += "Accept: application/json\r\n";
   
   if(StringLen(m_config.api_key) > 0)
   {
      headers += "X-API-Key: " + m_config.api_key + "\r\n";
   }
   
   return headers;
}

//+------------------------------------------------------------------+
//| URL Encode String                                               |
//+------------------------------------------------------------------+
string RestClient::UrlEncode(string text)
{
   string result = "";
   
   for(int i = 0; i < StringLen(text); i++)
   {
      ushort ch = StringGetCharacter(text, i);
      
      if((ch >= 'A' && ch <= 'Z') || 
         (ch >= 'a' && ch <= 'z') || 
         (ch >= '0' && ch <= '9') ||
         ch == '-' || ch == '_' || ch == '.' || ch == '~')
      {
         result += ShortToString(ch);
      }
      else
      {
         result += StringFormat("%%%02X", ch);
      }
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Test API Connection                                             |
//+------------------------------------------------------------------+
bool RestClient::TestConnection()
{
   HttpResponse response = Get("/api/v1/health/basic");
   
   if(response.success && response.status_code == 200)
   {
      if(m_config.debug_mode)
      {
         Print("API connection test successful");
      }
      return true;
   }
   else
   {
      Print("API connection test failed: ", response.error);
      return false;
   }
}

//+------------------------------------------------------------------+
//| Get Last Error                                                  |
//+------------------------------------------------------------------+
string RestClient::GetLastError()
{
   int error_code = (int)::GetLastError();
   return "Error " + IntegerToString(error_code);
}

//+------------------------------------------------------------------+
//| Set Debug Mode                                                  |
//+------------------------------------------------------------------+
void RestClient::SetDebugMode(bool enabled)
{
   m_config.debug_mode = enabled;
}

//+------------------------------------------------------------------+
//| Update Configuration                                            |
//+------------------------------------------------------------------+
void RestClient::UpdateConfig(const ApiConfig &config)
{
   m_config = config;
   
   if(m_config.debug_mode)
   {
      Print("RestClient configuration updated");
   }
}

//+------------------------------------------------------------------+
//| Log Request                                                     |
//+------------------------------------------------------------------+
void RestClient::LogRequest(string method, string url, string data = "")
{
   if(m_config.debug_mode)
   {
      Print("HTTP Request: ", method, " ", url);
      if(StringLen(data) > 0)
      {
         Print("Request Data: ", data);
      }
   }
}

//+------------------------------------------------------------------+
//| Log Response                                                    |
//+------------------------------------------------------------------+
void RestClient::LogResponse(const HttpResponse &response)
{
   if(m_config.debug_mode)
   {
      Print("HTTP Response: Status=", response.status_code, 
            ", Success=", response.success ? "true" : "false");
      
      if(StringLen(response.body) > 0)
      {
         Print("Response Body: ", response.body);
      }
      
      if(StringLen(response.error) > 0)
      {
         Print("Response Error: ", response.error);
      }
   }
}

//+------------------------------------------------------------------+
//| Validate Response                                               |
//+------------------------------------------------------------------+
bool RestClient::ValidateResponse(const HttpResponse &response)
{
   if(!response.success)
   {
      return false;
   }
   
   if(response.status_code < 200 || response.status_code >= 300)
   {
      return false;
   }
   
   return true;
}
