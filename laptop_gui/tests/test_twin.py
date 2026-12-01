
# twin tests, runs main_code with fake hardware

import csv
import queue
import time

from health import RowMatcher
from links import LoopLink
from recorder import CsvRecorder
from schema import HEADER
from twin.run_twin import Twin


class Run:

    def __init__(self, tmp_path, output_rate=0.05, **faults):
        self.queue = queue.Queue()
        self.usb = LoopLink("USB", self.queue)
        self.radio = LoopLink("Radio", self.queue)
        # own folder so a GUI running at the same time can't touch it
        self.twin = Twin(self.usb, self.radio, fix_after_s=0.3, output_rate=output_rate,
                         out_dir=str(tmp_path / "twin"))
        self.twin.faults.update(faults)
        self.matcher = RowMatcher()
        self.recorder = CsvRecorder(str(tmp_path))
        self.usb.start()
        self.radio.start()
        self.twin.start()
        self.radio.write(b"\x01")   # MCU waits for START

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.drain()
            time.sleep(0.02)
        self.drain()

    def drain(self):
        while True:
            try:
                name, row = self.queue.get_nowait()
            except queue.Empty:
                return
            self.matcher.add(name, row)
            self.twin.check_received(name, row)
            if name == "USB":
                self.recorder.write(row)

    def send_stop(self):
        self.radio.write(b"\x02")
        self.wait(0.6)

    def close(self):
        self.twin.stop()
        self.usb.stop()
        self.radio.stop()
        self.drain()
        self.recorder.close()

    def verdicts(self):
        return {layer: verdict for layer, verdict, _ in self.twin.report(self.usb.stats, self.radio.stats)}

    def details(self):
        return {layer: detail for layer, _, detail in self.twin.report(self.usb.stats, self.radio.stats)}


def test_all_layers_pass_and_stop_closes_sd(tmp_path):
    run = Run(tmp_path)
    run.wait(1.5)
    run.send_stop()
    run.close()
    twin = run.twin

    # after STOP the MCU goes back to waiting for START, it doesn't exit
    assert twin.state != "crashed", twin.error
    assert twin.rows_built >= 15
    assert twin.sd_file_state() == "closed cleanly"
    assert set(run.verdicts().values()) == {"PASS"}, run.details()

    # SD, USB, radio all the same
    assert len(twin.sent["SD"]) == len(twin.sent["USB"]) == len(twin.sent["Radio"])
    both, same = twin.sd_vs_usb()
    assert both == same == twin.rows_built
    assert run.matcher.matched == twin.rows_built

    # check sd csv
    with open(tmp_path / "twin" / "sd" / "data.csv", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0][0] == "date" and len(rows[0]) == 16   # MCU header with units
    assert len(rows) == twin.rows_built + 1


def test_runs_code_py_unchanged(tmp_path):
    # runs code.py
    run = Run(tmp_path, output_rate=None)
    run.wait(1.4)
    assert run.twin.state == "running", run.twin.error
    assert run.usb.stats.rows_ok >= 2
    run.close()
    # no STOP -> sd file left open
    assert run.twin.state == "powered off"
    assert run.twin.sd_file_state() == "left open"
    assert run.verdicts()["L3 SD card"] == "LOSS"


def test_recorded_csv_opens_as_table(tmp_path):
    run = Run(tmp_path)
    run.wait(1.0)
    run.close()
    with open(run.recorder.path, newline="") as f:
        rows = list(csv.reader(f))
    assert ",".join(rows[0]) == HEADER
    assert len(rows) == run.recorder.rows + 1
    assert all(len(r) == 16 for r in rows)
    fixes = [r[2] for r in rows[1:]]
    assert "False" in fixes and "True" in fixes


def test_gps_without_fix_sends_empty_position(tmp_path):
    run = Run(tmp_path, gps_no_fix=True)
    run.wait(0.8)
    run.close()
    assert run.verdicts()["L2 MCU"] == "PASS"
    sample = next(iter(run.twin.sent["USB"].values())).split(",")
    assert sample[2:7] == ["False", "None", "None", "None", "None"]


def test_radio_loss_is_reported(tmp_path):
    RowMatcher.WINDOW_S, old = 0.3, RowMatcher.WINDOW_S
    try:
        run = Run(tmp_path, radio_drop=0.5)
        run.wait(1.5)
        run.close()
    finally:
        RowMatcher.WINDOW_S = old
    v = run.verdicts()
    assert v["L3 Radio"] == "LOSS"
    assert v["L3 USB"] == "PASS"
    assert run.twin.radio_dropped > 0
    assert run.matcher.radio_missing > 0


def test_radio_garble_is_caught(tmp_path):
    run = Run(tmp_path, radio_garble=True)
    run.wait(2.0)
    run.close()
    assert run.twin.radio_garbled > 0
    assert run.radio.stats.rows_bad + run.twin.rx_changed["Radio"] > 0
    assert run.verdicts()["L3 Radio"] == "LOSS"
    assert run.verdicts()["L4 GUI"] == "PASS"


def test_usb_unplug_keeps_sd_and_radio_going(tmp_path):
    run = Run(tmp_path)
    run.wait(0.5)
    run.twin.faults["usb_unplugged"] = True
    run.usb.connected = False
    run.wait(0.8)
    run.close()
    v = run.verdicts()
    assert run.usb.stats.status() == "lost"
    assert v["L3 USB"] == "LOSS"
    assert v["L3 Radio"] == "PASS"
    assert len(run.twin.sent["SD"]) > run.usb.stats.rows_ok


def test_imu_unplug_crash_is_located(tmp_path):
    # no try/except in MCU.py so it crashes
    run = Run(tmp_path)
    run.wait(0.4)
    run.twin.faults["imu_unplugged"] = True
    run.wait(0.4)
    run.close()
    assert run.twin.state == "crashed"
    assert "IMU.py line" in run.twin.error
    assert run.verdicts()["L2 MCU"] == "FAIL"


def test_sd_removed_crash_is_located(tmp_path):
    run = Run(tmp_path)
    run.wait(0.4)
    run.twin.faults["sd_removed"] = True
    run.wait(0.4)
    run.close()
    assert run.twin.state == "crashed"
    assert "MCU.py line" in run.twin.error


def test_pulled_cable_marks_link_lost():
    q = queue.Queue()
    usb = LoopLink("USB", q)
    usb.start()
    usb.connected = False
    time.sleep(0.5)
    assert usb.stats.status() == "lost"
    usb.stop()
