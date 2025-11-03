#!/usr/bin/env python3
"""
SensorCycle - MQTT Sensor-Based Motor Control
Controls motor_c (Irrigation) and motor_d (Camera) based on sensor data
Uses light levels, UVB levels, and force sensor data to determine motor actions
"""

import paho.mqtt.client as mqtt
import json
import time
from datetime import datetime
from collections import defaultdict
from buildhat import Motor

# MQTT Configuration
MQTT_BROKER = "192.168.0.202"  # Rotator-PI's IP address
MQTT_PORT = 1883
BASE_TOPIC = "sensors/rotator"

class SensorMotorController:
    def __init__(self, broker, port):
        self.client = mqtt.Client()
        self.broker = broker
        self.port = port
        self.connected = False
        self.sensor_data = defaultdict(dict)
        self.last_update = defaultdict(str)
        self.force_sensor_state = {"timecycle": None, "mode": None}
        self.previous_mode = None  # Track previous mode for change detection
        
        # Initialize motors
        try:
            self.motor_c = Motor('C')  # Irrigation motor
            self.motor_d = Motor('D')  # Camera motor
            print("✅ Motors initialized successfully")
            print("   - Motor C (Irrigation): Ready")
            print("   - Motor D (Camera): Ready")
        except Exception as e:
            print(f"❌ Error initializing motors: {e}")
            self.motor_c = None
            self.motor_d = None
        
        # Motor control parameters
        self.motor_settings = {
            'camera': {
                'degrees': 420,
                'speed': 20,
                'description': 'Camera movement'
            },
            'irrigation': {
                'degrees': 470,
                'speed': 20,
                'description': 'Irrigation cycle'
            }
        }
        
        # Control thresholds
        self.thresholds = {
            'light_high': 4000,    # lux - triggers motor actions
            'light_low': 1000,      # lux - triggers motor actions
            'uvb_min': 100,         # uW/cm² - minimum UVB for action
            'cycle_interval': 30    # seconds between cycles
        }
        
        # State tracking
        self.last_camera_action = 0
        self.last_irrigation_action = 0
        self.motor_busy = False
        self.first_mode_received = False  # Track if we've received the first mode
        
        # Set up callbacks
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
    
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print(f"✅ Connected to MQTT broker at {self.broker}:{self.port}")
            self.connected = True
            
            # Subscribe to all sensor topics
            client.subscribe(f"{BASE_TOPIC}/light/#")      # All light sensors
            client.subscribe(f"{BASE_TOPIC}/uvb/#")        # All UVB sensors
            client.subscribe(f"{BASE_TOPIC}/timecycle/#")  # Force sensor timecycle
            client.subscribe(f"{BASE_TOPIC}/mode/#")       # Force sensor day/night mode
            client.subscribe(f"{BASE_TOPIC}/summary")      # Summary data
            print(f"📡 Subscribed to sensor topics")
        else:
            print(f"❌ Failed to connect to MQTT broker, return code: {rc}")
    
    def on_disconnect(self, client, userdata, rc):
        print("🔌 Disconnected from MQTT broker")
        self.connected = False
    
    def on_message(self, client, userdata, msg):
        """Handle incoming MQTT messages"""
        try:
            topic = msg.topic
            payload = msg.payload.decode('utf-8')
            
            # Parse JSON data
            data = json.loads(payload)
            
            if topic.endswith('/summary'):
                # Summary data - trigger motor control logic
                self.process_sensor_data()
            else:
                # Individual sensor data
                topic_parts = topic.split('/')
                sensor_type = topic_parts[-2]  # light, uvb, timecycle, or mode
                sensor_id = topic_parts[-1]    # outside_dome, inside_dome, or force_a
                
                if sensor_type in ['timecycle', 'mode']:
                    # Force sensor data
                    self.force_sensor_state[sensor_type] = data.get('value', 'N/A')
                    full_sensor_id = f"{sensor_type}_{sensor_id}"
                    self.sensor_data[full_sensor_id] = data
                    self.last_update[full_sensor_id] = datetime.now().strftime("%H:%M:%S")
                    
                    # Check for mode change and immediately move camera up if switching to day mode
                    if sensor_type == 'mode':
                        current_mode = data.get('value')
                        
                        # Handle first-time mode reception
                        if not self.first_mode_received:
                            self.first_mode_received = True
                            print(f"🎯 First mode received: {current_mode}")
                            
                            if current_mode == 'day':
                                print("☀️ First time day mode detected! Moving camera up and retracting irrigation...")
                                self.immediate_camera_up()
                                self.retract_irrigation()
                            elif current_mode == 'night':
                                print("🌙 First time night mode detected! Deploying irrigation...")
                                self.deploy_irrigation()
                        
                        # Handle subsequent mode changes
                        elif (self.previous_mode is not None and 
                              self.previous_mode != current_mode):
                            if current_mode == 'day':
                                print("☀️ Day mode detected! Moving camera up and retracting irrigation...")
                                self.immediate_camera_up()
                                self.retract_irrigation()
                            elif current_mode == 'night':
                                print("🌙 Night mode detected! Deploying irrigation...")
                        
                        self.previous_mode = current_mode
                else:
                    # Light or UVB sensor data
                    full_sensor_id = f"{sensor_type}_{sensor_id}"
                    self.sensor_data[full_sensor_id] = data
                    self.last_update[full_sensor_id] = datetime.now().strftime("%H:%M:%S")
            
        except json.JSONDecodeError as e:
            print(f"❌ Error parsing JSON: {e}")
        except Exception as e:
            print(f"❌ Error processing message: {e}")
    
    def should_activate_motors(self):
        """Determine if motors should be activated based on sensor data"""
        current_time = time.time()
        
        # Check if motors are busy
        if self.motor_busy:
            print("⏳ Motors currently busy")
            return False, False
        
        # Check if we have received mode data from MQTT
        mode = self.force_sensor_state.get('mode')
        if mode is None:
            print("⏳ Waiting for mode data from MQTT...")
            return False, False
        
        # Get day/night mode
        day_mode = mode == 'day'
        
        # Decision logic based on mode - NO MORE TIMERS
        should_camera = False
        should_irrigation = False
        
        if day_mode:
            # Day mode: Camera stays up always (no timer)
            print("☀️ Day mode - camera stays up always (no timer)")
            should_camera = False  # No cycling - camera stays up
            should_irrigation = False  # Irrigation always inactive in day mode
        else:
            # Night mode: Irrigation motor ALWAYS active (no timer), camera handled within irrigation
            print("🌙 Night mode - irrigation motor ALWAYS active (no timer)")
            should_irrigation = True  # Always active in night mode
            should_camera = False     # Camera handled within irrigation cycle
        
        return should_camera, should_irrigation
    
    def immediate_camera_up(self):
        """Immediately move camera up when day mode is detected"""
        if not self.motor_d:
            print("❌ Camera motor not available for immediate movement")
            return False
        
        try:
            print("📷 Immediate camera movement to day position...")
            self.motor_busy = True
            
            # Move camera up immediately for day mode
            print(f"   ☀️ Day mode: Moving camera upward +{self.motor_settings['camera']['degrees']}°")
            self.motor_d.run_for_degrees(self.motor_settings['camera']['degrees'], 
                                       self.motor_settings['camera']['speed'])
            
            self.last_camera_action = time.time()
            print("✅ Immediate camera movement completed")
            return True
            
        except Exception as e:
            print(f"❌ Error in immediate camera movement: {e}")
            return False
        finally:
            self.motor_busy = False
    
    def deploy_irrigation(self):
        """Deploy irrigation motor down when night mode is detected"""
        if not self.motor_c:
            print("❌ Irrigation motor not available")
            return False
        
        try:
            print("💧 Deploying irrigation for night mode...")
            self.motor_busy = True
            
            # Wait 3 seconds before moving camera down
            print("   ⏰ Waiting 3 seconds before moving camera down...")
            time.sleep(4)
            
            # First, move camera down
            print("   📷 Moving camera down first...")
            if self.motor_d:
                self.motor_d.run_for_degrees(-self.motor_settings['camera']['degrees'], 
                                           self.motor_settings['camera']['speed'])
                print(f"   🌙 Night mode: Camera moved down -{self.motor_settings['camera']['degrees']}°")
            
            # Then deploy irrigation down: -470 degrees and LEAVE IT DOWN
            print(f"   🌙 Night mode: Deploying irrigation -{self.motor_settings['irrigation']['degrees']}° down (staying deployed)")
            self.motor_c.run_for_degrees(-self.motor_settings['irrigation']['degrees'], 
                                       self.motor_settings['irrigation']['speed'])
            
            print("✅ Irrigation deployed and staying down for night mode")
            return True
            
        except Exception as e:
            print(f"❌ Error deploying irrigation: {e}")
            return False
        finally:
            self.motor_busy = False
    
    def retract_irrigation(self):
        """Retract irrigation motor up when day mode is detected"""
        if not self.motor_c:
            print("❌ Irrigation motor not available")
            return False
        
        try:
            print("💧 Retracting irrigation for day mode...")
            self.motor_busy = True
            
            # Retract irrigation back up: +470 degrees
            print(f"   ☀️ Day mode: Retracting irrigation +{self.motor_settings['irrigation']['degrees']}° up")
            self.motor_c.run_for_degrees(self.motor_settings['irrigation']['degrees'], 
                                       self.motor_settings['irrigation']['speed'])
            
            print("✅ Irrigation retracted for day mode")
            return True
            
        except Exception as e:
            print(f"❌ Error retracting irrigation: {e}")
            return False
        finally:
            self.motor_busy = False
    
    def control_camera_motor(self):
        """Control camera motor (motor_d)"""
        if not self.motor_d:
            print("❌ Camera motor not available")
            return False
        
        try:
            print("📷 Moving camera motor...")
            self.motor_busy = True
            
            # Determine direction based on day/night mode
            mode = self.force_sensor_state.get('mode')
            if mode is None:
                print("❌ No mode data available for camera motor")
                return False
            day_mode = mode == 'day'
            
            if day_mode:
                # Day mode: Camera goes upward (+420 degrees)
                print(f"   ☀️ Day mode: Moving camera upward +{self.motor_settings['camera']['degrees']}°")
                self.motor_d.run_for_degrees(self.motor_settings['camera']['degrees'], 
                                           self.motor_settings['camera']['speed'])
            else:
                # Night mode: Camera goes down (-420 degrees)
                print(f"   🌙 Night mode: Moving camera down -{self.motor_settings['camera']['degrees']}°")
                time.sleep(5)
                self.motor_d.run_for_degrees(-self.motor_settings['camera']['degrees'], 
                                           self.motor_settings['camera']['speed'])
            
            self.last_camera_action = time.time()
            print("✅ Camera motor cycle completed")
            return True
            
        except Exception as e:
            print(f"❌ Error controlling camera motor: {e}")
            return False
        finally:
            self.motor_busy = False
    
    def control_irrigation_motor(self):
        """Control irrigation motor (motor_c)"""
        if not self.motor_c:
            print("❌ Irrigation motor not available")
            return False
        
        try:
            print("💧 Moving irrigation motor...")
            self.motor_busy = True
            
            # First, move camera down
            print("   📷 Moving camera down first...")
            if self.motor_d:
                self.motor_d.run_for_degrees(-self.motor_settings['camera']['degrees'], 
                                           self.motor_settings['camera']['speed'])
                print(f"   🌙 Night mode: Camera moved down -{self.motor_settings['camera']['degrees']}°")
            
            # Then deploy irrigation down: -470 degrees and LEAVE IT DOWN
            print(f"   🌙 Night mode: Deploying irrigation -{self.motor_settings['irrigation']['degrees']}° down (staying deployed)")
            self.motor_c.run_for_degrees(-self.motor_settings['irrigation']['degrees'], 
                                       self.motor_settings['irrigation']['speed'])
            
            # NO MORE RETRACTION - irrigation stays down during night mode
            print("   🌙 Night mode: Irrigation deployed and staying down")
            
            self.last_irrigation_action = time.time()
            print("✅ Irrigation motor deployed and staying down")
            return True
            
        except Exception as e:
            print(f"❌ Error controlling irrigation motor: {e}")
            return False
        finally:
            self.motor_busy = False
    
    def process_sensor_data(self):
        """Process sensor data and control motors accordingly"""
        should_camera, should_irrigation = self.should_activate_motors()
        
        if should_camera:
            self.control_camera_motor()
        
        if should_irrigation:
            self.control_irrigation_motor()
        
        # Display current status
        self.display_status()
    
    def display_status(self):
        """Display current sensor and motor status"""
        print("\n" + "="*70)
        print("🤖 SENSOR MOTOR CONTROLLER STATUS")
        print("="*70)
        
        # Display force sensor status
        timecycle = self.force_sensor_state.get('timecycle')
        mode = self.force_sensor_state.get('mode')
        
        print("🔘 FORCE SENSOR STATUS:")
        print("-" * 40)
        if mode is not None:
            mode_icon = "☀️" if mode == 'day' else "🌙"
            print(f"   {mode_icon} Mode: {mode.upper()}")
            if self.first_mode_received:
                print(f"   🎯 First Mode Received: ✅ Yes")
            else:
                print(f"   🎯 First Mode Received: ❌ No")
        else:
            print("   ⏳ Mode: Waiting for MQTT data...")
        
        if timecycle is not None:
            timecycle_icon = "✅" if timecycle else "❌"
            print(f"   {timecycle_icon} TimeCycle: {timecycle}")
        else:
            print("   ⏳ TimeCycle: Waiting for MQTT data...")
        print()
        
        # Display motor status
        print("🔄 MOTOR STATUS:")
        print("-" * 40)
        motor_c_status = "✅ Ready" if self.motor_c else "❌ Not Available"
        motor_d_status = "✅ Ready" if self.motor_d else "❌ Not Available"
        busy_status = "⏳ Busy" if self.motor_busy else "🟢 Idle"
        
        print(f"   Motor C (Irrigation): {motor_c_status}")
        print(f"   Motor D (Camera): {motor_d_status}")
        print(f"   System Status: {busy_status}")
        print()
        
        # Display sensor data
        if self.sensor_data:
            print("📊 SENSOR DATA:")
            print("-" * 40)
            
            light_outside = None
            uvb_outside = None
            
            for sensor_id, data in self.sensor_data.items():
                value = data.get('value', 'N/A')
                unit = data.get('unit', 'N/A')
                last_update = self.last_update.get(sensor_id, 'N/A')
                
                if sensor_id == 'light_outside_dome':
                    light_outside = value
                    status = ""
                    if value != 'N/A':
                        if value > self.thresholds['light_high']:
                            status = "🔴 HIGH"
                        elif value < self.thresholds['light_low']:
                            status = "🔵 LOW"
                        else:
                            status = "🟡 MEDIUM"
                    print(f"   💡 Outside Light: {value} {unit} {status}")
                    print(f"      Last Update: {last_update}")
                
                elif sensor_id == 'uvb_outside_dome':
                    uvb_outside = value
                    status = "✅ Active" if value != 'N/A' and value > self.thresholds['uvb_min'] else "⚠️ Low"
                    print(f"   ☀️ Outside UVB: {value} {unit} {status}")
                    print(f"      Last Update: {last_update}")
            
            print()
            
            # Display control logic
            print("🎯 CONTROL LOGIC:")
            print("-" * 40)
            mode = self.force_sensor_state.get('mode')
            if mode is not None:
                day_mode = mode == 'day'
                print(f"   Day Mode: {'✅ Active' if day_mode else '❌ Inactive'}")
                
                if day_mode:
                    print("   ☀️ Day Mode Actions:")
                    print("      - Motor C (Irrigation): Retracted (inactive)")
                    print("      - Motor D (Camera): Up position always (no cycling)")
                else:
                    print("   🌙 Night Mode Actions:")
                    print("      - Motor C (Irrigation): Deployed and staying down (no cycling)")
                    print("      - Motor D (Camera): Down position (handled within irrigation)")
            else:
                print("   ⏳ Waiting for mode data from MQTT...")
                print("   No motor actions until mode is received")
        
        print("="*70)
    
    def connect(self):
        """Connect to MQTT broker"""
        try:
            self.client.connect(self.broker, self.port, 60)
            self.client.loop_start()
        except Exception as e:
            print(f"❌ Error connecting to MQTT broker: {e}")
    
    def disconnect(self):
        """Disconnect from MQTT broker"""
        self.client.loop_stop()
        self.client.disconnect()

def main():
    print("🚀 Starting SensorCycle Motor Controller...")
    print(f"📡 Connecting to Rotator-PI at {MQTT_BROKER}:{MQTT_PORT}")
    print("🎯 This controller will:")
    print("   - Receive sensor data via MQTT")
    print("   - Motor C (Irrigation): Wait 4s → Camera down → Deploy (-470°) → Retract (+470°) in night mode")
    print("   - Motor D (Camera): Immediate upward 420° when day mode detected (including first time), Down 420° in night mode")
    print("   - Handle first-time mode detection and ensure proper initial positioning")
    print("   - Respect time intervals between cycles")
    
    # Initialize controller
    controller = SensorMotorController(MQTT_BROKER, MQTT_PORT)
    controller.connect()
    
    # Wait for connection
    time.sleep(2)
    
    if not controller.connected:
        print("❌ Could not connect to MQTT broker. Exiting.")
        return
    
    print("\n🎯 Listening for sensor data and controlling motors...")
    print("Press Ctrl+C to stop")
    
    try:
        while True:
            # Keep the program running
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n🛑 Stopping SensorCycle Controller...")
    except Exception as e:
        print(f"❌ Error in main loop: {e}")
    finally:
        controller.disconnect()
        print("👋 SensorCycle Controller stopped")

if __name__ == "__main__":
    main() 