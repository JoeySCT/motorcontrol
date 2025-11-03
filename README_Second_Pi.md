# MQTT Receiver for Second Raspberry Pi

This is a comprehensive MQTT receiver that can be deployed on any additional Raspberry Pi in your sensor network to receive and display all MQTT data from the main sensor system.

## Features

- 🔍 **Complete MQTT Data Capture**: Receives ALL MQTT messages from the sensor network
- 📊 **Real-time Display**: Shows live sensor data with timestamps and statistics
- 🎯 **Topic Organization**: Groups data by sensor type (light, UVB, force sensors, etc.)
- 📈 **Statistics Tracking**: Counts messages, tracks uptime, and monitors connection status
- 🔧 **Easy Configuration**: Simple setup with configurable broker settings
- 🛡️ **Error Handling**: Robust error handling for network issues and malformed data

## Quick Setup

### 1. Copy Files to Second Raspberry Pi

Copy these files to your second Raspberry Pi:
- `MQTT_Receiver_Pi2.py` - Main receiver script
- `setup_second_pi.sh` - Setup script
- `README_Second_Pi.md` - This file

### 2. Run Setup Script

```bash
chmod +x setup_second_pi.sh
./setup_second_pi.sh
```

### 3. Configure Network Settings

Edit `MQTT_Receiver_Pi2.py` and update these settings:

```python
# MQTT Configuration - Update these for your network
MQTT_BROKER = "192.168.0.202"  # Main sensor Pi's IP address
MQTT_PORT = 1883
BASE_TOPIC = "sensors/rotator"
```

### 4. Run the Receiver

```bash
source venv/bin/activate
python MQTT_Receiver_Pi2.py
```

## Configuration Options

### MQTT Broker Settings

Update these variables in `MQTT_Receiver_Pi2.py`:

```python
MQTT_BROKER = "192.168.0.202"  # Your main sensor Pi's IP
MQTT_PORT = 1883               # MQTT port (usually 1883)
BASE_TOPIC = "sensors/rotator" # Base topic for your sensors
```

### Authentication (Optional)

If your MQTT broker requires authentication, uncomment and configure:

```python
MQTT_USERNAME = "your_username"
MQTT_PASSWORD = "your_password"
```

## Usage

### Interactive Mode
```bash
source venv/bin/activate
python MQTT_Receiver_Pi2.py
```

### Background Mode
```bash
source venv/bin/activate
nohup python MQTT_Receiver_Pi2.py > mqtt_receiver.log 2>&1 &
```

### Check Status
```bash
ps aux | grep MQTT_Receiver_Pi2
```

### Stop Background Process
```bash
pkill -f MQTT_Receiver_Pi2
```

### View Logs
```bash
tail -f mqtt_receiver.log
```

## What It Displays

The receiver will show:

### Connection Status
- Connection status (Connected/Disconnected)
- Message count
- Uptime
- Broker information

### Sensor Data
- **Light Sensors**: Inside and outside dome light levels
- **UVB Sensors**: UVB radiation levels
- **Force Sensors**: TimeCycle and Day/Night mode status
- **Summary Data**: Aggregated sensor information
- **Other Data**: Any additional topics published

### Statistics
- Total topics received
- Count by sensor type
- Last update times

## Troubleshooting

### Connection Issues
1. **Check IP Address**: Ensure `MQTT_BROKER` points to the correct IP
2. **Network Connectivity**: Verify the second Pi can reach the main Pi
3. **Firewall**: Check if port 1883 is open
4. **MQTT Broker**: Ensure the main Pi's MQTT broker is running

### No Data Received
1. **Topic Subscription**: Verify the main Pi is publishing to the expected topics
2. **Network**: Check network connectivity between Pis
3. **Timing**: Ensure the main sensor Pi is running and publishing data

### Permission Issues
```bash
chmod +x MQTT_Receiver_Pi2.py
chmod +x setup_second_pi.sh
```

## Network Requirements

- Both Raspberry Pis must be on the same network
- Port 1883 must be accessible between the Pis
- The main sensor Pi must have an MQTT broker running (like Mosquitto)

## Security Considerations

- Consider using MQTT authentication for production use
- Use SSL/TLS for encrypted communication if needed
- Restrict network access to trusted devices only

## Customization

You can easily modify the receiver to:
- Add data logging to files
- Send alerts for specific conditions
- Forward data to other systems
- Add web interface
- Store data in a database

## Support

If you encounter issues:
1. Check the logs for error messages
2. Verify network connectivity
3. Ensure the main sensor Pi is running correctly
4. Check MQTT broker configuration on the main Pi 