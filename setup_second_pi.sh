#!/bin/bash
# Setup script for MQTT Receiver on Second Raspberry Pi
# This script installs the required dependencies and sets up the MQTT receiver

echo "🚀 Setting up MQTT Receiver for Second Raspberry Pi..."

# Update system packages
echo "📦 Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install Python and pip if not already installed
echo "🐍 Installing Python and pip..."
sudo apt install -y python3 python3-pip python3-venv

# Create virtual environment
echo "🔧 Creating Python virtual environment..."
python3 -m venv venv

# Activate virtual environment and install requirements
echo "📚 Installing required packages..."
source venv/bin/activate
pip install paho-mqtt==1.6.1

# Make the script executable
echo "🔐 Making script executable..."
chmod +x MQTT_Receiver_Pi2.py

echo "✅ Setup complete!"
echo ""
echo "📋 To run the MQTT receiver:"
echo "   source venv/bin/activate"
echo "   python MQTT_Receiver_Pi2.py"
echo ""
echo "📋 To run in background:"
echo "   source venv/bin/activate"
echo "   nohup python MQTT_Receiver_Pi2.py > mqtt_receiver.log 2>&1 &"
echo ""
echo "📋 To check if it's running:"
echo "   ps aux | grep MQTT_Receiver_Pi2"
echo ""
echo "📋 To stop background process:"
echo "   pkill -f MQTT_Receiver_Pi2" 