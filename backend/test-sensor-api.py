import serial
import numpy as np
from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import joblib
import random
import time

# Load the model
model = joblib.load('xgb_classifier92.joblib')

# Initialize Flask app and enable CORS
app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})  # Enable CORS for all origins

# Initialize Socket.IO with CORS settings
socketio = SocketIO(app, cors_allowed_origins="*")

ser = None
collecting_data = False

@app.route('/')
def index():
    return 'Flask API'

@app.route('/start-collection', methods=['POST'])
def start_collection():
    global collecting_data
    if not collecting_data:
        collecting_data = True
        
        data = request.get_json()  # Get the JSON data from the POST request
        testing = data.get('testing', False)  # Get the 'testing' parameter, default to False if not provided

        if testing:
            socketio.start_background_task(target=generate_random_data)
        else:
            socketio.start_background_task(target=read_serial_data)
        
        return jsonify({'status': 'started', 'testing': testing})
    return jsonify({'status': 'already_running'})

def read_serial_data():
    global ser, collecting_data
    try:
        ser = serial.Serial('COM4', 9600)  # Replace 'COM4' with the appropriate port for your Arduino
        rr_intervals = []

        print("Collecting data...")

        while collecting_data:
            if ser.in_waiting:
                try:
                    line = ser.readline().decode('utf-8').strip()
                    rr_interval = int(line)
                    if 300 < rr_interval < 1200:
                        rr_intervals.append(rr_interval)
                        heart_beat = (60 * 1000) / rr_interval
                        data = {
                            'rr_interval': rr_interval,
                            'heart_beat': heart_beat
                        }
                        print(f"Sending data: {data}")
                        socketio.emit('new_data', data)
                        if len(rr_intervals) >= 100:
                            collecting_data = False
                            break
                except ValueError:
                    continue
        ser.close()
        print("Data collection complete.")

        calculate_summary(rr_intervals)

    except serial.SerialException as e:
        print(f"Serial error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
    finally:
        if ser and ser.is_open:
            ser.close()
        collecting_data = False

def generate_random_data():
    global collecting_data
    print("Generating random data...")

    rr_intervals = []

    while collecting_data:
        rr_interval = random.randint(300, 1200)  # Generate a random RR interval between 300 and 1200 ms
        heart_beat = (60 * 1000) / rr_interval  # Calculate heart beat based on RR interval
        rr_intervals.append(rr_interval)

        data = {
            'rr_interval': rr_interval,
            'heart_beat': heart_beat
        }
        print(f"Sending random data: {data}")
        socketio.emit('new_data', data)

        if len(rr_intervals) >= 100:
            collecting_data = False
            break
        
        time.sleep(1)  # Wait for 1 second before generating the next data point

    calculate_summary(rr_intervals)

    print("Random data generation complete.")

def calculate_summary(rr_intervals):
    if rr_intervals:
        rr_intervals_sec = np.array(rr_intervals)

        mean_rr = np.mean(rr_intervals_sec)
        median_rr = np.median(rr_intervals_sec)
        sdrr = np.std(rr_intervals_sec)
        rmssd = np.sqrt(np.mean(np.diff(rr_intervals_sec) ** 2)) / 10
        sdrr_rmssd = sdrr / rmssd
        diff = np.diff(rr_intervals)
        sdsd = np.std(diff, ddof=1) / 10

        features = [mean_rr, median_rr, sdrr]
        prediction = model.predict([features])
        print('model result = ', prediction[0])

        avg_rr_interval = sum(rr_intervals) / len(rr_intervals)
        avg_heart_beat = (60 * 1000) / avg_rr_interval

        featuresDict = {
            'MEAN_RR': mean_rr,
            'MEDIAN_RR': median_rr,
            'SDRR': sdrr,
            'RMSSD': rmssd,
            'SDSD': sdsd,
            'SDRR_RMSSD': sdrr_rmssd,
            'prediction': int(prediction[0]),
            'heartRate': avg_heart_beat
        }
        socketio.emit('data_summary', featuresDict)
        print(f"Sending summary data: {featuresDict}")

@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    socketio.run(app)
