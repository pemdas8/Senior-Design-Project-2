
# saves USB rows to a csv in laptop_gui/logs


# use this as the header for the log files

# print("date,time elapsed (seconds),GPS has fix (boolean),satellites (count),"
#                     "longitude (degrees),latitude (degrees),altitude (meters: MSL),"
#                     "acc_x (m/s^2),acc_y (m/s^2),acc_z (m/s^2),"
#                     "gyro_x (rad/s),gyro_y (rad/s),gyro_z (rad/s),"
#                     "magnet_x (uT),magnet_y (uT),magnet_z (uT)"
#                     )



import os
import time

from schema import HEADER


class CsvRecorder:

    def __init__(self, folder):
        os.makedirs(folder, exist_ok=True)
        name = time.strftime("run_%Y-%m-%d_%H%M%S.csv")
        self.path = os.path.join(folder, name)
        self.rows = 0
        self._file = open(self.path, "w", newline="")   # newline="" or excel shows blank rows
        self._file.write(HEADER + "\n")
        self._last_flush = time.monotonic()

    def write(self, row):
        self._file.write(row["_raw"] + "\n")
        self.rows += 1
        if time.monotonic() - self._last_flush > 1.0:
            self._file.flush()
            self._last_flush = time.monotonic()

    def close(self):
        if not self._file.closed:
            self._file.flush()
            self._file.close()
            # don't keep empty logs
            if self.rows == 0:
                os.remove(self.path)
