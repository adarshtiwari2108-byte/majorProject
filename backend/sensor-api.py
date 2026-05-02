import serial
import numpy as np
import time
from flask import Flask, jsonify
from flask_socketio import SocketIO
from flask_cors import CORS
import joblib

# ---------------- CONFIG ----------------
PORT = 'COM4'
BAUD = 115200

THRESHOLD = 550
MIN_TIME_BETWEEN_BEATS = 0.6   # Increased to remove false beats
MAX_SAMPLES = 10

# ---------------- LOAD MODEL ----------------
model = joblib.load('xgb_classifier92.joblib')

# ---------------- FLASK SETUP ----------------
app = Flask(__name__)
CORS(app)

# ✅ FIX: No Eventlet warning
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

ser = None
collecting_data = False

# ---------------- ROUTES ----------------
@app.route('/')
def index():
    return 'API Running'

@app.route('/start-collection', methods=['POST'])
def start_collection():
    global collecting_data
    if not collecting_data:
        collecting_data = True
        socketio.start_background_task(read_serial_data)
        return jsonify({'status': 'started'})
    return jsonify({'status': 'already_running'})

# ---------------- SERIAL + RR LOGIC ----------------
def read_serial_data():
    global ser, collecting_data

    rr_intervals = []
    last_beat_time = 0
    prev_signal = 0

    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
        print("Connected to Arduino")

        while collecting_data:
            try:
                line = ser.readline().decode(errors='ignore').strip()

                if not line.isdigit():
                    continue

                signal = int(line)

                #Beat Detection (Improved)
                if signal > THRESHOLD and prev_signal <= THRESHOLD:
                    current_time = time.time()

                    if current_time - last_beat_time > MIN_TIME_BETWEEN_BEATS:
                        if last_beat_time != 0:
                            rr_interval = (current_time - last_beat_time) * 1000  # ms

                            # Strong filtering (removes false spikes)
                            if 500 < rr_interval < 1200:
                                rr_intervals.append(rr_interval)

                                heart_rate = 60000 / rr_interval

                                data = {
                                    'rr_interval': round(rr_interval, 2),
                                    'heart_rate': round(heart_rate, 2)
                                }

                                print(data)
                                socketio.emit('new_data', data)

                        last_beat_time = current_time

                prev_signal = signal

                # Stop after enough samples
                if len(rr_intervals) >= MAX_SAMPLES:
                    collecting_data = False
                    break

            except Exception as e:
                print("Read error:", e)

            socketio.sleep(0.01)

        print("Data collection complete")
        calculate_summary(rr_intervals)

    except Exception as e:
        print("Serial error:", e)

    finally:
        if ser and ser.is_open:
            ser.close()
        collecting_data = False

# ---------------- SUMMARY + ML ----------------
def calculate_summary(rr_intervals):
    if not rr_intervals:
        return

    rr = np.array(rr_intervals)

    mean_rr = np.mean(rr)
    median_rr = np.median(rr)
    sdrr = np.std(rr)
    rmssd = np.sqrt(np.mean(np.diff(rr) ** 2))
    sdsd = np.std(np.diff(rr), ddof=1)
    sdrr_rmssd = sdrr / rmssd if rmssd != 0 else 0

    # ML Prediction
    features = [mean_rr, median_rr, sdrr]
    prediction = model.predict([features])[0]

    avg_hr = 60000 / mean_rr

    summary = {
        'MEAN_RR': round(mean_rr, 2),
        'MEDIAN_RR': round(median_rr, 2),
        'SDRR': round(sdrr, 2),
        'RMSSD': round(rmssd, 2),
        'SDSD': round(sdsd, 2),
        'SDRR_RMSSD': round(sdrr_rmssd, 2),
        'prediction': int(prediction),
        'heartRate': round(avg_hr, 2)
    }

    print("Summary:", summary)
    socketio.emit('data_summary', summary)

# ---------------- SOCKET EVENTS ----------------
@socketio.on('connect')
def connect():
    print("Client connected")

@socketio.on('disconnect')
def disconnect():
    print("Client disconnected")

# ---------------- RUN ----------------
if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)