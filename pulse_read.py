# import serial
# import time

# # Replace 'COM3' with your Arduino port
# # (Example: COM3, COM4 on Windows | /dev/ttyUSB0 on Linux)
# port = 'COM4'

# baud_rate = 115200

# try:
#     arduino = serial.Serial(port, baud_rate, timeout=1)
#     time.sleep(2)  # wait for connection to stabilize

#     print("Connected to Arduino...\n")

#     while True:
#         if arduino.in_waiting > 0:
#             data = arduino.readline().decode('utf-8', errors='ignore').strip()
#             print(data)

# except Exception as e:
#     print("Error:", e)



import serial
import time

port = 'COM4'
baud_rate = 115200

THRESHOLD = 550
MIN_TIME_BETWEEN_BEATS = 0.5   # seconds (prevents double counting)

last_beat_time = 0
prev_signal = 0

try:
    arduino = serial.Serial(port, baud_rate, timeout=1)
    time.sleep(2)

    print("Connected to Arduino...\n")

    while True:
        if arduino.in_waiting > 0:
            data = arduino.readline().decode('utf-8', errors='ignore').strip()

            if data.isdigit():
                signal = int(data)

                # Detect rising edge (actual beat)
                if signal > THRESHOLD and prev_signal <= THRESHOLD:
                    current_time = time.time()

                    if current_time - last_beat_time > MIN_TIME_BETWEEN_BEATS:
                        if last_beat_time != 0:
                            time_diff = current_time - last_beat_time
                            bpm = 60 / time_diff
                            print(f"BPM: {int(bpm)}")

                        last_beat_time = current_time

                prev_signal = signal

except Exception as e:
    print("Error:", e)