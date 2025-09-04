import React from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  LinearProgress,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Chip,
} from '@mui/material';
import {
  Warning,
  Security,
  TrendingDown,
  Assessment,
} from '@mui/icons-material';
import { useQuery } from '@tanstack/react-query';

// Services
import { apiService } from '../../services/api';

const RiskManagement: React.FC = () => {
  // Fetch risk data
  const { data: riskMetrics } = useQuery({
    queryKey: ['riskMetrics'],
    queryFn: () => apiService.getRiskMetrics(),
    refetchInterval: 15000,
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
        Risk Management
      </Typography>

      <Grid container spacing={3}>
        {/* Risk Overview Cards */}
        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Security color="warning" sx={{ mr: 1 }} />
                <Typography variant="h6">Portfolio VaR</Typography>
              </Box>
              <Typography variant="h4">
                {formatCurrency(riskMetrics?.portfolio_var || 0)}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                95% Confidence Level
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <TrendingDown color="error" sx={{ mr: 1 }} />
                <Typography variant="h6">Volatility</Typography>
              </Box>
              <Typography variant="h4">
                {formatPercentage(riskMetrics?.portfolio_volatility || 0)}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Portfolio Volatility
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Assessment color="info" sx={{ mr: 1 }} />
                <Typography variant="h6">Leverage</Typography>
              </Box>
              <Typography variant="h4">
                {riskMetrics?.leverage_ratio?.toFixed(2) || 'N/A'}x
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Current Leverage
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6} lg={3}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Warning color="warning" sx={{ mr: 1 }} />
                <Typography variant="h6">Risk Score</Typography>
              </Box>
              <Typography variant="h4">
                {((riskMetrics?.risk_score || 0) * 100).toFixed(0)}%
              </Typography>
              <LinearProgress 
                variant="determinate" 
                value={(riskMetrics?.risk_score || 0) * 100}
                color={
                  (riskMetrics?.risk_score || 0) > 0.7 ? 'error' :
                  (riskMetrics?.risk_score || 0) > 0.5 ? 'warning' : 'success'
                }
                sx={{ mt: 1 }}
              />
            </CardContent>
          </Card>
        </Grid>

        {/* Risk Metrics Details */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Risk Breakdown
              </Typography>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" gutterBottom>
                  Concentration Risk: {formatPercentage(riskMetrics?.concentration_risk || 0)}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={(riskMetrics?.concentration_risk || 0) * 100}
                  color="warning"
                />
              </Box>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" gutterBottom>
                  Correlation Risk: {formatPercentage(riskMetrics?.correlation_risk || 0)}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={(riskMetrics?.correlation_risk || 0) * 100}
                  color="info"
                />
              </Box>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" gutterBottom>
                  Margin Usage: {formatPercentage(riskMetrics?.margin_usage || 0)}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={(riskMetrics?.margin_usage || 0) * 100}
                  color="primary"
                />
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Risk Alerts */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Risk Alerts
              </Typography>
              
              {riskMetrics?.risk_alerts && riskMetrics.risk_alerts.length > 0 ? (
                <List>
                  {riskMetrics.risk_alerts.map((alert) => (
                    <ListItem key={alert.id}>
                      <ListItemIcon>
                        <Warning 
                          color={
                            alert.type === 'error' ? 'error' :
                            alert.type === 'warning' ? 'warning' : 'info'
                          } 
                        />
                      </ListItemIcon>
                      <ListItemText
                        primary={alert.message}
                        secondary={
                          <Box display="flex" justifyContent="space-between" alignItems="center">
                            <Typography variant="caption">
                              {new Date(alert.timestamp).toLocaleString()}
                            </Typography>
                            <Chip
                              label={alert.type}
                              color={
                                alert.type === 'error' ? 'error' :
                                alert.type === 'warning' ? 'warning' : 'info'
                              }
                              size="small"
                            />
                          </Box>
                        }
                      />
                    </ListItem>
                  ))}
                </List>
              ) : (
                <Typography variant="body2" color="text.secondary">
                  No active risk alerts
                </Typography>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};

export default RiskManagement;
