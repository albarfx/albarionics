import React from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Chip,
} from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

// Services
import { apiService } from '../../services/api';

// Mock price history data
const priceHistory = [
  { time: '09:00', EURUSD: 1.0850, GBPUSD: 1.2650, USDJPY: 149.50 },
  { time: '10:00', EURUSD: 1.0855, GBPUSD: 1.2645, USDJPY: 149.45 },
  { time: '11:00', EURUSD: 1.0860, GBPUSD: 1.2660, USDJPY: 149.60 },
  { time: '12:00', EURUSD: 1.0845, GBPUSD: 1.2640, USDJPY: 149.40 },
  { time: '13:00', EURUSD: 1.0870, GBPUSD: 1.2670, USDJPY: 149.70 },
  { time: '14:00', EURUSD: 1.0865, GBPUSD: 1.2665, USDJPY: 149.65 },
];

const MarketData: React.FC = () => {
  // Fetch market data
  const { data: marketData } = useQuery({
    queryKey: ['marketData'],
    queryFn: () => apiService.getMarketData(),
    refetchInterval: 1000, // Update every second
  });

  const formatPrice = (price: number, decimals: number = 5) => {
    return price.toFixed(decimals);
  };

  const formatVolume = (volume: number) => {
    if (volume >= 1000000) {
      return `${(volume / 1000000).toFixed(1)}M`;
    } else if (volume >= 1000) {
      return `${(volume / 1000).toFixed(1)}K`;
    }
    return volume.toString();
  };

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Typography variant="h4" gutterBottom>
        Market Data
      </Typography>

      <Grid container spacing={3}>
        {/* Live Prices Table */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Live Market Prices
              </Typography>
              
              <TableContainer component={Paper} sx={{ mt: 2 }}>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>Symbol</TableCell>
                      <TableCell align="right">Bid</TableCell>
                      <TableCell align="right">Ask</TableCell>
                      <TableCell align="right">Last</TableCell>
                      <TableCell align="right">Change</TableCell>
                      <TableCell align="right">Change %</TableCell>
                      <TableCell align="right">Volume</TableCell>
                      <TableCell align="right">Time</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {marketData && Object.entries(marketData).map(([symbol, data]) => (
                      <TableRow key={symbol}>
                        <TableCell component="th" scope="row">
                          <Typography variant="body2" fontWeight="bold">
                            {symbol}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          {formatPrice(data.bid)}
                        </TableCell>
                        <TableCell align="right">
                          {formatPrice(data.ask)}
                        </TableCell>
                        <TableCell align="right">
                          {formatPrice(data.last)}
                        </TableCell>
                        <TableCell align="right">
                          <Typography 
                            color={data.change >= 0 ? 'success.main' : 'error.main'}
                          >
                            {data.change >= 0 ? '+' : ''}{formatPrice(data.change, 4)}
                          </Typography>
                        </TableCell>
                        <TableCell align="right">
                          <Chip
                            label={`${data.change_percent >= 0 ? '+' : ''}${data.change_percent.toFixed(2)}%`}
                            color={data.change_percent >= 0 ? 'success' : 'error'}
                            size="small"
                          />
                        </TableCell>
                        <TableCell align="right">
                          {formatVolume(data.volume)}
                        </TableCell>
                        <TableCell align="right">
                          <Typography variant="caption">
                            {new Date(data.timestamp).toLocaleTimeString()}
                          </Typography>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Price Charts */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                EURUSD Price Chart
              </Typography>
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer>
                  <LineChart data={priceHistory}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="time" />
                    <YAxis domain={['dataMin - 0.001', 'dataMax + 0.001']} />
                    <Tooltip />
                    <Line 
                      type="monotone" 
                      dataKey="EURUSD" 
                      stroke="#1976d2" 
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                GBPUSD Price Chart
              </Typography>
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer>
                  <LineChart data={priceHistory}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="time" />
                    <YAxis domain={['dataMin - 0.001', 'dataMax + 0.001']} />
                    <Tooltip />
                    <Line 
                      type="monotone" 
                      dataKey="GBPUSD" 
                      stroke="#dc004e" 
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Market Summary */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Market Summary
              </Typography>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" color="text.secondary">
                  Active Symbols
                </Typography>
                <Typography variant="h4">
                  {marketData ? Object.keys(marketData).length : 0}
                </Typography>
              </Box>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" color="text.secondary">
                  Market Status
                </Typography>
                <Chip label="Open" color="success" />
              </Box>
              
              <Box sx={{ mb: 2 }}>
                <Typography variant="body2" color="text.secondary">
                  Last Update
                </Typography>
                <Typography variant="body2">
                  {new Date().toLocaleTimeString()}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Top Movers */}
        <Grid item xs={12} md={8}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Top Movers
              </Typography>
              
              {marketData && (
                <Grid container spacing={2}>
                  {Object.entries(marketData)
                    .sort(([,a], [,b]) => Math.abs(b.change_percent) - Math.abs(a.change_percent))
                    .slice(0, 4)
                    .map(([symbol, data]) => (
                      <Grid item xs={12} sm={6} key={symbol}>
                        <Box 
                          sx={{ 
                            p: 2, 
                            border: '1px solid',
                            borderColor: 'divider',
                            borderRadius: 1
                          }}
                        >
                          <Typography variant="h6">{symbol}</Typography>
                          <Typography variant="h5" color={data.change_percent >= 0 ? 'success.main' : 'error.main'}>
                            {formatPrice(data.last)}
                          </Typography>
                          <Chip
                            label={`${data.change_percent >= 0 ? '+' : ''}${data.change_percent.toFixed(2)}%`}
                            color={data.change_percent >= 0 ? 'success' : 'error'}
                            size="small"
                          />
                        </Box>
                      </Grid>
                    ))}
                </Grid>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};

export default MarketData;
