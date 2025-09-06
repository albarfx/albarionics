// API service for MT5 Trading System Dashboard

import axios, { AxiosInstance, AxiosResponse } from 'axios';
import {
  Strategy,
  StrategyStatus,
  ExecutorStatus,
  Trade,
  PortfolioMetrics,
  RiskMetrics,
  SystemHealth,
  MarketData,
  ApiResponse,
  CreateStrategyRequest,
  UpdateStrategyRequest,
} from '../types';

class ApiService {
  private api: AxiosInstance;

  constructor() {
    this.api = axios.create({
      baseURL: '/api/v1',
      timeout: 10000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Request interceptor for auth
    this.api.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem('auth_token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor for error handling
    this.api.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response?.status === 401) {
          localStorage.removeItem('auth_token');
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }

  // Advanced Strategies API
  async getStrategies(params?: {
    skip?: number;
    limit?: number;
    strategy_type?: string;
    is_active?: boolean;
  }): Promise<ApiResponse<Strategy[]>> {
    const response: AxiosResponse<ApiResponse<Strategy[]>> = await this.api.get(
      '/advanced-strategies/strategies',
      { params }
    );
    return response.data;
  }

  async getStrategy(id: string): Promise<ApiResponse<Strategy>> {
    const response: AxiosResponse<ApiResponse<Strategy>> = await this.api.get(
      `/advanced-strategies/strategies/${id}`
    );
    return response.data;
  }

  async createStrategy(data: CreateStrategyRequest): Promise<ApiResponse<Strategy>> {
    const response: AxiosResponse<ApiResponse<Strategy>> = await this.api.post(
      '/advanced-strategies/strategies',
      data
    );
    return response.data;
  }

  async updateStrategy(id: string, data: UpdateStrategyRequest): Promise<ApiResponse<Strategy>> {
    const response: AxiosResponse<ApiResponse<Strategy>> = await this.api.put(
      `/advanced-strategies/strategies/${id}`,
      data
    );
    return response.data;
  }

  async deleteStrategy(id: string): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.delete(
      `/advanced-strategies/strategies/${id}`
    );
    return response.data;
  }

  async startStrategy(id: string): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.post(
      `/advanced-strategies/strategies/${id}/start`
    );
    return response.data;
  }

  async stopStrategy(id: string): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.post(
      `/advanced-strategies/strategies/${id}/stop`
    );
    return response.data;
  }

  async getStrategyStatus(id: string): Promise<ApiResponse<StrategyStatus>> {
    const response: AxiosResponse<ApiResponse<StrategyStatus>> = await this.api.get(
      `/advanced-strategies/strategies/${id}/status`
    );
    return response.data;
  }

  // Strategy Executor API
  async getExecutorStatus(): Promise<ApiResponse<ExecutorStatus>> {
    const response: AxiosResponse<ApiResponse<ExecutorStatus>> = await this.api.get(
      '/advanced-strategies/executor/status'
    );
    return response.data;
  }

  async startExecutor(): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.post(
      '/advanced-strategies/executor/start'
    );
    return response.data;
  }

  async stopExecutor(): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.post(
      '/advanced-strategies/executor/stop'
    );
    return response.data;
  }

  async updateExecutorConfig(config: Record<string, any>): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.put(
      '/advanced-strategies/executor/config',
      config
    );
    return response.data;
  }

  async emergencyStop(): Promise<ApiResponse<void>> {
    const response: AxiosResponse<ApiResponse<void>> = await this.api.post(
      '/advanced-strategies/executor/emergency-stop'
    );
    return response.data;
  }

  async getStrategyTypes(): Promise<ApiResponse<Record<string, string>>> {
    const response: AxiosResponse<ApiResponse<Record<string, string>>> = await this.api.get(
      '/advanced-strategies/strategy-types'
    );
    return response.data;
  }

  // Trading API
  async getTrades(params?: {
    skip?: number;
    limit?: number;
    account_id?: string;
    symbol?: string;
    status?: string;
  }): Promise<ApiResponse<Trade[]>> {
    const response: AxiosResponse<ApiResponse<Trade[]>> = await this.api.get('/trading/trades', {
      params,
    });
    return response.data;
  }

  async getTradingStatus(account_id?: string): Promise<ApiResponse<any>> {
    const response: AxiosResponse<ApiResponse<any>> = await this.api.get('/trading/status', {
      params: { account_id },
    });
    return response.data;
  }

  // Portfolio & Performance API
  async getPortfolioMetrics(account_id?: string): Promise<PortfolioMetrics> {
    // Mock implementation - would integrate with actual performance API
    return {
      total_equity: 100000,
      total_pnl: 2500,
      daily_pnl: 150,
      open_positions: 5,
      total_trades: 127,
      win_rate: 0.68,
      sharpe_ratio: 1.45,
      max_drawdown: 0.08,
      current_drawdown: 0.02,
    };
  }

  // Risk Management API
  async getRiskMetrics(account_id?: string): Promise<RiskMetrics> {
    // Mock implementation - would integrate with actual risk API
    return {
      portfolio_var: 1250,
      portfolio_volatility: 0.15,
      concentration_risk: 0.25,
      correlation_risk: 0.35,
      leverage_ratio: 2.1,
      margin_usage: 0.45,
      risk_score: 0.6,
      risk_alerts: [
        {
          id: '1',
          type: 'warning',
          message: 'Portfolio concentration above 25% threshold',
          timestamp: new Date().toISOString(),
          acknowledged: false,
        },
      ],
    };
  }

  // System Health API
  async getSystemHealth(): Promise<SystemHealth> {
    try {
      const response: AxiosResponse<any> = await this.api.get('/health/detailed');
      return {
        api_status: 'healthy',
        database_status: 'healthy',
        mt5_connection: 'connected',
        redis_status: 'healthy',
        last_heartbeat: new Date().toISOString(),
        uptime: 86400,
        response_time: 25,
      };
    } catch (error) {
      return {
        api_status: 'down',
        database_status: 'down',
        mt5_connection: 'disconnected',
        redis_status: 'down',
        last_heartbeat: new Date().toISOString(),
        uptime: 0,
        response_time: 0,
      };
    }
  }

  // Market Data API
  async getMarketData(symbols?: string[]): Promise<Record<string, MarketData>> {
    // Mock implementation - would integrate with actual market data API
    const mockData: Record<string, MarketData> = {};
    const defaultSymbols = symbols || ['EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD'];

    defaultSymbols.forEach((symbol) => {
      const basePrice = symbol === 'EURUSD' ? 1.1 : symbol === 'GBPUSD' ? 1.25 : 110;
      const change = (Math.random() - 0.5) * 0.01;
      
      mockData[symbol] = {
        symbol,
        bid: basePrice - 0.0001,
        ask: basePrice + 0.0001,
        last: basePrice,
        change: change,
        change_percent: (change / basePrice) * 100,
        volume: Math.floor(Math.random() * 1000000),
        timestamp: new Date().toISOString(),
      };
    });

    return mockData;
  }

  // Authentication API
  async login(username: string, password: string): Promise<{ access_token: string; user: any }> {
    // Convert username to email format if needed
    const email = username.includes('@') ? username : `${username}@trading-system.com`;
    
    const response: AxiosResponse<{ access_token: string; user: any }> = await this.api.post('/auth/login', {
      email: email,
      password,
    });
    
    if (response.data.access_token) {
      localStorage.setItem('auth_token', response.data.access_token);
    }
    
    return response.data;
  }

  async logout(): Promise<void> {
    try {
      await this.api.post('/auth/logout');
    } finally {
      localStorage.removeItem('auth_token');
    }
  }

  async getCurrentUser(): Promise<any> {
    const response: AxiosResponse<any> = await this.api.get('/auth/me');
    return response.data;
  }

  // Utility methods
  isAuthenticated(): boolean {
    return !!localStorage.getItem('auth_token');
  }

  getAuthToken(): string | null {
    return localStorage.getItem('auth_token');
  }
}

// Export singleton instance
export const apiService = new ApiService();
export default apiService;
