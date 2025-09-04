import React, { useState } from 'react';
import {
  Box,
  Typography,
  Button,
  Card,
  CardContent,
  Grid,
  Chip,
  IconButton,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  List,
  ListItem,
  ListItemText,
  ListItemSecondaryAction,
  Fab,
} from '@mui/material';
import {
  Add as AddIcon,
  PlayArrow as StartIcon,
  Stop as StopIcon,
  Edit as EditIcon,
  Delete as DeleteIcon,
  Settings as SettingsIcon,
} from '@mui/icons-material';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSnackbar } from 'notistack';

// Services
import { apiService } from '../../services/api.ts';
import { Strategy, CreateStrategyRequest } from '../../types/index.ts';

const Strategies: React.FC = () => {
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [newStrategy, setNewStrategy] = useState<CreateStrategyRequest>({
    name: '',
    strategy_type: '',
    symbols: [],
    timeframes: [],
    parameters: {},
  });
  const [symbolInput, setSymbolInput] = useState('');
  const [timeframeInput, setTimeframeInput] = useState('');

  const queryClient = useQueryClient();
  const { enqueueSnackbar } = useSnackbar();

  // Fetch strategies
  const { data: strategiesResponse, isLoading } = useQuery({
    queryKey: ['strategies'],
    queryFn: () => apiService.getStrategies(),
    refetchInterval: 10000,
  });

  // Fetch strategy types
  const { data: strategyTypesResponse } = useQuery({
    queryKey: ['strategyTypes'],
    queryFn: () => apiService.getStrategyTypes(),
  });

  // Fetch executor status
  const { data: executorStatus } = useQuery({
    queryKey: ['executorStatus'],
    queryFn: () => apiService.getExecutorStatus(),
    refetchInterval: 5000,
  });

  // Mutations
  const createStrategyMutation = useMutation({
    mutationFn: (data: CreateStrategyRequest) => apiService.createStrategy(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['strategies'] });
      enqueueSnackbar('Strategy created successfully', { variant: 'success' });
      setCreateDialogOpen(false);
      resetForm();
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Failed to create strategy', { variant: 'error' });
    },
  });

  const startStrategyMutation = useMutation({
    mutationFn: (id: string) => apiService.startStrategy(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['strategies'] });
      enqueueSnackbar('Strategy started successfully', { variant: 'success' });
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Failed to start strategy', { variant: 'error' });
    },
  });

  const stopStrategyMutation = useMutation({
    mutationFn: (id: string) => apiService.stopStrategy(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['strategies'] });
      enqueueSnackbar('Strategy stopped successfully', { variant: 'success' });
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Failed to stop strategy', { variant: 'error' });
    },
  });

  const deleteStrategyMutation = useMutation({
    mutationFn: (id: string) => apiService.deleteStrategy(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['strategies'] });
      enqueueSnackbar('Strategy deleted successfully', { variant: 'success' });
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Failed to delete strategy', { variant: 'error' });
    },
  });

  const startExecutorMutation = useMutation({
    mutationFn: () => apiService.startExecutor(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['executorStatus'] });
      enqueueSnackbar('Strategy executor started', { variant: 'success' });
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Failed to start executor', { variant: 'error' });
    },
  });

  const stopExecutorMutation = useMutation({
    mutationFn: () => apiService.stopExecutor(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['executorStatus'] });
      enqueueSnackbar('Strategy executor stopped', { variant: 'success' });
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Failed to stop executor', { variant: 'error' });
    },
  });

  const emergencyStopMutation = useMutation({
    mutationFn: () => apiService.emergencyStop(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['executorStatus'] });
      queryClient.invalidateQueries({ queryKey: ['strategies'] });
      enqueueSnackbar('Emergency stop executed', { variant: 'warning' });
    },
    onError: (error: any) => {
      enqueueSnackbar(error.response?.data?.message || 'Emergency stop failed', { variant: 'error' });
    },
  });

  const resetForm = () => {
    setNewStrategy({
      name: '',
      strategy_type: '',
      symbols: [],
      timeframes: [],
      parameters: {},
    });
    setSymbolInput('');
    setTimeframeInput('');
  };

  const handleAddSymbol = () => {
    if (symbolInput && !newStrategy.symbols.includes(symbolInput)) {
      setNewStrategy(prev => ({
        ...prev,
        symbols: [...prev.symbols, symbolInput.toUpperCase()]
      }));
      setSymbolInput('');
    }
  };

  const handleAddTimeframe = () => {
    if (timeframeInput && !newStrategy.timeframes.includes(timeframeInput)) {
      setNewStrategy(prev => ({
        ...prev,
        timeframes: [...prev.timeframes, timeframeInput]
      }));
      setTimeframeInput('');
    }
  };

  const handleRemoveSymbol = (symbol: string) => {
    setNewStrategy(prev => ({
      ...prev,
      symbols: prev.symbols.filter(s => s !== symbol)
    }));
  };

  const handleRemoveTimeframe = (timeframe: string) => {
    setNewStrategy(prev => ({
      ...prev,
      timeframes: prev.timeframes.filter(t => t !== timeframe)
    }));
  };

  const handleCreateStrategy = () => {
    if (!newStrategy.name || !newStrategy.strategy_type || newStrategy.symbols.length === 0) {
      enqueueSnackbar('Please fill in all required fields', { variant: 'error' });
      return;
    }
    createStrategyMutation.mutate(newStrategy);
  };

  const strategies = strategiesResponse?.data || [];
  const strategyTypes = strategyTypesResponse?.data || {};

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Typography variant="h4">
          Strategy Management
        </Typography>
        
        <Box display="flex" gap={2}>
          <Button
            variant="contained"
            color="error"
            onClick={() => emergencyStopMutation.mutate()}
            disabled={emergencyStopMutation.isPending}
          >
            Emergency Stop
          </Button>
          
          {executorStatus?.data?.is_running ? (
            <Button
              variant="outlined"
              color="warning"
              startIcon={<StopIcon />}
              onClick={() => stopExecutorMutation.mutate()}
              disabled={stopExecutorMutation.isPending}
            >
              Stop Executor
            </Button>
          ) : (
            <Button
              variant="contained"
              color="success"
              startIcon={<StartIcon />}
              onClick={() => startExecutorMutation.mutate()}
              disabled={startExecutorMutation.isPending}
            >
              Start Executor
            </Button>
          )}
        </Box>
      </Box>

      {/* Executor Status Card */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Strategy Executor Status
          </Typography>
          <Box display="flex" alignItems="center" gap={2}>
            <Chip
              label={executorStatus?.data?.is_running ? 'Running' : 'Stopped'}
              color={executorStatus?.data?.is_running ? 'success' : 'default'}
            />
            <Typography variant="body2">
              Active Strategies: {executorStatus?.data?.active_strategies || 0}
            </Typography>
            <Typography variant="body2">
              Signals Processed: {executorStatus?.data?.execution_stats?.signals_processed || 0}
            </Typography>
            <Typography variant="body2">
              Trades Executed: {executorStatus?.data?.execution_stats?.trades_executed || 0}
            </Typography>
          </Box>
        </CardContent>
      </Card>

      {/* Strategies Grid */}
      <Grid container spacing={3}>
        {strategies.map((strategy: Strategy) => (
          <Grid item xs={12} md={6} lg={4} key={strategy.id}>
            <Card>
              <CardContent>
                <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
                  <Typography variant="h6" gutterBottom>
                    {strategy.name}
                  </Typography>
                  <Chip
                    label={strategy.is_active ? 'Active' : 'Inactive'}
                    color={strategy.is_active ? 'success' : 'default'}
                    size="small"
                  />
                </Box>
                
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Type: {strategyTypes[strategy.strategy_type] || strategy.strategy_type}
                </Typography>
                
                <Typography variant="body2" gutterBottom>
                  Symbols: {strategy.symbols.join(', ')}
                </Typography>
                
                <Typography variant="body2" gutterBottom>
                  Timeframes: {strategy.timeframes.join(', ')}
                </Typography>
                
                <Box display="flex" justifyContent="space-between" alignItems="center" mt={2}>
                  <Box>
                    {strategy.is_active ? (
                      <IconButton
                        color="warning"
                        onClick={() => stopStrategyMutation.mutate(strategy.id)}
                        disabled={stopStrategyMutation.isPending}
                      >
                        <StopIcon />
                      </IconButton>
                    ) : (
                      <IconButton
                        color="success"
                        onClick={() => startStrategyMutation.mutate(strategy.id)}
                        disabled={startStrategyMutation.isPending}
                      >
                        <StartIcon />
                      </IconButton>
                    )}
                    
                    <IconButton color="primary">
                      <EditIcon />
                    </IconButton>
                    
                    <IconButton
                      color="error"
                      onClick={() => deleteStrategyMutation.mutate(strategy.id)}
                      disabled={deleteStrategyMutation.isPending}
                    >
                      <DeleteIcon />
                    </IconButton>
                  </Box>
                  
                  <Typography variant="caption" color="text.secondary">
                    Created: {new Date(strategy.created_at).toLocaleDateString()}
                  </Typography>
                </Box>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      {/* Floating Action Button */}
      <Fab
        color="primary"
        aria-label="add strategy"
        sx={{ position: 'fixed', bottom: 16, right: 16 }}
        onClick={() => setCreateDialogOpen(true)}
      >
        <AddIcon />
      </Fab>

      {/* Create Strategy Dialog */}
      <Dialog open={createDialogOpen} onClose={() => setCreateDialogOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Create New Strategy</DialogTitle>
        <DialogContent>
          <Box sx={{ pt: 1 }}>
            <TextField
              fullWidth
              label="Strategy Name"
              value={newStrategy.name}
              onChange={(e) => setNewStrategy(prev => ({ ...prev, name: e.target.value }))}
              margin="normal"
              required
            />
            
            <FormControl fullWidth margin="normal" required>
              <InputLabel>Strategy Type</InputLabel>
              <Select
                value={newStrategy.strategy_type}
                onChange={(e) => setNewStrategy(prev => ({ ...prev, strategy_type: e.target.value }))}
              >
                {Object.entries(strategyTypes).map(([key, value]) => (
                  <MenuItem key={key} value={key}>
                    {value}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            
            <Box sx={{ mt: 2 }}>
              <Typography variant="subtitle2" gutterBottom>
                Symbols
              </Typography>
              <Box display="flex" gap={1} mb={1}>
                <TextField
                  size="small"
                  label="Add Symbol"
                  value={symbolInput}
                  onChange={(e) => setSymbolInput(e.target.value.toUpperCase())}
                  onKeyPress={(e) => e.key === 'Enter' && handleAddSymbol()}
                />
                <Button onClick={handleAddSymbol}>Add</Button>
              </Box>
              <Box display="flex" flexWrap="wrap" gap={1}>
                {newStrategy.symbols.map((symbol) => (
                  <Chip
                    key={symbol}
                    label={symbol}
                    onDelete={() => handleRemoveSymbol(symbol)}
                    size="small"
                  />
                ))}
              </Box>
            </Box>
            
            <Box sx={{ mt: 2 }}>
              <Typography variant="subtitle2" gutterBottom>
                Timeframes
              </Typography>
              <Box display="flex" gap={1} mb={1}>
                <FormControl size="small" sx={{ minWidth: 120 }}>
                  <InputLabel>Timeframe</InputLabel>
                  <Select
                    value={timeframeInput}
                    onChange={(e) => setTimeframeInput(e.target.value)}
                  >
                    {['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1'].map((tf) => (
                      <MenuItem key={tf} value={tf}>{tf}</MenuItem>
                    ))}
                  </Select>
                </FormControl>
                <Button onClick={handleAddTimeframe}>Add</Button>
              </Box>
              <Box display="flex" flexWrap="wrap" gap={1}>
                {newStrategy.timeframes.map((timeframe) => (
                  <Chip
                    key={timeframe}
                    label={timeframe}
                    onDelete={() => handleRemoveTimeframe(timeframe)}
                    size="small"
                  />
                ))}
              </Box>
            </Box>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreateDialogOpen(false)}>Cancel</Button>
          <Button
            onClick={handleCreateStrategy}
            variant="contained"
            disabled={createStrategyMutation.isPending}
          >
            Create Strategy
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default Strategies;
