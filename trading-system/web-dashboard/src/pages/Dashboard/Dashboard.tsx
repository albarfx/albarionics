import React from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Chip,
  LinearProgress,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  IconButton,
} from '@mui/material';
import {
  TrendingUp,
  TrendingDown,
  AccountBalance,
  Security,
  Speed,
  Warning,
  CheckCircle,
  Error,
  Refresh,
} from '@mui/icons-material';
import { useQuery } from '@tanstack/react-query';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area } from 'recharts';

// Services
import { apiService } from '../../services/api';

// Mock data for charts
const portfolioData = [
  { time: '09:00', value: 98500 },
  { time: '10:00', value: 99200 },
  { time: '11:00', value: 100800 },
  { time: '12:00', value: 100200 },
  { time: '13:00', value: 101500 },
  { time: '14:00', value: 102300 },
  { time: '15:00', value: 102500 },
];

const Dashboard: React.FC = () => {
  // Fetch data using React Query
  const { data: systemHealth, refetch: refetchHealth } = useQuery({
    queryKey: ['systemHealth'],
    queryFn: () => apiService.getSystemHealth(),
    refetchInterval: 30000,
  });

  const { data: portfolioMetrics } = useQuery({
    queryKey: ['portfolioMetrics'],
    queryFn: () => apiService.getPortfolioMetrics(),
    refetchInterval: 10000,
  });

  const { data: riskMetrics } = useQuery({
    queryKey: ['riskMetrics'],
    queryFn: () => apiService.getRiskMetrics(),
    refetchInterval: 15000,
  });

  const { data: executorStatus } = useQuery({
    queryKey: ['executorStatus'],
    queryFn: () => apiService.getExecutorStatus(),
    refetchInterval: 5000,
  });

  const { data: marketData } = useQuery({
    queryKey: ['marketData'],
    queryFn: () => apiService.getMarketData(),
    refetchInterval: 1000,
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

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
      case 'connected':
      case 'running':
        return 'success';
      case 'warning':
        return 'warning';
      case 'error':
      case 'down':
      case 'disconnected':
        return 'error';
      default:
        return 'default';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'healthy':
      case 'connected':
      case 'running':
        return <CheckCircle color="success" />;
      case 'warning':
        return <Warning color="warning" />;
      case 'error':
      case 'down':
      case 'disconnected':
        return <Error color="error" />;
      default:
        return <CheckCircle color="disabled" />;
    }
  };

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Typography variant="h4" gutterBottom>
        Trading Dashboard
      </Typography>

      <Grid container spacing={3}>
        {/* System Health Overview */}
        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" justifyContent="space-between" alignItems="center">
                <Typography variant="h6" gutterBottom>
                  System Health
                </Typography>
                <IconButton size="small" onClick={() => refetchHealth()}>
                  <Refresh />
                </IconButton>
              </Box>
              
              <List dense>
                <ListItem>
                  <ListItemIcon>
                    {getStatusIcon(systemHealth?.api_status || 'unknown')}
                  </ListItemIcon>
                  <ListItemText 
                    primary="API Server" 
                    secondary={
                      <Chip 
                        label={systemHealth?.api_status || 'Unknown'} 
                        color={getStatusColor(systemHealth?.api_status || 'unknown')}
                        size="small"
                      />
                    }
                  />
                </ListItem>
                
                <ListItem>
                  <ListItemIcon>
                    {getStatusIcon(systemHealth?.database_status || 'unknown')}
                  </ListItemIcon>
                  <ListItemText 
                    primary="Database" 
                    secondary={
                      <Chip 
                        label={systemHealth?.database_status || 'Unknown'} 
                        color={getStatusColor(systemHealth?.database_status || 'unknown')}
                        size="small"
                      />
                    }
                  />
                </ListItem>
                
                <ListItem>
                  <ListItemIcon>
                    {getStatusIcon(systemHealth?.mt5_connection || 'unknown')}
                  </ListItemIcon>
                  <ListItemText 
                    primary="MT5 Connection" 
                    secondary={
                      <Chip 
                        label={systemHealth?.mt5_connection || 'Unknown'} 
                        color={getStatusColor(systemHealth?.mt5_connection || 'unknown')}
                        size="small"
                      />
                    }
                  />
                </ListItem>
              </List>
              
              {systemHealth?.response_time && (
                <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                  Response Time: {systemHealth.response_time}ms
                </Typography>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Portfolio Overview */}
        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <AccountBalance color="primary" sx={{ mr: 1 }} />
                <Typography variant="h6">Portfolio</Typography>
              </Box>
              
              <Typography variant="h4" gutterBottom>
                {formatCurrency(portfolioMetrics?.total_equity || 0)}
              </Typography>
              
              <Box display="flex" alignItems="center" mb={1}>
                {(portfolioMetrics?.daily_pnl || 0) >= 0 ? (
                  <TrendingUp color="success" sx={{ mr: 1 }} />
                ) : (
                  <TrendingDown color="error" sx={{ mr: 1 }} />
                )}
                <Typography 
                  variant="body1" 
                  color={(portfolioMetrics?.daily_pnl || 0) >= 0 ? 'success.main' : 'error.main'}
                >
                  {formatCurrency(portfolioMetrics?.daily_pnl || 0)}
                </Typography>
              </Box>
              
              <Typography variant="body2" color="text.secondary">
                Daily P&L
              </Typography>
              
              <Box mt={2}>
                <Typography variant="body2" gutterBottom>
                  Open Positions: {portfolioMetrics?.open_positions || 0}
                </Typography>
                <Typography variant="body2" gutterBottom>
                  Win Rate: {formatPercentage(portfolioMetrics?.win_rate || 0)}
                </Typography>
                <Typography variant="body2">
                  Sharpe Ratio: {portfolioMetrics?.sharpe_ratio?.toFixed(2) || 'N/A'}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Risk Metrics */}
        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Security color="warning" sx={{ mr: 1 }} />
                <Typography variant="h6">Risk Metrics</Typography>
              </Box>
              
              <Typography variant="h4" gutterBottom>
                {formatCurrency(riskMetrics?.portfolio_var || 0)}
              </Typography>
              <Typography variant="body2" color="text.secondary" gutterBottom>
                Portfolio VaR (95%)
              </Typography>
              
              <Box mt={2}>
                <Typography variant="body2" gutterBottom>
                  Volatility: {formatPercentage(riskMetrics?.portfolio_volatility || 0)}
                </Typography>
                <Typography variant="body2" gutterBottom>
                  Max Drawdown: {formatPercentage(portfolioMetrics?.max_drawdown || 0)}
                </Typography>
                <Typography variant="body2" gutterBottom>
                  Leverage: {riskMetrics?.leverage_ratio?.toFixed(2) || 'N/A'}x
                </Typography>
                
                <Box mt={1}>
                  <Typography variant="body2" gutterBottom>
                    Risk Score: {((riskMetrics?.risk_score || 0) * 100).toFixed(0)}%
                  </Typography>
                  <LinearProgress 
                    variant="determinate" 
                    value={(riskMetrics?.risk_score || 0) * 100}
                    color={
                      (riskMetrics?.risk_score || 0) > 0.7 ? 'error' :
                      (riskMetrics?.risk_score || 0) > 0.5 ? 'warning' : 'success'
                    }
                  />
                </Box>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Strategy Executor Status */}
        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Speed color="info" sx={{ mr: 1 }} />
                <Typography variant="h6">Strategy Executor</Typography>
              </Box>
              
              <Chip 
                label={executorStatus?.data?.is_running ? 'Running' : 'Stopped'}
                color={getStatusColor(executorStatus?.data?.is_running ? 'running' : 'stopped')}
                sx={{ mb: 2 }}
              />
              
              <Typography variant="body2" gutterBottom>
                Active Strategies: {executorStatus?.data?.active_strategies || 0}
              </Typography>
              <Typography variant="body2" gutterBottom>
                Signals Processed: {executorStatus?.data?.execution_stats?.signals_processed || 0}
              </Typography>
              <Typography variant="body2" gutterBottom>
                Trades Executed: {executorStatus?.data?.execution_stats?.trades_executed || 0}
              </Typography>
              
              {executorStatus?.data?.execution_stats?.last_execution_time && (
                <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                  Last Execution: {new Date(executorStatus.data.execution_stats.last_execution_time).toLocaleTimeString()}
                </Typography>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Portfolio Performance Chart */}
        <Grid item xs={12} lg={8}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Portfolio Performance
              </Typography>
              <Box sx={{ width: '100%', height: 300 }}>
                <ResponsiveContainer>
                  <AreaChart data={portfolioData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="time" />
                    <YAxis />
                    <Tooltip formatter={(value) => formatCurrency(value as number)} />
                    <Area 
                      type="monotone" 
                      dataKey="value" 
                      stroke="#1976d2" 
                      fill="#1976d2" 
                      fillOpacity={0.1}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Market Data */}
        <Grid item xs={12} lg={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Market Data
              </Typography>
              
              <List dense>
                {marketData && Object.entries(marketData).map(([symbol, data]) => (
                  <ListItem key={symbol}>
                    <ListItemText
                      primary={symbol}
                      secondary={
                        <Box display="flex" justifyContent="space-between" alignItems="center">
                          <Typography variant="body2">
                            {data.last.toFixed(5)}
                          </Typography>
                          <Chip
                            label={`${data.change_percent >= 0 ? '+' : ''}${data.change_percent.toFixed(2)}%`}
                            color={data.change_percent >= 0 ? 'success' : 'error'}
                            size="small"
                          />
                        </Box>
                      }
                    />
                  </ListItem>
                ))}
              </List>
            </CardContent>
          </Card>
        </Grid>

        {/* Risk Alerts */}
        {riskMetrics?.risk_alerts && riskMetrics.risk_alerts.length > 0 && (
          <Grid item xs={12}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom color="warning.main">
                  Risk Alerts
                </Typography>
                
                <List>
                  {riskMetrics.risk_alerts.map((alert) => (
                    <ListItem key={alert.id}>
                      <ListItemIcon>
                        <Warning color="warning" />
                      </ListItemIcon>
                      <ListItemText
                        primary={alert.message}
                        secondary={new Date(alert.timestamp).toLocaleString()}
                      />
                    </ListItem>
                  ))}
                </List>
              </CardContent>
            </Card>
          </Grid>
        )}
      </Grid>
    </Box>
  );
};

export default Dashboard;
