import React from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  LinearProgress,
} from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from 'recharts';

// Services
import { apiService } from '../../services/api';

// Mock data for charts
const portfolioAllocation = [
  { name: 'EURUSD', value: 35, color: '#1976d2' },
  { name: 'GBPUSD', value: 25, color: '#dc004e' },
  { name: 'USDJPY', value: 20, color: '#4caf50' },
  { name: 'AUDUSD', value: 15, color: '#ff9800' },
  { name: 'Cash', value: 5, color: '#9c27b0' },
];

const performanceData = [
  { month: 'Jan', pnl: 2500 },
  { month: 'Feb', pnl: 1800 },
  { month: 'Mar', pnl: 3200 },
  { month: 'Apr', pnl: -800 },
  { month: 'May', pnl: 4100 },
  { month: 'Jun', pnl: 2900 },
];

const Portfolio: React.FC = () => {
  // Fetch portfolio data
  const { data: portfolioMetrics } = useQuery({
    queryKey: ['portfolioMetrics'],
    queryFn: () => apiService.getPortfolioMetrics(),
    refetchInterval: 10000,
  });

  const { data: trades } = useQuery({
    queryKey: ['trades'],
    queryFn: () => apiService.getTrades({ limit: 10 }),
    refetchInterval: 5000,
  });

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
    }).format(value);
  };

  const formatPercentage = (value: number) => {
    return `${(value * 100).toFixed(2)}%`;
  };

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Typography variant="h4" gutterBottom>
        Portfolio Overview
      </Typography>

      <Grid container spacing={3}>
        {/* Portfolio Summary */}
        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Total Equity
              </Typography>
              <Typography variant="h4" color="primary">
                {formatCurrency(portfolioMetrics?.total_equity || 0)}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Account Balance
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Total P&L
              </Typography>
              <Typography 
                variant="h4" 
                color={(portfolioMetrics?.total_pnl || 0) >= 0 ? 'success.main' : 'error.main'}
              >
                {formatCurrency(portfolioMetrics?.total_pnl || 0)}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                All Time
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Open Positions
              </Typography>
              <Typography variant="h4">
                {portfolioMetrics?.open_positions || 0}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Active Trades
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Win Rate
              </Typography>
              <Typography variant="h4" color="success.main">
                {formatPercentage(portfolioMetrics?.win_rate || 0)}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Success Rate
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        {/* Portfolio Allocation Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Portfolio Allocation
              </Typography>
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer>
                  <PieChart>
                    <Pie
                      data={portfolioAllocation}
                      cx="50%"
                      cy="50%"
                      outerRadius={80}
                      dataKey="value"
                      label={({ name, value }) => `${name}: ${value}%`}
                    >
                      {portfolioAllocation.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Monthly Performance */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Monthly Performance
              </Typography>
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer>
                  <BarChart data={performanceData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="month" />
                    <YAxis />
                    <Tooltip formatter={(value) => formatCurrency(value as number)} />
                    <Bar 
                      dataKey="pnl" 
                      fill="#1976d2"
                    />
                  </BarChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Performance Metrics */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Performance Metrics
              </Typography>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" gutterBottom>
                  Sharpe Ratio: {portfolioMetrics?.sharpe_ratio?.toFixed(2) || 'N/A'}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={Math.min((portfolioMetrics?.sharpe_ratio || 0) * 50, 100)}
                  color="primary"
                />
              </Box>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" gutterBottom>
                  Max Drawdown: {formatPercentage(portfolioMetrics?.max_drawdown || 0)}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={(portfolioMetrics?.max_drawdown || 0) * 100}
                  color="error"
                />
              </Box>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" gutterBottom>
                  Current Drawdown: {formatPercentage(portfolioMetrics?.current_drawdown || 0)}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={(portfolioMetrics?.current_drawdown || 0) * 100}
                  color="warning"
                />
              </Box>
              
              <Typography variant="body2">
                Total Trades: {portfolioMetrics?.total_trades || 0}
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        {/* Recent Trades */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Recent Trades
              </Typography>
              
              {trades?.data && trades.data.length > 0 ? (
                <Box>
                  {trades.data.slice(0, 5).map((trade: any) => (
                    <Box 
                      key={trade.id} 
                      sx={{ 
                        display: 'flex', 
                        justifyContent: 'space-between', 
                        alignItems: 'center',
                        py: 1,
                        borderBottom: '1px solid',
                        borderColor: 'divider'
                      }}
                    >
                      <Box>
                        <Typography variant="body2" fontWeight="bold">
                          {trade.symbol}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {trade.order_type.toUpperCase()} • {trade.volume}
                        </Typography>
                      </Box>
                      <Box textAlign="right">
                        <Typography 
                          variant="body2" 
                          color={trade.profit >= 0 ? 'success.main' : 'error.main'}
                        >
                          {formatCurrency(trade.profit || 0)}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {new Date(trade.opened_at).toLocaleDateString()}
                        </Typography>
                      </Box>
                    </Box>
                  ))}
                </Box>
              ) : (
                <Typography variant="body2" color="text.secondary">
                  No recent trades available
                </Typography>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};

export default Portfolio;
