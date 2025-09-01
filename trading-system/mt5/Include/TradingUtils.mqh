//+------------------------------------------------------------------+
//| TradingUtils.mqh                                                 |
//| Trading Utility Functions for MT5 ↔ Python API Integration      |
//| Copyright 2025, Albarionics Trading System                      |
//+------------------------------------------------------------------+
#property copyright "2025, Albarionics Trading System"
#property link      "https://github.com/albarionics/trading-system"
#property version   "1.00"
#property strict

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>
#include <Trade\OrderInfo.mqh>

//+------------------------------------------------------------------+
//| API Data Structures                                              |
//+------------------------------------------------------------------+

//--- Trade Request Structure for API
struct ApiTradeRequest
{
   string            symbol;           // Trading symbol
   double            volume;           // Trade volume
   int               order_type;       // Order type (0=BUY, 1=SELL, etc.)
   double            price;            // Entry price (0 for market orders)
   double            stop_loss;        // Stop loss price
   double            take_profit;      // Take profit price
   string            comment;          // Trade comment
   int               magic_number;     // Magic number
   datetime          expiration;       // Order expiration
};

//--- Trade Result Structure
struct ApiTradeResult
{
   bool              success;          // Operation success
   ulong             ticket;           // Order/Position ticket
   double            price;            // Execution price
   double            volume;           // Executed volume
   string            error;            // Error message
   int               retcode;          // Return code
   
   // Copy constructor to fix deprecated assignment operator warning
   ApiTradeResult(const ApiTradeResult &other)
   {
      success = other.success;
      ticket = other.ticket;
      price = other.price;
      volume = other.volume;
      error = other.error;
      retcode = other.retcode;
   }
   
   // Default constructor
   ApiTradeResult()
   {
      success = false;
      ticket = 0;
      price = 0.0;
      volume = 0.0;
      error = "";
      retcode = 0;
   }
};

//--- Account Information Structure
struct ApiAccountInfo
{
   double            balance;          // Account balance
   double            equity;           // Account equity
   double            margin;           // Used margin
   double            free_margin;      // Free margin
   double            margin_level;     // Margin level percentage
   double            profit;           // Current profit
   string            currency;         // Account currency
   int               leverage;         // Account leverage
   string            company;          // Broker company
   string            server;           // Server name
   
   // Copy constructor to fix deprecated assignment operator warning
   ApiAccountInfo(const ApiAccountInfo &other)
   {
      balance = other.balance;
      equity = other.equity;
      margin = other.margin;
      free_margin = other.free_margin;
      margin_level = other.margin_level;
      profit = other.profit;
      currency = other.currency;
      leverage = other.leverage;
      company = other.company;
      server = other.server;
   }
   
   // Default constructor
   ApiAccountInfo()
   {
      balance = 0.0;
      equity = 0.0;
      margin = 0.0;
      free_margin = 0.0;
      margin_level = 0.0;
      profit = 0.0;
      currency = "";
      leverage = 0;
      company = "";
      server = "";
   }
};

//--- Position Information Structure
struct ApiPositionInfo
{
   ulong             ticket;           // Position ticket
   string            symbol;           // Position symbol
   int               type;             // Position type (0=BUY, 1=SELL)
   double            volume;           // Position volume
   double            price_open;       // Opening price
   double            price_current;    // Current price
   double            stop_loss;        // Stop loss
   double            take_profit;      // Take profit
   double            profit;           // Current profit
   double            swap;             // Swap
   double            commission;       // Commission
   datetime          time_open;        // Opening time
   string            comment;          // Position comment
   int               magic;            // Magic number
};

//--- Risk validation structure
struct ApiRiskValidation
{
   bool     is_valid;
   double   risk_score;
   string   risk_status;
   bool     position_size_valid;
   bool     daily_loss_valid;
   bool     drawdown_valid;
   bool     exposure_valid;
   bool     leverage_valid;
   string   errors;
   string   warnings;
   string   recommendations;
};

//--- Position sizing request structure
struct ApiPositionSizeRequest
{
   string   account_id;
   string   symbol;
   double   risk_percent;
   int      stop_loss_pips;
   double   stop_loss_price;
   double   entry_price;
   string   sizing_method;
   double   account_equity;
};

//--- Position sizing response structure
struct ApiPositionSizeResponse
{
   double   recommended_size;
   double   max_size;
   double   risk_amount;
   double   risk_percent;
   string   sizing_method;
   double   account_equity;
   double   stop_loss_distance;
   int      stop_loss_pips;
   string   warnings;
};

//+------------------------------------------------------------------+
//| Risk Management Functions                                        |
//+------------------------------------------------------------------+

//+------------------------------------------------------------------+
//| Validate Trade Risk                                              |
//+------------------------------------------------------------------+
ApiRiskValidation ValidateTradeRisk(const ApiTradeRequest &request)
{
   ApiRiskValidation validation;
   validation.is_valid = true;
   validation.risk_score = 0.0;
   validation.risk_status = "safe";
   validation.position_size_valid = true;
   validation.daily_loss_valid = true;
   validation.drawdown_valid = true;
   validation.exposure_valid = true;
   validation.leverage_valid = true;
   validation.errors = "";
   validation.warnings = "";
   validation.recommendations = "";

   // Validate position size against account limits
   if(!ValidatePositionSize(request))
   {
      validation.position_size_valid = false;
      validation.is_valid = false;
      validation.risk_score += 20.0;
      if(validation.errors != "") validation.errors += "; ";
      validation.errors += "Position size exceeds maximum limit";
   }

   // Validate daily loss limits
   if(!ValidateDailyLossLimits(request))
   {
      validation.daily_loss_valid = false;
      validation.is_valid = false;
      validation.risk_score += 25.0;
      if(validation.errors != "") validation.errors += "; ";
      validation.errors += "Daily loss limit would be exceeded";
   }

   // Validate drawdown limits
   if(!ValidateDrawdownLimits(request))
   {
      validation.drawdown_valid = false;
      validation.is_valid = false;
      validation.risk_score += 30.0;
      if(validation.errors != "") validation.errors += "; ";
      validation.errors += "Drawdown limit would be exceeded";
   }

   // Validate exposure limits
   if(!ValidateExposureLimits(request))
   {
      validation.exposure_valid = false;
      validation.is_valid = false;
      validation.risk_score += 15.0;
      if(validation.errors != "") validation.errors += "; ";
      validation.errors += "Exposure limit would be exceeded";
   }

   // Validate leverage limits
   if(!ValidateLeverageLimits(request))
   {
      validation.leverage_valid = false;
      validation.is_valid = false;
      validation.risk_score += 10.0;
      if(validation.errors != "") validation.errors += "; ";
      validation.errors += "Leverage limit would be exceeded";
   }

   // Determine risk status based on score
   if(validation.risk_score >= 75.0)
      validation.risk_status = "critical";
   else if(validation.risk_score >= 50.0)
      validation.risk_status = "warning";
   else if(validation.risk_score > 0.0)
      validation.risk_status = "caution";

   // Add recommendations based on risk level
   if(validation.risk_score > 50.0)
   {
      validation.recommendations = "Consider reducing position size or reviewing risk parameters";
   }
   else if(validation.risk_score > 25.0)
   {
      validation.recommendations = "Monitor position closely and consider stop-loss placement";
   }

   return validation;
}

//+------------------------------------------------------------------+
//| Calculate Position Size                                          |
//+------------------------------------------------------------------+
ApiPositionSizeResponse CalculatePositionSize(const ApiPositionSizeRequest &request)
{
   ApiPositionSizeResponse response;
   response.recommended_size = 0.0;
   response.max_size = 0.0;
   response.risk_amount = 0.0;
   response.risk_percent = request.risk_percent;
   response.sizing_method = request.sizing_method;
   response.account_equity = request.account_equity > 0 ? request.account_equity : AccountInfoDouble(ACCOUNT_EQUITY);
   response.stop_loss_distance = 0.0;
   response.stop_loss_pips = request.stop_loss_pips;
   response.warnings = "";

   // Validate inputs
   if(response.account_equity <= 0)
   {
      response.warnings = "Invalid account equity";
      return response;
   }

   if(request.risk_percent <= 0 || request.risk_percent > 10)
   {
      response.warnings = "Risk percent should be between 0.1% and 10%";
      return response;
   }

   // Calculate stop loss distance
   if(request.stop_loss_price > 0 && request.entry_price > 0)
   {
      response.stop_loss_distance = MathAbs(request.entry_price - request.stop_loss_price);
   }
   else if(request.stop_loss_pips > 0)
   {
      double pip_value = GetPipValue(request.symbol);
      response.stop_loss_distance = request.stop_loss_pips * pip_value;
   }
   else
   {
      response.warnings = "Stop loss distance must be specified";
      return response;
   }

   if(response.stop_loss_distance <= 0)
   {
      response.warnings = "Stop loss distance must be positive";
      return response;
   }

   // Calculate risk amount
   response.risk_amount = response.account_equity * (request.risk_percent / 100.0);

   // Calculate position size based on method
   if(request.sizing_method == "fixed_percent" || request.sizing_method == "")
   {
      response.recommended_size = response.risk_amount / response.stop_loss_distance;
      response.sizing_method = "fixed_percent";
   }
   else if(request.sizing_method == "volatility_based")
   {
      double volatility = GetSymbolVolatility(request.symbol);
      double volatility_adjustment = 1.0 / (1.0 + volatility);
      double adjusted_risk = response.risk_amount * volatility_adjustment;
      response.recommended_size = adjusted_risk / response.stop_loss_distance;
      response.warnings = "Position size adjusted for volatility: " + DoubleToString(volatility, 4);
   }
   else if(request.sizing_method == "atr_based")
   {
      double atr = GetSymbolATR(request.symbol);
      if(atr > 0 && request.stop_loss_pips == 0 && request.stop_loss_price == 0)
      {
         // Use 2x ATR as stop loss if not specified
         response.stop_loss_distance = atr * 2.0;
      }
      response.recommended_size = response.risk_amount / response.stop_loss_distance;
      response.warnings = "Position size based on ATR: " + DoubleToString(atr, 5);
   }
   else
   {
      // Default to fixed percent
      response.recommended_size = response.risk_amount / response.stop_loss_distance;
      response.sizing_method = "fixed_percent";
   }

   // Calculate maximum position size based on account equity
   double current_price = request.entry_price > 0 ? request.entry_price : SymbolInfoDouble(request.symbol, SYMBOL_ASK);
   if(current_price > 0)
   {
      response.max_size = response.account_equity / current_price;
   }
   else
   {
      response.max_size = response.recommended_size;
   }

   // Apply position size limits
   double max_position_limit = GetMaxPositionSize(request.symbol);
   if(max_position_limit > 0 && response.recommended_size > max_position_limit)
   {
      response.recommended_size = max_position_limit;
      if(response.warnings != "") response.warnings += "; ";
      response.warnings += "Position size limited by maximum limit: " + DoubleToString(max_position_limit, 2);
   }

   // Normalize position size to lot size
   double lot_size = SymbolInfoDouble(request.symbol, SYMBOL_VOLUME_STEP);
   if(lot_size > 0)
   {
      response.recommended_size = NormalizeDouble(MathFloor(response.recommended_size / lot_size) * lot_size, 2);
   }

   return response;
}

//+------------------------------------------------------------------+
//| Validate Position Size                                           |
//+------------------------------------------------------------------+
bool ValidatePositionSize(const ApiTradeRequest &request)
{
   // Get maximum position size limit (simplified - would get from API)
   double max_position_size = GetMaxPositionSize(request.symbol);
   
   if(max_position_size > 0 && request.volume > max_position_size)
   {
      Print("Position size ", request.volume, " exceeds maximum limit ", max_position_size);
      return false;
   }
   
   // Check minimum position size
   double min_volume = SymbolInfoDouble(request.symbol, SYMBOL_VOLUME_MIN);
   if(request.volume < min_volume)
   {
      Print("Position size ", request.volume, " below minimum ", min_volume);
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Daily Loss Limits                                      |
//+------------------------------------------------------------------+
bool ValidateDailyLossLimits(const ApiTradeRequest &request)
{
   // Get current daily P&L (simplified)
   double daily_pnl = GetDailyPnL();
   double max_daily_loss = GetMaxDailyLoss();
   
   if(max_daily_loss > 0 && daily_pnl < -max_daily_loss)
   {
      Print("Daily loss limit exceeded: ", daily_pnl, " vs limit ", -max_daily_loss);
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Drawdown Limits                                        |
//+------------------------------------------------------------------+
bool ValidateDrawdownLimits(const ApiTradeRequest &request)
{
   // Get current drawdown percentage (simplified)
   double current_drawdown = GetCurrentDrawdown();
   double max_drawdown = GetMaxDrawdownPercent();
   
   if(max_drawdown > 0 && current_drawdown > max_drawdown)
   {
      Print("Drawdown limit exceeded: ", current_drawdown, "% vs limit ", max_drawdown, "%");
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Exposure Limits                                        |
//+------------------------------------------------------------------+
bool ValidateExposureLimits(const ApiTradeRequest &request)
{
   // Get current exposure for symbol/currency (simplified)
   double current_exposure = GetCurrentExposure(request.symbol);
   double max_exposure = GetMaxExposurePercent(request.symbol);
   
   if(max_exposure > 0 && current_exposure > max_exposure)
   {
      Print("Exposure limit exceeded for ", request.symbol, ": ", current_exposure, "% vs limit ", max_exposure, "%");
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Leverage Limits                                        |
//+------------------------------------------------------------------+
bool ValidateLeverageLimits(const ApiTradeRequest &request)
{
   // Get current leverage (simplified)
   double current_leverage = GetCurrentLeverage();
   double max_leverage = GetMaxLeverage();
   
   if(max_leverage > 0 && current_leverage > max_leverage)
   {
      Print("Leverage limit exceeded: ", current_leverage, " vs limit ", max_leverage);
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Risk Management Helper Functions                                |
//+------------------------------------------------------------------+

//+------------------------------------------------------------------+
//| Get Maximum Position Size                                       |
//+------------------------------------------------------------------+
double GetMaxPositionSize(string symbol)
{
   // This would typically get limits from API or configuration
   // For now, return a default limit based on account equity
   double account_equity = AccountInfoDouble(ACCOUNT_EQUITY);
   return account_equity * 0.1; // 10% of account equity as default max position
}

//+------------------------------------------------------------------+
//| Get Maximum Daily Loss                                          |
//+------------------------------------------------------------------+
double GetMaxDailyLoss()
{
   // This would typically get from API or configuration
   double account_equity = AccountInfoDouble(ACCOUNT_EQUITY);
   return account_equity * 0.05; // 5% of account equity as default daily loss limit
}

//+------------------------------------------------------------------+
//| Get Maximum Drawdown Percent                                   |
//+------------------------------------------------------------------+
double GetMaxDrawdownPercent()
{
   // This would typically get from API or configuration
   return 20.0; // 20% maximum drawdown as default
}

//+------------------------------------------------------------------+
//| Get Maximum Exposure Percent                                   |
//+------------------------------------------------------------------+
double GetMaxExposurePercent(string symbol)
{
   // This would typically get from API or configuration
   return 30.0; // 30% maximum exposure per symbol as default
}

//+------------------------------------------------------------------+
//| Get Maximum Leverage                                            |
//+------------------------------------------------------------------+
double GetMaxLeverage()
{
   // This would typically get from API or configuration
   return 100.0; // 100:1 maximum leverage as default
}

//+------------------------------------------------------------------+
//| Get Daily P&L                                                  |
//+------------------------------------------------------------------+
double GetDailyPnL()
{
   // Calculate daily P&L from positions and closed trades
   double daily_pnl = 0.0;
   
   // Add unrealized P&L from open positions
   for(int i = 0; i < (int)PositionsTotal(); i++)
   {
      ulong ticket = PositionGetTicket((uint)i);
      if(PositionSelectByTicket(ticket))
      {
         daily_pnl += PositionGetDouble(POSITION_PROFIT);
      }
   }
   
   // Add realized P&L from today's closed trades (simplified)
   // This would need to query trade history for today
   
   return daily_pnl;
}

//+------------------------------------------------------------------+
//| Get Current Drawdown                                            |
//+------------------------------------------------------------------+
double GetCurrentDrawdown()
{
   // Calculate current drawdown percentage (simplified)
   double current_equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double peak_equity = GetPeakEquity(); // Would need to track this
   
   if(peak_equity > 0)
   {
      return ((peak_equity - current_equity) / peak_equity) * 100.0;
   }
   
   return 0.0;
}

//+------------------------------------------------------------------+
//| Get Current Exposure                                            |
//+------------------------------------------------------------------+
double GetCurrentExposure(string symbol)
{
   // Calculate current exposure for symbol as percentage of equity
   double total_exposure = 0.0;
   double account_equity = AccountInfoDouble(ACCOUNT_EQUITY);
   
   for(int i = 0; i < (int)PositionsTotal(); i++)
   {
      ulong ticket = PositionGetTicket((uint)i);
      if(PositionSelectByTicket(ticket))
      {
         if(PositionGetString(POSITION_SYMBOL) == symbol)
         {
            double position_value = PositionGetDouble(POSITION_VOLUME) * PositionGetDouble(POSITION_PRICE_CURRENT);
            total_exposure += position_value;
         }
      }
   }
   
   return account_equity > 0 ? (total_exposure / account_equity) * 100.0 : 0.0;
}

//+------------------------------------------------------------------+
//| Get Current Leverage                                            |
//+------------------------------------------------------------------+
double GetCurrentLeverage()
{
   // Calculate current leverage ratio
   double account_equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double margin_used = AccountInfoDouble(ACCOUNT_MARGIN);
   
   return margin_used > 0 ? account_equity / margin_used : 1.0;
}

//+------------------------------------------------------------------+
//| Get Peak Equity                                                 |
//+------------------------------------------------------------------+
double GetPeakEquity()
{
   // This would need to be tracked and stored
   // For now, return current balance as simplified peak
   return AccountInfoDouble(ACCOUNT_BALANCE);
}

//+------------------------------------------------------------------+
//| Get Symbol Volatility                                          |
//+------------------------------------------------------------------+
double GetSymbolVolatility(string symbol)
{
   // Calculate simple volatility based on recent price movements
   // This is a simplified implementation
   double volatility = 0.02; // 2% default volatility
   
   // Would calculate actual volatility from historical data
   // using standard deviation of returns
   
   return volatility;
}

//+------------------------------------------------------------------+
//| Get Symbol ATR                                                  |
//+------------------------------------------------------------------+
double GetSymbolATR(string symbol)
{
   // Calculate Average True Range (simplified)
   // This would use actual ATR indicator calculation
   double atr = 0.001; // Default ATR value
   
   // Would calculate actual ATR from historical data
   
   return atr;
}

//+------------------------------------------------------------------+
//| Get Pip Value                                                   |
//+------------------------------------------------------------------+
double GetPipValue(string symbol)
{
   // Get pip value for symbol (simplified)
   double pip_value = 0.0001; // Default for most forex pairs
   
   // Adjust for JPY pairs
   if(StringFind(symbol, "JPY") >= 0)
   {
      pip_value = 0.01;
   }
   
   // Would get actual pip value from symbol specifications
   
   return pip_value;
}

//+------------------------------------------------------------------+
//| Position Management Functions                                    |
//+------------------------------------------------------------------+
#define TRADE_RETRY_COUNT    3
#define TRADE_RETRY_DELAY    1000  // milliseconds
#define MAX_SLIPPAGE         10    // points
#define MIN_STOP_LEVEL       10    // points

//+------------------------------------------------------------------+
//| Enhanced Order Types for Advanced Order Management              |
//+------------------------------------------------------------------+
enum ENUM_API_ORDER_TYPE
{
   API_ORDER_TYPE_BUY = 0,           // Market Buy
   API_ORDER_TYPE_SELL = 1,          // Market Sell
   API_ORDER_TYPE_BUY_LIMIT = 2,     // Buy Limit
   API_ORDER_TYPE_SELL_LIMIT = 3,    // Sell Limit
   API_ORDER_TYPE_BUY_STOP = 4,      // Buy Stop
   API_ORDER_TYPE_SELL_STOP = 5,     // Sell Stop
   API_ORDER_TYPE_BUY_STOP_LIMIT = 6, // Buy Stop Limit
   API_ORDER_TYPE_SELL_STOP_LIMIT = 7 // Sell Stop Limit
};

//+------------------------------------------------------------------+
//| Order State Enumeration                                          |
//+------------------------------------------------------------------+
enum API_ENUM_ORDER_STATE
{
   API_ORDER_STATE_PENDING = 0,      // Order is pending
   API_ORDER_STATE_FILLED = 1,       // Order is filled
   API_ORDER_STATE_CANCELLED = 2,    // Order is cancelled
   API_ORDER_STATE_REJECTED = 3,     // Order is rejected
   API_ORDER_STATE_EXPIRED = 4,      // Order is expired
   API_ORDER_STATE_PARTIAL = 5       // Order is partially filled
};

//+------------------------------------------------------------------+
//| TradingUtils Class                                               |
//+------------------------------------------------------------------+
class TradingUtils
{
private:
   CTrade            m_trade;          // Trade object
   CPositionInfo     m_position;       // Position info object
   COrderInfo        m_order;          // Order info object
   
   // Private methods
   bool              ValidateTradeRequest(const ApiTradeRequest &request);
   double            NormalizePrice(string symbol, double price);
   double            NormalizeVolume(string symbol, double volume);
   bool              CheckMarketHours(string symbol);
   bool              CheckTradingAllowed();

public:
   // Constructor
                     TradingUtils();
                     
   // Trade execution methods
   ApiTradeResult    ExecuteMarketOrder(const ApiTradeRequest &request);
   ApiTradeResult    ExecutePendingOrder(const ApiTradeRequest &request);
   ApiTradeResult    ExecuteLimitOrder(const ApiTradeRequest &request);
   ApiTradeResult    ExecuteStopOrder(const ApiTradeRequest &request);
   ApiTradeResult    ExecuteStopLimitOrder(const ApiTradeRequest &request);
   ApiTradeResult    ModifyPosition(ulong ticket, double stop_loss, double take_profit);
   ApiTradeResult    ModifyOrder(ulong ticket, double price, double stop_loss, double take_profit, datetime expiration);
   ApiTradeResult    ClosePosition(ulong ticket, double volume = 0);
   ApiTradeResult    ClosePositionPartial(ulong ticket, double volume);
   ApiTradeResult    CancelOrder(ulong ticket);
   
   // Advanced order management
   ApiTradeResult    ExecuteOrderByType(const ApiTradeRequest &request);
   bool              IsOrderPending(ulong ticket);
   API_ENUM_ORDER_STATE  GetOrderState(ulong ticket);
   string            GetOrderStateDescription(API_ENUM_ORDER_STATE state);
   string            ErrorDescription(int error_code);
   
   // Information methods
   ApiAccountInfo    GetAccountInfo();
   bool              GetPositionInfo(ulong ticket, ApiPositionInfo &position);
   bool              GetAllPositions(ApiPositionInfo &positions[]);
   int               GetPositionsCount(string symbol = "");
   
   // Utility methods
   double            CalculatePositionSize(double risk_percent, double stop_loss_pips, string symbol);
   double            GetPipValue(string symbol);
   double            PointsToPrice(string symbol, int points);
   int               PriceToPoints(string symbol, double price_diff);
   bool              IsMarketOpen(string symbol);
   
   // Validation methods
   bool              ValidateSymbol(string symbol);
   bool              ValidateVolume(string symbol, double volume);
   bool              ValidateStopLoss(string symbol, int order_type, double price, double stop_loss);
   bool              ValidateTakeProfit(string symbol, int order_type, double price, double take_profit);
   
   // JSON conversion methods
   string            TradeRequestToJson(const ApiTradeRequest &request);
   string            TradeResultToJson(const ApiTradeResult &result);
   string            AccountInfoToJson(const ApiAccountInfo &account);
   string            PositionInfoToJson(const ApiPositionInfo &position);
};

//+------------------------------------------------------------------+
//| Constructor                                                      |
//+------------------------------------------------------------------+
TradingUtils::TradingUtils()
{
   m_trade.SetExpertMagicNumber(0);
   m_trade.SetDeviationInPoints(MAX_SLIPPAGE);
   m_trade.SetTypeFilling(ORDER_FILLING_FOK);
}

//+------------------------------------------------------------------+
//| Execute Market Order                                             |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ExecuteMarketOrder(const ApiTradeRequest &request)
{
   ApiTradeResult result;
   
   if(!ValidateTradeRequest(request))
   {
      result.error = "Invalid trade request parameters";
      return result;
   }
   
   if(!CheckTradingAllowed())
   {
      result.error = "Trading not allowed";
      return result;
   }
   
   double volume = NormalizeVolume(request.symbol, request.volume);
   double stop_loss = NormalizePrice(request.symbol, request.stop_loss);
   double take_profit = NormalizePrice(request.symbol, request.take_profit);
   
   bool trade_result = false;
   
   if(request.order_type == ORDER_TYPE_BUY)
   {
      trade_result = m_trade.Buy(volume, request.symbol, 0, stop_loss, take_profit, request.comment);
   }
   else if(request.order_type == ORDER_TYPE_SELL)
   {
      trade_result = m_trade.Sell(volume, request.symbol, 0, stop_loss, take_profit, request.comment);
   }
   
   if(trade_result)
   {
      result.success = true;
      result.ticket = m_trade.ResultOrder();
      result.price = m_trade.ResultPrice();
      result.volume = m_trade.ResultVolume();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Trade execution failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Execute Pending Order                                            |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ExecutePendingOrder(const ApiTradeRequest &request)
{
   ApiTradeResult result;
   
   if(!ValidateTradeRequest(request))
   {
      result.error = "Invalid trade request parameters";
      return result;
   }
   
   double volume = NormalizeVolume(request.symbol, request.volume);
   double price = NormalizePrice(request.symbol, request.price);
   double stop_loss = NormalizePrice(request.symbol, request.stop_loss);
   double take_profit = NormalizePrice(request.symbol, request.take_profit);
   
   bool trade_result = m_trade.OrderOpen(request.symbol, 
                                        (ENUM_ORDER_TYPE)request.order_type,
                                        volume, 0, price, stop_loss, take_profit,
                                        ORDER_TIME_GTC, request.expiration, request.comment);
   
   if(trade_result)
   {
      result.success = true;
      result.ticket = m_trade.ResultOrder();
      result.price = price;
      result.volume = volume;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Pending order failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Modify Position                                                  |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ModifyPosition(ulong ticket, double stop_loss, double take_profit)
{
   ApiTradeResult result;
   
   if(!m_position.SelectByTicket(ticket))
   {
      result.error = "Position not found";
      return result;
   }
   
   string symbol = m_position.Symbol();
   double normalized_sl = NormalizePrice(symbol, stop_loss);
   double normalized_tp = NormalizePrice(symbol, take_profit);
   
   bool modify_result = m_trade.PositionModify(ticket, normalized_sl, normalized_tp);
   
   if(modify_result)
   {
      result.success = true;
      result.ticket = ticket;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Position modification failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Close Position                                                   |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ClosePosition(ulong ticket, double volume = 0)
{
   ApiTradeResult result;
   
   if(!m_position.SelectByTicket(ticket))
   {
      result.error = "Position not found";
      return result;
   }
   
   double close_volume = (volume > 0) ? volume : m_position.Volume();
   bool close_result = m_trade.PositionClose(ticket, MAX_SLIPPAGE);
   
   if(close_result)
   {
      result.success = true;
      result.ticket = ticket;
      result.price = m_trade.ResultPrice();
      result.volume = close_volume;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Position close failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Get Account Information                                          |
//+------------------------------------------------------------------+
ApiAccountInfo TradingUtils::GetAccountInfo()
{
   ApiAccountInfo account;
   
   account.balance = AccountInfoDouble(ACCOUNT_BALANCE);
   account.equity = AccountInfoDouble(ACCOUNT_EQUITY);
   account.margin = AccountInfoDouble(ACCOUNT_MARGIN);
   account.free_margin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   account.margin_level = AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
   account.profit = AccountInfoDouble(ACCOUNT_PROFIT);
   account.currency = AccountInfoString(ACCOUNT_CURRENCY);
   account.leverage = (int)AccountInfoInteger(ACCOUNT_LEVERAGE);
   account.company = AccountInfoString(ACCOUNT_COMPANY);
   account.server = AccountInfoString(ACCOUNT_SERVER);
   
   return account;
}

//+------------------------------------------------------------------+
//| Get Position Information                                         |
//+------------------------------------------------------------------+
bool TradingUtils::GetPositionInfo(ulong ticket, ApiPositionInfo &position)
{
   if(!m_position.SelectByTicket(ticket))
   {
      return false;
   }
   
   position.ticket = ticket;
   position.symbol = m_position.Symbol();
   position.type = (int)m_position.PositionType();
   position.volume = m_position.Volume();
   position.price_open = m_position.PriceOpen();
   position.price_current = m_position.PriceCurrent();
   position.stop_loss = m_position.StopLoss();
   position.take_profit = m_position.TakeProfit();
   position.profit = m_position.Profit();
   position.swap = m_position.Swap();
   position.commission = m_position.Commission();
   position.time_open = m_position.Time();
   position.comment = m_position.Comment();
   position.magic = (int)m_position.Magic();
   
   return true;
}

//+------------------------------------------------------------------+
//| Calculate Position Size                                          |
//+------------------------------------------------------------------+
double TradingUtils::CalculatePositionSize(double risk_percent, double stop_loss_pips, string symbol)
{
   if(risk_percent <= 0 || stop_loss_pips <= 0)
      return 0;
   
   double account_balance = AccountInfoDouble(ACCOUNT_BALANCE);
   double risk_amount = account_balance * (risk_percent / 100.0);
   
   double pip_value = GetPipValue(symbol);
   double stop_loss_amount = stop_loss_pips * pip_value;
   
   if(stop_loss_amount <= 0)
      return 0;
   
   double position_size = risk_amount / stop_loss_amount;
   
   return NormalizeVolume(symbol, position_size);
}

//+------------------------------------------------------------------+
//| Get Pip Value                                                    |
//+------------------------------------------------------------------+
double TradingUtils::GetPipValue(string symbol)
{
   double tick_size = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   double tick_value = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   double point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   
   if(tick_size > 0 && point > 0)
   {
      return (tick_value * point) / tick_size;
   }
   
   return 0;
}

//+------------------------------------------------------------------+
//| Validate Trade Request                                           |
//+------------------------------------------------------------------+
bool TradingUtils::ValidateTradeRequest(const ApiTradeRequest &request)
{
   if(!ValidateSymbol(request.symbol))
      return false;
      
   if(!ValidateVolume(request.symbol, request.volume))
      return false;
      
   if(request.stop_loss > 0 && !ValidateStopLoss(request.symbol, request.order_type, request.price, request.stop_loss))
      return false;
      
   if(request.take_profit > 0 && !ValidateTakeProfit(request.symbol, request.order_type, request.price, request.take_profit))
      return false;
   
   return true;
}

//+------------------------------------------------------------------+
//| Normalize Price                                                  |
//+------------------------------------------------------------------+
double TradingUtils::NormalizePrice(string symbol, double price)
{
   if(price <= 0)
      return 0;
      
   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   return NormalizeDouble(price, digits);
}

//+------------------------------------------------------------------+
//| Normalize Volume                                                 |
//+------------------------------------------------------------------+
double TradingUtils::NormalizeVolume(string symbol, double volume)
{
   double min_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   double max_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   double volume_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
   
   if(volume < min_volume)
      return min_volume;
      
   if(volume > max_volume)
      return max_volume;
   
   return NormalizeDouble(MathRound(volume / volume_step) * volume_step, 2);
}

//+------------------------------------------------------------------+
//| Check Trading Allowed                                            |
//+------------------------------------------------------------------+
bool TradingUtils::CheckTradingAllowed()
{
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED))
   {
      Print("Trading not allowed in terminal");
      return false;
   }
   
   if(!MQLInfoInteger(MQL_TRADE_ALLOWED))
   {
      Print("Trading not allowed for EA");
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Symbol                                                  |
//+------------------------------------------------------------------+
bool TradingUtils::ValidateSymbol(string symbol)
{
   return SymbolSelect(symbol, true);
}

//+------------------------------------------------------------------+
//| Validate Volume                                                  |
//+------------------------------------------------------------------+
bool TradingUtils::ValidateVolume(string symbol, double volume)
{
   double min_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   double max_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   double volume_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
   
   if(volume < min_volume)
   {
      Print("Volume ", volume, " is below minimum ", min_volume, " for ", symbol);
      return false;
   }
   
   if(volume > max_volume)
   {
      Print("Volume ", volume, " exceeds maximum ", max_volume, " for ", symbol);
      return false;
   }
   
   // Check if volume is a multiple of volume step
   double remainder = fmod(volume, volume_step);
   if(remainder > 0.000001) // Small tolerance for floating point precision
   {
      Print("Volume ", volume, " is not a multiple of volume step ", volume_step, " for ", symbol);
      return false;
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Stop Loss                                               |
//+------------------------------------------------------------------+
bool TradingUtils::ValidateStopLoss(string symbol, int order_type, double price, double stop_loss)
{
   if(stop_loss <= 0)
      return true; // No stop loss is valid
   
   double current_price = (order_type == ORDER_TYPE_BUY) ? 
                         SymbolInfoDouble(symbol, SYMBOL_ASK) : 
                         SymbolInfoDouble(symbol, SYMBOL_BID);
   
   int stops_level = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL);
   double point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   double min_distance = stops_level * point;
   
   if(order_type == ORDER_TYPE_BUY || order_type == ORDER_TYPE_BUY_LIMIT || order_type == ORDER_TYPE_BUY_STOP)
   {
      if(stop_loss >= current_price - min_distance)
      {
         Print("Stop loss too close to current price for buy order");
         return false;
      }
   }
   else
   {
      if(stop_loss <= current_price + min_distance)
      {
         Print("Stop loss too close to current price for sell order");
         return false;
      }
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Validate Take Profit                                             |
//+------------------------------------------------------------------+
bool TradingUtils::ValidateTakeProfit(string symbol, int order_type, double price, double take_profit)
{
   if(take_profit <= 0)
      return true; // No take profit is valid
   
   double current_price = (order_type == ORDER_TYPE_BUY) ? 
                         SymbolInfoDouble(symbol, SYMBOL_ASK) : 
                         SymbolInfoDouble(symbol, SYMBOL_BID);
   
   int stops_level = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL);
   double point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   double min_distance = stops_level * point;
   
   if(order_type == ORDER_TYPE_BUY || order_type == ORDER_TYPE_BUY_LIMIT || order_type == ORDER_TYPE_BUY_STOP)
   {
      if(take_profit <= current_price + min_distance)
      {
         Print("Take profit too close to current price for buy order");
         return false;
      }
   }
   else
   {
      if(take_profit >= current_price - min_distance)
      {
         Print("Take profit too close to current price for sell order");
         return false;
      }
   }
   
   return true;
}

//+------------------------------------------------------------------+
//| Convert Trade Request to JSON                                    |
//+------------------------------------------------------------------+
string TradingUtils::TradeRequestToJson(const ApiTradeRequest &request)
{
   string json = "{";
   json += "\"symbol\":\"" + request.symbol + "\",";
   json += "\"volume\":" + DoubleToString(request.volume, 2) + ",";
   json += "\"order_type\":" + IntegerToString(request.order_type) + ",";
   json += "\"price\":" + DoubleToString(request.price, 5) + ",";
   json += "\"stop_loss\":" + DoubleToString(request.stop_loss, 5) + ",";
   json += "\"take_profit\":" + DoubleToString(request.take_profit, 5) + ",";
   json += "\"comment\":\"" + request.comment + "\",";
   json += "\"magic_number\":" + IntegerToString(request.magic_number);
   json += "}";
   
   return json;
}

//+------------------------------------------------------------------+
//| Convert Account Info to JSON                                     |
//+------------------------------------------------------------------+
string TradingUtils::AccountInfoToJson(const ApiAccountInfo &account)
{
   string json = "{";
   json += "\"balance\":" + DoubleToString(account.balance, 2) + ",";
   json += "\"equity\":" + DoubleToString(account.equity, 2) + ",";
   json += "\"margin\":" + DoubleToString(account.margin, 2) + ",";
   json += "\"free_margin\":" + DoubleToString(account.free_margin, 2) + ",";
   json += "\"margin_level\":" + DoubleToString(account.margin_level, 2) + ",";
   json += "\"profit\":" + DoubleToString(account.profit, 2) + ",";
   json += "\"currency\":\"" + account.currency + "\",";
   json += "\"leverage\":" + IntegerToString(account.leverage) + ",";
   json += "\"company\":\"" + account.company + "\",";
   json += "\"server\":\"" + account.server + "\"";
   json += "}";
   
   return json;
}

//+------------------------------------------------------------------+
//| Execute Limit Order                                              |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ExecuteLimitOrder(const ApiTradeRequest &request)
{
   ApiTradeResult result;
   
   if(!ValidateTradeRequest(request))
   {
      result.error = "Invalid limit order request parameters";
      return result;
   }
   
   if(request.price <= 0)
   {
      result.error = "Limit order requires valid price";
      return result;
   }
   
   double volume = NormalizeVolume(request.symbol, request.volume);
   double price = NormalizePrice(request.symbol, request.price);
   double stop_loss = NormalizePrice(request.symbol, request.stop_loss);
   double take_profit = NormalizePrice(request.symbol, request.take_profit);
   
   ENUM_ORDER_TYPE order_type = (request.order_type == API_ORDER_TYPE_BUY_LIMIT) ? ORDER_TYPE_BUY_LIMIT : ORDER_TYPE_SELL_LIMIT;
   
   bool trade_result = m_trade.OrderOpen(request.symbol, order_type, volume, 0, price, 
                                        stop_loss, take_profit, ORDER_TIME_GTC, 
                                        request.expiration, request.comment);
   
   if(trade_result)
   {
      result.success = true;
      result.ticket = m_trade.ResultOrder();
      result.price = price;
      result.volume = volume;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Limit order failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Execute Stop Order                                               |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ExecuteStopOrder(const ApiTradeRequest &request)
{
   ApiTradeResult result;
   
   if(!ValidateTradeRequest(request))
   {
      result.error = "Invalid stop order request parameters";
      return result;
   }
   
   if(request.price <= 0)
   {
      result.error = "Stop order requires valid price";
      return result;
   }
   
   double volume = NormalizeVolume(request.symbol, request.volume);
   double price = NormalizePrice(request.symbol, request.price);
   double stop_loss = NormalizePrice(request.symbol, request.stop_loss);
   double take_profit = NormalizePrice(request.symbol, request.take_profit);
   
   ENUM_ORDER_TYPE order_type = (request.order_type == API_ORDER_TYPE_BUY_STOP) ? ORDER_TYPE_BUY_STOP : ORDER_TYPE_SELL_STOP;
   
   bool trade_result = m_trade.OrderOpen(request.symbol, order_type, volume, 0, price, 
                                        stop_loss, take_profit, ORDER_TIME_GTC, 
                                        request.expiration, request.comment);
   
   if(trade_result)
   {
      result.success = true;
      result.ticket = m_trade.ResultOrder();
      result.price = price;
      result.volume = volume;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Stop order failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Execute Stop Limit Order                                         |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ExecuteStopLimitOrder(const ApiTradeRequest &request)
{
   ApiTradeResult result;
   
   if(!ValidateTradeRequest(request))
   {
      result.error = "Invalid stop limit order request parameters";
      return result;
   }
   
   if(request.price <= 0)
   {
      result.error = "Stop limit order requires valid price";
      return result;
   }
   
   double volume = NormalizeVolume(request.symbol, request.volume);
   double price = NormalizePrice(request.symbol, request.price);
   double stop_loss = NormalizePrice(request.symbol, request.stop_loss);
   double take_profit = NormalizePrice(request.symbol, request.take_profit);
   
   ENUM_ORDER_TYPE order_type = (request.order_type == API_ORDER_TYPE_BUY_STOP_LIMIT) ? ORDER_TYPE_BUY_STOP_LIMIT : ORDER_TYPE_SELL_STOP_LIMIT;
   
   bool trade_result = m_trade.OrderOpen(request.symbol, order_type, volume, 0, price, 
                                        stop_loss, take_profit, ORDER_TIME_GTC, 
                                        request.expiration, request.comment);
   
   if(trade_result)
   {
      result.success = true;
      result.ticket = m_trade.ResultOrder();
      result.price = price;
      result.volume = volume;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Stop limit order failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Execute Order By Type (Universal Order Execution)               |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ExecuteOrderByType(const ApiTradeRequest &request)
{
   ApiTradeResult result;
   
   switch(request.order_type)
   {
      case API_ORDER_TYPE_BUY:
      case API_ORDER_TYPE_SELL:
         return ExecuteMarketOrder(request);
         
      case API_ORDER_TYPE_BUY_LIMIT:
      case API_ORDER_TYPE_SELL_LIMIT:
         return ExecuteLimitOrder(request);
         
      case API_ORDER_TYPE_BUY_STOP:
      case API_ORDER_TYPE_SELL_STOP:
         return ExecuteStopOrder(request);
         
      case API_ORDER_TYPE_BUY_STOP_LIMIT:
      case API_ORDER_TYPE_SELL_STOP_LIMIT:
         return ExecuteStopLimitOrder(request);
         
      default:
         result.error = "Unsupported order type: " + IntegerToString(request.order_type);
         return result;
   }
}

//+------------------------------------------------------------------+
//| Modify Order                                                     |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ModifyOrder(ulong ticket, double price, double stop_loss, double take_profit, datetime expiration)
{
   ApiTradeResult result;
   
   if(!m_order.Select(ticket))
   {
      result.error = "Order not found";
      return result;
   }
   
   string symbol = m_order.Symbol();
   double normalized_price = NormalizePrice(symbol, price);
   double normalized_sl = NormalizePrice(symbol, stop_loss);
   double normalized_tp = NormalizePrice(symbol, take_profit);
   
   bool modify_result = m_trade.OrderModify(ticket, normalized_price, normalized_sl, normalized_tp, 
                                           ORDER_TIME_GTC, expiration);
   
   if(modify_result)
   {
      result.success = true;
      result.ticket = ticket;
      result.price = normalized_price;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Order modification failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Close Position Partial                                           |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::ClosePositionPartial(ulong ticket, double volume)
{
   ApiTradeResult result;
   
   if(!m_position.SelectByTicket(ticket))
   {
      result.error = "Position not found";
      return result;
   }
   
   if(volume <= 0)
   {
      result.error = "Invalid volume for partial close";
      return result;
   }
   
   double position_volume = m_position.Volume();
   if(volume >= position_volume)
   {
      result.error = "Partial close volume cannot be greater than or equal to position volume";
      return result;
   }
   
   string symbol = m_position.Symbol();
   double normalized_volume = NormalizeVolume(symbol, volume);
   
   bool close_result = m_trade.PositionClosePartial(ticket, normalized_volume, MAX_SLIPPAGE);
   
   if(close_result)
   {
      result.success = true;
      result.ticket = ticket;
      result.price = m_trade.ResultPrice();
      result.volume = normalized_volume;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Partial position close failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Cancel Order                                                     |
//+------------------------------------------------------------------+
ApiTradeResult TradingUtils::CancelOrder(ulong ticket)
{
   ApiTradeResult result;
   
   if(!m_order.Select(ticket))
   {
      result.error = "Order not found";
      return result;
   }
   
   bool cancel_result = m_trade.OrderDelete(ticket);
   
   if(cancel_result)
   {
      result.success = true;
      result.ticket = ticket;
      result.retcode = (int)m_trade.ResultRetcode();
   }
   else
   {
      result.success = false;
      result.error = "Order cancellation failed: " + m_trade.ResultComment();
      result.retcode = (int)m_trade.ResultRetcode();
   }
   
   return result;
}

//+------------------------------------------------------------------+
//| Check if Order is Pending                                        |
//+------------------------------------------------------------------+
bool TradingUtils::IsOrderPending(ulong ticket)
{
   if(!m_order.Select(ticket))
      return false;
   
   ENUM_ORDER_STATE state = (ENUM_ORDER_STATE)m_order.State();
   return (state == ORDER_STATE_PLACED || state == ORDER_STATE_REQUEST_ADD || 
           state == ORDER_STATE_REQUEST_MODIFY || state == ORDER_STATE_REQUEST_CANCEL);
}

//+------------------------------------------------------------------+
//| Get Order State                                                  |
//+------------------------------------------------------------------+
API_ENUM_ORDER_STATE TradingUtils::GetOrderState(ulong ticket)
{
   if(!m_order.Select(ticket))
      return API_ORDER_STATE_REJECTED;
   
   ENUM_ORDER_STATE mt5_state = (ENUM_ORDER_STATE)m_order.State();
   
   // Map MT5 order states to our API states
   switch(mt5_state)
   {
      case ORDER_STATE_STARTED:
      case ORDER_STATE_PLACED:
      case ORDER_STATE_REQUEST_ADD:
      case ORDER_STATE_REQUEST_MODIFY:
         return API_ORDER_STATE_PENDING;
         
      case ORDER_STATE_FILLED:
         return API_ORDER_STATE_FILLED;
         
      case ORDER_STATE_CANCELED:
      case ORDER_STATE_REQUEST_CANCEL:
         return API_ORDER_STATE_CANCELLED;
         
      case ORDER_STATE_REJECTED:
         return API_ORDER_STATE_REJECTED;
         
      case ORDER_STATE_EXPIRED:
         return API_ORDER_STATE_EXPIRED;
         
      case ORDER_STATE_PARTIAL:
         return API_ORDER_STATE_PARTIAL;
         
      default:
         return API_ORDER_STATE_REJECTED;
   }
}

//+------------------------------------------------------------------+
//| Get Order State Description                                      |
//+------------------------------------------------------------------+
string TradingUtils::GetOrderStateDescription(API_ENUM_ORDER_STATE state)
{
   switch(state)
   {
      case API_ORDER_STATE_PENDING:   return "Order is pending";
      case API_ORDER_STATE_FILLED:    return "Order is filled";
      case API_ORDER_STATE_CANCELLED: return "Order is cancelled";
      case API_ORDER_STATE_REJECTED:  return "Order is rejected";
      case API_ORDER_STATE_EXPIRED:   return "Order is expired";
      case API_ORDER_STATE_PARTIAL:   return "Order is partially filled";
      default:                    return "Unknown order state";
   }
}

//+------------------------------------------------------------------+
//| Error Description Function                                       |
//+------------------------------------------------------------------+
string TradingUtils::ErrorDescription(int error_code)
{
   switch(error_code)
   {
      case 0:     return "Success";
      case 4756:  return "Invalid request";
      case 4757:  return "Request failed";
      case 4758:  return "Request cancelled by trader";
      case 4759:  return "Order placed";
      case 4760:  return "Order modified";
      case 4761:  return "Order cancelled";
      case 4762:  return "Position opened";
      case 4763:  return "Position modified";
      case 4764:  return "Position closed";
      case 4765:  return "Position closed partially";
      case 4766:  return "Order activated";
      case 4767:  return "Order expired";
      case 4768:  return "Invalid order parameters";
      case 4769:  return "Insufficient funds";
      case 4770:  return "Invalid stops";
      case 4771:  return "Invalid trade volume";
      case 4772:  return "Market is closed";
      case 4773:  return "Trade is disabled";
      case 4774:  return "Not enough money";
      case 4775:  return "Price changed";
      case 4776:  return "Off quotes";
      case 4777:  return "Broker is busy";
      case 4778:  return "Requote";
      case 4779:  return "Order is locked";
      case 4780:  return "Long positions only allowed";
      case 4781:  return "Too many requests";
      case 4782:  return "Request timeout";
      case 4783:  return "Invalid price";
      case 4784:  return "Invalid stops";
      case 4785:  return "Invalid trade volume";
      case 4786:  return "Autotrading disabled";
      case 4787:  return "Market is closed";
      case 4788:  return "No connection with trade server";
      case 4789:  return "Not enough rights";
      case 4790:  return "Autotrading disabled by server";
      case 4791:  return "Autotrading disabled by client";
      case 4792:  return "Request locked for processing";
      case 4793:  return "Order or position frozen";
      case 4794:  return "Invalid order filling type";
      case 4795:  return "No connection with order management";
      case 4796:  return "Symbol not found";
      case 4797:  return "Invalid price";
      case 4798:  return "Invalid stops";
      case 4799:  return "Invalid trade volume";
      case 4800:  return "Invalid expiration";
      case 4801:  return "Order state changed";
      case 4802:  return "Request timeout";
      case 4803:  return "Invalid account";
      case 4804:  return "Request rejected";
      case 4805:  return "Request cancelled by timeout";
      case 4806:  return "Invalid request";
      case 4807:  return "Request error";
      case 4808:  return "Max volume exceeded";
      case 4809:  return "Order not found";
      case 4810:  return "Position not found";
      case 4811:  return "Deal not found";
      case 4812:  return "Request processing error";
      case 4813:  return "Request cancelled by timeout";
      case 4814:  return "Invalid request";
      default:    return "Error " + IntegerToString(error_code) + ": " + ErrorDescription(error_code);
   }
}

//+------------------------------------------------------------------+
//| Convert Position Info to JSON                                    |
//+------------------------------------------------------------------+
string TradingUtils::PositionInfoToJson(const ApiPositionInfo &position)
{
   string json = "{";
   json += "\"ticket\":" + IntegerToString(position.ticket) + ",";
   json += "\"symbol\":\"" + position.symbol + "\",";
   json += "\"type\":" + IntegerToString(position.type) + ",";
   json += "\"volume\":" + DoubleToString(position.volume, 2) + ",";
   json += "\"price_open\":" + DoubleToString(position.price_open, 5) + ",";
   json += "\"price_current\":" + DoubleToString(position.price_current, 5) + ",";
   json += "\"stop_loss\":" + DoubleToString(position.stop_loss, 5) + ",";
   json += "\"take_profit\":" + DoubleToString(position.take_profit, 5) + ",";
   json += "\"profit\":" + DoubleToString(position.profit, 2) + ",";
   json += "\"swap\":" + DoubleToString(position.swap, 2) + ",";
   json += "\"commission\":" + DoubleToString(position.commission, 2) + ",";
   json += "\"time_open\":" + IntegerToString(position.time_open) + ",";
   json += "\"comment\":\"" + position.comment + "\",";
   json += "\"magic\":" + IntegerToString(position.magic);
   json += "}";
   
   return json;
}
