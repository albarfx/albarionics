// Type definitions for MT5 Trading System Dashboard

export interface Strategy {
  id: string;
  name: string;
  strategy_type: 'trend_following' | 'market_making' | 'enhanced_mean_reversion';
  symbols: string[];
  timeframes: string[];
  parameters: Record<string, any>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface StrategyStatus {
  name: string;
  type: string;
  is_running: boolean;
  last_update: string | null;
  signals_generated: number;
  trades_executed: number;
  total_pnl: number;
  symbols: string[];
  timeframes: string[];
  positions_count: number;
  indicators_count: number;
  // Strategy-specific status
  current_inventory?: Record<string, number>;
  last_quotes?: Record<string, { bid: number; ask: number }>;
  reversion_statistics?: Record<string, any>;
  active_positions?: Record<string, any>;
}

export interface ExecutorStatus {
  is_running: boolean;
  active_strategies: number;
  execution_stats: {
    signals_processed: number;
    trades_executed: number;
    trades_rejected: number;
    errors_encountered: number;
    last_execution_time: string | null;
  };
  strategy_statuses: Record<string, StrategyStatus>;
  configuration: {
    execution_interval: number;
    max_concurrent_trades: number;
    risk_check_enabled: boolean;
  };
}

export interface Trade {
  id: string;
  trade_id: string;
  account_id: string;
  symbol: string;
  order_type: 'buy' | 'sell';
  volume: number;
  open_price: number;
  close_price?: number;
  profit?: number;
  status: 'open' | 'closed' | 'cancelled';
  opened_at: string;
  closed_at?: string;
  created_at: string;
  updated_at: string;
}

export interface PortfolioMetrics {
  total_equity: number;
  total_pnl: number;
  daily_pnl: number;
  open_positions: number;
  total_trades: number;
  win_rate: number;
  sharpe_ratio: number;
  max_drawdown: number;
  current_drawdown: number;
}

export interface RiskMetrics {
  portfolio_var: number;
  portfolio_volatility: number;
  concentration_risk: number;
  correlation_risk: number;
  leverage_ratio: number;
  margin_usage: number;
  risk_score: number;
  risk_alerts: RiskAlert[];
}

export interface RiskAlert {
  id: string;
  type: 'warning' | 'error' | 'info';
  message: string;
  timestamp: string;
  acknowledged: boolean;
}

export interface SystemHealth {
  api_status: 'healthy' | 'degraded' | 'down';
  database_status: 'healthy' | 'degraded' | 'down';
  mt5_connection: 'connected' | 'disconnected' | 'error';
  redis_status: 'healthy' | 'degraded' | 'down';
  last_heartbeat: string;
  uptime: number;
  response_time: number;
}

export interface MarketData {
  symbol: string;
  bid: number;
  ask: number;
  last: number;
  change: number;
  change_percent: number;
  volume: number;
  timestamp: string;
}

export interface ChartData {
  timestamp: string;
  value: number;
  label?: string;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message: string;
  metadata?: {
    total?: number;
    skip?: number;
    limit?: number;
  };
}

export interface WebSocketMessage {
  type: 'strategy_update' | 'portfolio_update' | 'risk_alert' | 'system_health' | 'market_data';
  data: any;
  timestamp: string;
}

export interface CreateStrategyRequest {
  name: string;
  strategy_type: string;
  symbols: string[];
  timeframes: string[];
  parameters: Record<string, any>;
  max_positions?: number;
  position_size_method?: string;
  position_size_value?: number;
  stop_loss_pct?: number;
  take_profit_pct?: number;
}

export interface UpdateStrategyRequest {
  name?: string;
  symbols?: string[];
  timeframes?: string[];
  parameters?: Record<string, any>;
  is_active?: boolean;
}

// Dashboard state types
export interface DashboardState {
  strategies: Strategy[];
  executorStatus: ExecutorStatus | null;
  portfolioMetrics: PortfolioMetrics | null;
  riskMetrics: RiskMetrics | null;
  systemHealth: SystemHealth | null;
  marketData: Record<string, MarketData>;
  isLoading: boolean;
  error: string | null;
}

// Theme and UI types
export interface ThemeMode {
  mode: 'light' | 'dark';
}

export interface NavigationItem {
  id: string;
  label: string;
  icon: string;
  path: string;
  badge?: number;
}

// Form types
export interface StrategyFormData {
  name: string;
  strategy_type: string;
  symbols: string[];
  timeframes: string[];
  parameters: Record<string, any>;
}

export interface StrategyParameters {
  // Common parameters
  ml_weight?: number;
  min_ml_confidence?: number;
  regime_adaptation?: boolean;
  
  // Market Making specific
  base_spread_bps?: number;
  max_spread_bps?: number;
  min_spread_bps?: number;
  inventory_limit?: number;
  quote_size?: number;
  max_quote_age?: number;
  
  // Mean Reversion specific
  bb_period?: number;
  bb_std_dev?: number;
  zscore_threshold?: number;
  zscore_exit_threshold?: number;
  min_reversion_probability?: number;
  correlation_threshold?: number;
  lookback_period?: number;
  
  // Trend Following specific
  fast_ma_period?: number;
  slow_ma_period?: number;
  trend_ma_period?: number;
  adx_period?: number;
  adx_threshold?: number;
  volume_ma_period?: number;
  min_trend_strength?: number;
}
