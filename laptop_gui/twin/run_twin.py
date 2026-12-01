
# digital twin, runs main_code on the laptop with fake hardware
# L1 sensors, L2 MCU, L3 SD / USB / radio, L4 GUI
# each layer gets checked against the one before it

import importlib
import os
import random
import runpy
import sys
import threading
import time
import traceback

from schema import parse_line
from twin import fake_hw
from twin.fake_sensors import World

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MAIN_CODE = os.path.join(REPO, "main_code")
OUT_DIR = os.path.join(os.path.dirname(HERE), "twin_out")

LINKS = ("SD", "USB", "Radio")
GPS_KEYS = ("satellites", "longitude", "latitude", "altitude_MSL_m")


class TwinHalted(Exception):
    # stops the MCU thread (power off)
    pass


class _SdFile:
    """
    fake sd card file, writes to twin_out/sd/
    """

    def __init__(self, twin, path, mode):
        self.twin = twin
        self.path = path
        self._file = open(path, mode, newline="")
        self._buffer = ""
        self.closed_by_mcu = False

    def write(self, text):
        if self.twin.faults["sd_removed"]:
            raise OSError(5, "Input/output error (SD card removed)")
        self._file.write(text)
        self._buffer += text
        *lines, self._buffer = self._buffer.split("\n")
        for line in lines:
            self.twin.tap("SD", line)
        return len(text)

    def flush(self):
        if self.twin.faults["sd_removed"]:
            raise OSError(5, "Input/output error (SD card removed)")
        self._file.flush()

    def close(self):
        self._file.close()
        self.closed_by_mcu = True

    def power_off(self):
        if not self._file.closed:
            self._file.close()


class Twin:

    def __init__(self, usb_link, radio_link, fix_after_s=8.0, output_rate=None, out_dir=OUT_DIR):
        """
        output_rate None = run code.py, a number = run MCU(output_rate) directly (faster tests)
        """
        self.usb_link = usb_link
        self.radio_link = radio_link
        radio_link.on_write = self._on_gui_write
        self.output_rate = output_rate
        self.out_dir = out_dir

        self.world = None
        self.fix_after_s = fix_after_s
        self.faults = {
            "gps_no_fix": False,
            "imu_unplugged": False,
            "sd_removed": False,
            "usb_unplugged": False,
            "radio_drop": 0.0,       # fraction of rows lost
            "radio_garble": False,   # corrupts ~1 in 5 rows
        }

        # L1
        self.truth = {}
        self.gps_reads = 0
        self.imu_reads = 0
        # L2
        self.state = "not started"   # running, stopped, crashed, powered off
        self.error = ""
        self.expected = {}           # time key -> expected values
        self.rows_built = 0
        self.l2_bad = 0
        self.l2_last_bad = ""
        # L3
        self.sent = {name: {} for name in LINKS}   # time key -> line sent
        self.sd_mount_path = None
        self.sd_header_ok = None
        self.sd_file = None
        self.radio_garbled = 0
        self.radio_dropped = 0
        # L4
        self.rx_keys = {name: set() for name in LINKS}
        self.rx_same = {name: 0 for name in LINKS}
        self.rx_changed = {name: 0 for name in LINKS}
        self.e2e_ok = 0
        self.e2e_bad = 0
        self.e2e_last_bad = ""

        self._usb_text = ""
        self._radio_text = ""
        self._commands = bytearray()
        self._lock = threading.Lock()
        self._halt = threading.Event()
        self._thread = None

    def start(self):
        fake_hw.install()
        fake_hw.current = self
        self.world = World(self.fix_after_s)
        os.makedirs(os.path.join(self.out_dir, "sd"), exist_ok=True)

        # append not insert, main_code/code.py would hide python's "code" module
        if MAIN_CODE not in sys.path:
            sys.path.append(MAIN_CODE)
        # don't make __pycache__ in main_code (gets copied to feather)
        old_flag, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            mcu_module = importlib.import_module("MCU")
        finally:
            sys.dont_write_bytecode = old_flag
        # redirect MCU.py print -> USB, open -> SD
        mcu_module.print = self._usb_print
        mcu_module.open = self._sd_open

        self.state = "running"
        self._thread = threading.Thread(target=self._run, args=(mcu_module,), name="twin MCU", daemon=True)
        self._thread.start()

    def stop(self):
        # power off, not a STOP command
        self._halt.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self.sd_file is not None:
            self.sd_file.power_off()

    def _run(self, mcu_module):
        try:
            if self.output_rate is None:
                runpy.run_path(os.path.join(MAIN_CODE, "code.py"),
                               init_globals={"print": self._usb_print}, run_name="__main__")
            else:
                self._usb_print("MCU started")
                mcu_module.MCU(output_rate=self.output_rate).run()
                self._usb_print("MCU stopped")
            self.state = "stopped"
        except TwinHalted:
            self.state = "powered off"
        except Exception as err:
            self.state = "crashed"
            self.error = f"{type(err).__name__}: {err}{self._where(err)}"

    @staticmethod
    def _where(err):
        # file and line in main_code where the crash happened
        frames = [f for f in traceback.extract_tb(err.__traceback__)
                  if os.path.abspath(f.filename).startswith(MAIN_CODE)]
        if not frames:
            return ""
        f = frames[-1]
        return f" ({os.path.basename(f.filename)} line {f.lineno})"

    def _usb_print(self, *args, sep=" ", end="\n", **kwargs):
        self._usb_text += sep.join(str(a) for a in args) + end
        *lines, self._usb_text = self._usb_text.split("\n")
        for line in lines:
            self.tap("USB", line)
            if not self.faults["usb_unplugged"]:
                self.usb_link.feed(line)

    def _sd_open(self, path, mode="r", *args, **kwargs):
        if self.faults["sd_removed"]:
            raise OSError(5, "Input/output error (SD card removed)")
        mount = self.sd_mount_path or "/sd"
        if not path.startswith(mount + "/"):
            raise OSError(2, f"twin only has the SD card, cannot open {path}")
        local = os.path.join(self.out_dir, "sd", path[len(mount) + 1:])
        self.sd_file = _SdFile(self, local, mode)
        return self.sd_file

    def on_radio_write(self, data):
        self._radio_text += bytes(data).decode("utf-8", errors="replace")
        *lines, self._radio_text = self._radio_text.split("\n")
        for line in lines:
            self.tap("Radio", line)
            if random.random() < self.faults["radio_drop"]:
                self.radio_dropped += 1
                continue
            if self.faults["radio_garble"] and random.random() < 0.2 and len(line) > 10:
                i = random.randrange(len(line))
                line = line[:i] + "#" + line[i + 1:]
                self.radio_garbled += 1
            self.radio_link.feed(line)
        return len(data)

    def on_radio_read(self, nbytes):
        if self._halt.is_set():
            raise TwinHalted()
        time.sleep(0.001)   # keeps the MCU loop from using 100% cpu
        with self._lock:
            if not self._commands:
                return None
            n = len(self._commands) if nbytes is None else nbytes
            out = bytes(self._commands[:n])
            del self._commands[:n]
            return out

    def radio_in_waiting(self):
        with self._lock:
            return len(self._commands)

    def _on_gui_write(self, data):
        with self._lock:
            self._commands.extend(data)

    def tap(self, link, line):
        # every line the MCU sends on SD / USB / radio
        if link == "SD" and self.sd_header_ok is None:
            self.sd_header_ok = parse_line(line)[1] == "header"
            return
        row, reason = parse_line(line)
        if row is None:
            return
        key = line.strip().split(",")[1]
        self.sent[link][key] = line.strip()
        if key not in self.expected:
            self._check_l2(key, row)

    def _check_l2(self, key, row):
        # L2, row should equal the last sensor values
        self.rows_built += 1
        g = self.truth.get("gps", {})
        acc = self.truth.get("acceleration", (None,) * 3)
        gyro = self.truth.get("gyro", (None,) * 3)
        mag = self.truth.get("magnetic", (None,) * 3)

        exp = {"GPS has fix": bool(g.get("has_fix"))}
        if g.get("has_fix"):
            exp.update({"satellites": g["satellites"], "longitude": g["longitude"],
                        "latitude": g["latitude"], "altitude_MSL_m": g["altitude_m"]})
        else:
            # GPS.py returns None with no fix
            exp.update({k: None for k in GPS_KEYS})
        for prefix, values in (("acc", acc), ("gyro", gyro), ("magnet", mag)):
            for axis, value in zip("xyz", values):
                exp[f"{prefix}_{axis}"] = value
        self.expected[key] = exp

        wrong = [k for k, v in exp.items() if row[k] != v]
        if wrong:
            self.l2_bad += 1
            self.l2_last_bad = ", ".join(f"{k}={row[k]} expected {exp[k]}" for k in wrong[:2])

    def check_received(self, link, row):
        # L4, called by the GUI for every row
        key = row["_raw"].split(",")[1]
        self.rx_keys[link].add(key)
        sent = self.sent[link].get(key)
        if sent is None or sent != row["_raw"]:
            self.rx_changed[link] += 1
            return
        self.rx_same[link] += 1

        exp = self.expected.get(key)
        if exp is None:
            return
        wrong = [k for k, v in exp.items() if row[k] != v]
        if wrong:
            self.e2e_bad += 1
            self.e2e_last_bad = f"{link}: " + ", ".join(wrong[:3])
        else:
            self.e2e_ok += 1

    def sd_vs_usb(self):
        # returns (rows in both, rows identical)
        sd, usb = self.sent["SD"], self.sent["USB"]
        both = sd.keys() & usb.keys()
        same = sum(1 for k in both if sd[k] == usb[k])
        return len(both), same

    def not_received(self, link):
        # skip the last second, those may still be in flight
        sent = self.sent[link]
        if not sent:
            return 0
        newest = max(float(k) for k in sent)
        return sum(1 for k in sent if k not in self.rx_keys[link] and float(k) < newest - 1.0)

    def sd_file_state(self):
        if self.sd_file is None:
            return "not opened"
        if self.sd_file.closed_by_mcu:
            return "closed cleanly"
        if self.state == "running":
            return "open"
        return "left open"

    def report(self, usb_stats, radio_stats):
        """
        list of (layer, PASS/FAIL/LOSS/WAIT, detail)
        """
        rows = []

        # L1 sensors
        g = self.truth.get("gps", {})
        fix = "fix" if g.get("has_fix") else "searching"
        detail = f"GPS {self.gps_reads} reads ({fix}, {g.get('satellites') or 0} sats)   IMU {self.imu_reads} reads"
        if self.faults["imu_unplugged"]:
            rows.append(("L1 Sensors", "FAIL", "IMU not answering on I2C"))
        elif self.gps_reads == 0:
            rows.append(("L1 Sensors", "WAIT", detail))
        else:
            rows.append(("L1 Sensors", "PASS", detail))

        # L2 MCU
        detail = f"{self.rows_built} rows built, {self.rows_built - self.l2_bad} match the sensors   MCU {self.state}"
        if self.state == "crashed":
            rows.append(("L2 MCU", "FAIL", f"MCU CRASHED  {self.error}"))
        elif self.l2_bad:
            rows.append(("L2 MCU", "FAIL", f"{detail}   last: {self.l2_last_bad}"))
        elif self.rows_built == 0:
            rows.append(("L2 MCU", "WAIT", detail))
        else:
            rows.append(("L2 MCU", "PASS", detail))

        # L3 SD card
        n = len(self.sent["SD"])
        both, same = self.sd_vs_usb()
        header = {None: "-", True: "ok", False: "WRONG"}[self.sd_header_ok]
        file_state = self.sd_file_state()
        detail = f"{n} rows, header {header}, {same}/{both} same as USB, file {file_state}"
        if self.sd_header_ok is False or same < both or self.faults["sd_removed"]:
            rows.append(("L3 SD card", "FAIL", detail))
        elif file_state == "left open":
            why = "MCU crashed" if self.state == "crashed" else "power cut without STOP"
            rows.append(("L3 SD card", "LOSS", f"{detail} ({why})"))
        elif n == 0:
            rows.append(("L3 SD card", "WAIT", detail))
        else:
            rows.append(("L3 SD card", "PASS", detail))

        # L3 USB and radio
        for link, stats in (("USB", usb_stats), ("Radio", radio_stats)):
            sent = len(self.sent[link])
            same, changed, bad = self.rx_same[link], self.rx_changed[link], stats.rows_bad
            corrupted = changed + bad
            missing = max(0, self.not_received(link) - bad)
            detail = f"sent {sent}, GUI got {same} intact"
            if corrupted:
                detail += f", {corrupted} corrupted"
            if missing:
                detail += f", {missing} lost"
            if stats.state == "lost":
                detail += "   link unplugged"
            if link == "Radio" and (self.radio_dropped or self.radio_garbled):
                detail += f"  (air: {self.radio_dropped} dropped, {self.radio_garbled} garbled)"

            fault_on = (link == "USB" and self.faults["usb_unplugged"]) or \
                       (link == "Radio" and (self.faults["radio_drop"] or self.faults["radio_garble"]))
            if sent == 0:
                verdict = "WAIT"
            elif missing or changed or bad or stats.state == "lost":
                # LOSS if a fault is on, otherwise FAIL
                verdict = "LOSS" if fault_on else "FAIL"
            else:
                verdict = "PASS"
            rows.append((f"L3 {link}", verdict, detail))

        # L4 GUI
        total = self.e2e_ok + self.e2e_bad
        detail = f"{self.e2e_ok}/{total} rows received show the exact sensor values"
        if self.e2e_bad:
            rows.append(("L4 GUI", "FAIL", f"{detail}   last: {self.e2e_last_bad}"))
        elif total == 0:
            rows.append(("L4 GUI", "WAIT", detail))
        else:
            rows.append(("L4 GUI", "PASS", detail))

        return rows
