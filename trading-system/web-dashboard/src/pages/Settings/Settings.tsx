import React from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Switch,
  FormControlLabel,
  TextField,
  Button,
  Divider,
  List,
  ListItem,
  ListItemText,
  ListItemSecondaryAction,
  Chip,
} from '@mui/material';

const Settings: React.FC = () => {
  return (
    <Box sx={{ flexGrow: 1 }}>
      <Typography variant="h4" gutterBottom>
        Settings
      </Typography>

      <Grid container spacing={3}>
        {/* General Settings */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                General Settings
              </Typography>
              
              <Box sx={{ mt: 2 }}>
                <FormControlLabel
                  control={<Switch defaultChecked />}
                  label="Enable Real-time Updates"
                />
              </Box>
              
              <Box sx={{ mt: 2 }}>
                <FormControlLabel
                  control={<Switch defaultChecked />}
                  label="Show Notifications"
                />
              </Box>
              
              <Box sx={{ mt: 2 }}>
                <FormControlLabel
                  control={<Switch />}
                  label="Dark Mode"
                />
              </Box>
              
              <Box sx={{ mt: 2 }}>
                <FormControlLabel
                  control={<Switch defaultChecked />}
                  label="Auto-refresh Dashboard"
                />
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Trading Settings */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Trading Settings
              </Typography>
              
              <TextField
                fullWidth
                label="Default Position Size"
                type="number"
                defaultValue="0.1"
                margin="normal"
                InputProps={{
                  endAdornment: 'lots'
                }}
              />
              
              <TextField
                fullWidth
                label="Max Daily Loss"
                type="number"
                defaultValue="1000"
                margin="normal"
                InputProps={{
                  startAdornment: '$'
                }}
              />
              
              <TextField
                fullWidth
                label="Risk Per Trade"
                type="number"
                defaultValue="2"
                margin="normal"
                InputProps={{
                  endAdornment: '%'
                }}
              />
              
              <Box sx={{ mt: 2 }}>
                <FormControlLabel
                  control={<Switch defaultChecked />}
                  label="Enable Risk Management"
                />
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* API Configuration */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                API Configuration
              </Typography>
              
              <TextField
                fullWidth
                label="API Endpoint"
                defaultValue="http://localhost:8000/api/v1"
                margin="normal"
                disabled
              />
              
              <TextField
                fullWidth
                label="WebSocket URL"
                defaultValue="ws://localhost:8000/ws"
                margin="normal"
                disabled
              />
              
              <TextField
                fullWidth
                label="Refresh Interval (ms)"
                type="number"
                defaultValue="5000"
                margin="normal"
              />
              
              <Box sx={{ mt: 2, display: 'flex', gap: 2 }}>
                <Button variant="contained">Test Connection</Button>
                <Button variant="outlined">Reset to Default</Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* System Information */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                System Information
              </Typography>
              
              <List>
                <ListItem>
                  <ListItemText
                    primary="Application Version"
                    secondary="1.0.0"
                  />
                </ListItem>
                
                <ListItem>
                  <ListItemText
                    primary="API Version"
                    secondary="v1.0"
                  />
                </ListItem>
                
                <ListItem>
                  <ListItemText
                    primary="Last Updated"
                    secondary={new Date().toLocaleDateString()}
                  />
                </ListItem>
                
                <ListItem>
                  <ListItemText
                    primary="Environment"
                    secondary="Development"
                  />
                  <ListItemSecondaryAction>
                    <Chip label="DEV" color="warning" size="small" />
                  </ListItemSecondaryAction>
                </ListItem>
              </List>
            </CardContent>
          </Card>
        </Grid>

        {/* Notification Settings */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Notification Preferences
              </Typography>
              
              <Grid container spacing={3}>
                <Grid item xs={12} md={4}>
                  <Typography variant="subtitle2" gutterBottom>
                    Trading Alerts
                  </Typography>
                  <FormControlLabel
                    control={<Switch defaultChecked />}
                    label="Trade Execution"
                  />
                  <FormControlLabel
                    control={<Switch defaultChecked />}
                    label="Position Updates"
                  />
                  <FormControlLabel
                    control={<Switch />}
                    label="Strategy Signals"
                  />
                </Grid>
                
                <Grid item xs={12} md={4}>
                  <Typography variant="subtitle2" gutterBottom>
                    Risk Alerts
                  </Typography>
                  <FormControlLabel
                    control={<Switch defaultChecked />}
                    label="Risk Threshold Breach"
                  />
                  <FormControlLabel
                    control={<Switch defaultChecked />}
                    label="Margin Calls"
                  />
                  <FormControlLabel
                    control={<Switch />}
                    label="Drawdown Warnings"
                  />
                </Grid>
                
                <Grid item xs={12} md={4}>
                  <Typography variant="subtitle2" gutterBottom>
                    System Alerts
                  </Typography>
                  <FormControlLabel
                    control={<Switch defaultChecked />}
                    label="Connection Issues"
                  />
                  <FormControlLabel
                    control={<Switch />}
                    label="System Maintenance"
                  />
                  <FormControlLabel
                    control={<Switch />}
                    label="Performance Warnings"
                  />
                </Grid>
              </Grid>
            </CardContent>
          </Card>
        </Grid>

        {/* Actions */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Actions
              </Typography>
              
              <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
                <Button variant="contained" color="primary">
                  Save Settings
                </Button>
                <Button variant="outlined">
                  Reset to Defaults
                </Button>
                <Button variant="outlined" color="warning">
                  Export Configuration
                </Button>
                <Button variant="outlined" color="info">
                  Import Configuration
                </Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
};

export default Settings;
