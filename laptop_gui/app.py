
# laptop GUI, run from repo root: py laptop_gui\app.py

import os
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from health import RowMatcher
from links import LoopLink, SerialLink, explain_error, list_ports
from recorder import CsvRecorder
from twin.run_twin import Twin

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(HERE, "logs")

POLL_MS = 50              # ms
NO_DATA_TIMEOUT_S = 4.0   # sec, back to menu if no USB data
STOP_BYTE = b"\x02"       # same as MCU.py
START_BYTE = b"\x01"      # same as MCU.py

BG = "#dcdad5"
FIELD_BG = "#ffffff"
TEXT = "#1a1a1a"
DIM = "#8a8a8a"
GREEN = "#1e7b34"
AMBER = "#a86400"
RED = "#b00020"

LABEL_FONT = ("Segoe UI", 10)
SMALL_FONT = ("Segoe UI", 9)
READOUT_FONT = ("Consolas", 14)
STATUS_FONT = ("Consolas", 14, "bold")
LINK_FONT = ("Consolas", 10)


class Session:
    """
    one Start Display -> End Display run
    """

    def __init__(self, simulated, usb_port, radio_port, record):
        self.queue = queue.Queue()
        self.matcher = RowMatcher()
        self.record = record
        self.recorder = None
        self.twin = None
        self.stop_result = None
        self.usb_port = "digital twin" if simulated else usb_port
        self.usb_is_bluetooth = any(device == usb_port and kind == "bluetooth"
                                    for device, _, kind in ([] if simulated else list_ports()))

        if simulated:
            self.usb = LoopLink("USB", self.queue)
            self.radio = LoopLink("Radio", self.queue)
            self.twin = Twin(self.usb, self.radio)
        else:
            self.usb = SerialLink("USB", self.queue, usb_port)
            self.radio = SerialLink("Radio", self.queue, radio_port) if radio_port else None

    def start(self):
        self.usb.start()
        if self.radio is not None:
            try:
                self.radio.start()
            except Exception as err:
                self.radio.stats.state = "lost"
                self.radio.stats.error = explain_error(err)
        if self.twin is not None:
            self.twin.start()
        if self.record:
            self.recorder = CsvRecorder(LOG_DIR)

    def stop(self):
        if self.twin is not None:
            self.twin.stop()
        self.usb.stop()
        if self.radio is not None:
            self.radio.stop()
        if self.recorder is not None:
            self.recorder.close()

    def drain(self):
        """
        empty the queue, return newest USB row
        """
        newest = None
        while True:
            try:
                name, row = self.queue.get_nowait()
            except queue.Empty:
                return newest
            if self.radio is not None:
                self.matcher.add(name, row)
            if self.twin is not None:
                self.twin.check_received(name, row)
            if name == "USB":
                newest = row
                if self.recorder is not None:
                    self.recorder.write(row)

    def stop_link(self):
        """
        link to send STOP on: radio if open, else the main port if it is bluetooth
        """
        if self.radio is not None and self.radio.stats.state == "open":
            return self.radio
        if self.usb_is_bluetooth:
            return self.usb
        return None

    def send_stop(self, command=STOP_BYTE):
        # sends STOP or START, in a thread so a stuck bluetooth write can't freeze the GUI
        # result goes in self.stop_result, read by the GUI poll
        link = self.stop_link()
        self.stop_result = "sending"

        def work():
            try:
                link.write(command)
                self.stop_result = "ok"
            except Exception as err:
                self.stop_result = explain_error(err)

        threading.Thread(target=work, name="send STOP", daemon=True).start()


def readout(parent, width=12):
    return tk.Label(parent, text="---", width=width, anchor="e", font=READOUT_FONT,
                    bg=FIELD_BG, fg=TEXT, relief="sunken", bd=1, padx=6)


def fmt(value, spec):
    return "---" if value is None else format(value, spec)


def short_path(path):
    # relpath errors if cwd is on a different drive
    try:
        return os.path.relpath(path)
    except ValueError:
        return path


class MenuScreen(ttk.Frame):

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.port_lookup = {}   # combobox text -> COM name

        ttk.Label(self, text="Localization Device", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(self, text="ECEN 4013 Project 2  -  GPS / IMU data viewer", font=SMALL_FONT).pack(anchor="w", pady=(0, 10))

        box = ttk.LabelFrame(self, text="Connection", padding=10)
        box.pack(fill="x")

        self.source = tk.StringVar(value="device")
        ttk.Label(box, text="Source").grid(row=0, column=0, sticky="w", pady=3)
        src = ttk.Frame(box)
        src.grid(row=0, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(src, text="Device", value="device", variable=self.source,
                        command=self._source_changed).pack(side="left")
        ttk.Radiobutton(src, text="Digital twin (no hardware)", value="sim", variable=self.source,
                        command=self._source_changed).pack(side="left", padx=(12, 0))

        ttk.Label(box, text="USB port").grid(row=1, column=0, sticky="w", pady=3)
        self.usb_box = ttk.Combobox(box, state="readonly", width=48)
        self.usb_box.grid(row=1, column=1, sticky="w")
        self.refresh_btn = ttk.Button(box, text="Refresh", command=self.refresh_ports)
        self.refresh_btn.grid(row=1, column=2, padx=(8, 0))

        ttk.Label(box, text="Radio port").grid(row=2, column=0, sticky="w", pady=3)
        self.radio_box = ttk.Combobox(box, state="readonly", width=48)
        self.radio_box.grid(row=2, column=1, sticky="w")
        ttk.Label(box, text="optional, HC-05 Bluetooth", font=SMALL_FONT).grid(row=2, column=2, sticky="w", padx=(8, 0))

        self.record = tk.BooleanVar(value=True)
        ttk.Checkbutton(box, text=f"Save USB stream to CSV  ({short_path(LOG_DIR)})",
                        variable=self.record).grid(row=3, column=1, columnspan=2, sticky="w", pady=(6, 0))
        box.columnconfigure(0, minsize=90)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", pady=12)
        ttk.Button(buttons, text="Start Display", command=self._start).pack(side="left")
        ttk.Button(buttons, text="Exit", command=app.shutdown).pack(side="right")

        self.message = tk.Label(self, text="", font=LABEL_FONT, bg=BG, anchor="w", justify="left", wraplength=640)
        self.message.pack(fill="x")

        self.refresh_ports()

    def refresh_ports(self):
        ports = list_ports()
        self.port_lookup = {"(none)": None}
        usb_values, radio_values = [], ["(none)"]
        usb_pick, radio_pick = None, "(none)"
        for device, description, kind in ports:
            text = f"{device}  -  {description}"
            self.port_lookup[text] = device
            usb_values.append(text)
            radio_values.append(text)
            if kind == "feather" and usb_pick is None:
                usb_pick = text
            if kind == "bluetooth" and radio_pick == "(none)":
                radio_pick = text

        # keep current pick if still plugged in
        if self.usb_box.get() in usb_values:
            usb_pick = self.usb_box.get()
        if self.radio_box.get() in radio_values:
            radio_pick = self.radio_box.get()

        self.usb_box["values"] = usb_values
        self.radio_box["values"] = radio_values
        self.usb_box.set(usb_pick or (usb_values[0] if usb_values else ""))
        self.radio_box.set(radio_pick)

    def set_message(self, text, color=TEXT):
        self.message.config(text=text, fg=color)

    def _source_changed(self):
        state = "disabled" if self.source.get() == "sim" else "readonly"
        self.usb_box.config(state=state)
        self.radio_box.config(state=state)
        self.refresh_btn.config(state="disabled" if state == "disabled" else "normal")

    def _start(self):
        simulated = self.source.get() == "sim"
        usb_port = self.port_lookup.get(self.usb_box.get())
        radio_port = self.port_lookup.get(self.radio_box.get())
        if not simulated:
            if usb_port is None:
                self.set_message("No USB port selected. Plug in the device and press Refresh.", RED)
                return
            if usb_port == radio_port:
                self.set_message("USB and radio cannot be the same port.", RED)
                return
        self.set_message("")
        self.app.start_display(simulated, usb_port, radio_port, self.record.get())


class DisplayScreen(ttk.Frame):

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.session = None
        self.job = None
        self.started = 0.0
        self.last_row = None

        top = ttk.Frame(self)
        top.pack(fill="x")

        # GPS
        gps =ttk.LabelFrame(top, text="GPS", padding=10)
        gps.pack(side="left", fill="y")
        self.gps_status = tk.Label(gps, text="WAITING", width=12, anchor="w", font=STATUS_FONT, bg=BG, fg=DIM)
        self.sats = readout(gps, width=4)
        self.lat = readout(gps)
        self.lon = readout(gps)
        self.elev = readout(gps)
        rows = [
            ("Status", self.gps_status, ""),
            ("Satellites", self.sats, ""),
            ("Latitude", self.lat, "deg"),
            ("Longitude", self.lon, "deg"),
            ("Elevation", self.elev, "m (MSL)"),
        ]
        for r, (name, widget, unit) in enumerate(rows):
            ttk.Label(gps, text=name).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=2)
            widget.grid(row=r, column=1, sticky="w" if widget in (self.gps_status, self.sats) else "ew", pady=2)
            ttk.Label(gps, text=unit, font=SMALL_FONT).grid(row=r, column=2, sticky="w", padx=(6, 0))

        # IMU
        imu =ttk.LabelFrame(top, text="IMU", padding=10)
        imu.pack(side="left", fill="both", expand=True, padx=(10, 0))
        for c, axis in enumerate(("X", "Y", "Z")):
            ttk.Label(imu, text=axis, anchor="e").grid(row=0, column=c + 1, sticky="e", padx=(0, 8))
        self.imu_fields = {}
        imu_rows = [
            ("Ang. velocity", "gyro", "rad/s"),
            ("Acceleration", "acc", "m/s" + chr(0xB2)),
            ("Magnetic field", "magnet", chr(0xB5) + "T"),
        ]
        for r, (name, prefix, unit) in enumerate(imu_rows, start=1):
            ttk.Label(imu, text=name).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=2)
            for c, axis in enumerate("xyz"):
                box = readout(imu, width=9)
                box.grid(row=r, column=c + 1, padx=(0, 4), pady=2)
                self.imu_fields[f"{prefix}_{axis}"] = box
            ttk.Label(imu, text=unit, font=SMALL_FONT).grid(row=r, column=4, sticky="w", padx=(4, 0))

        # link status, width=1 so long text doesn't resize the window
        links = ttk.LabelFrame(self, text="Links", padding=(10, 6))
        links.pack(fill="x", pady=(10, 0))
        self.usb_line = tk.Label(links, text="", font=LINK_FONT, bg=BG, anchor="w", width=1)
        self.usb_line.pack(fill="x")
        self.radio_line = tk.Label(links, text="", font=LINK_FONT, bg=BG, anchor="w", width=1)
        self.radio_line.pack(fill="x")
        self.rec_line = tk.Label(links, text="", font=LINK_FONT, bg=BG, anchor="w", width=1)
        self.rec_line.pack(fill="x")

        buttons =ttk.Frame(self)
        buttons.pack(fill="x", pady=(10, 0))
        self.buttons = buttons
        ttk.Button(buttons, text="End Display", command=lambda: app.end_display()).pack(side="left")
        self.start_btn = ttk.Button(buttons, text="Send START", command=self._send_start)
        self.start_btn.pack(side="left", padx=(8, 0))
        self.stop_btn = ttk.Button(buttons, text="Send STOP to device", command=self._send_stop)
        self.stop_btn.pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="Exit", command=app.shutdown).pack(side="right")

        self.note = tk.Label(self, text="", font=SMALL_FONT, bg=BG, anchor="w")
        self.note.pack(fill="x", pady=(6, 0))

        self._build_twin_panel()
        self.polls = 0

    def _build_twin_panel(self):
        # only shown in twin mode
        panel =ttk.LabelFrame(self, text="Digital twin  -  main_code running on this laptop", padding=(10, 6))
        self.twin_panel = panel

        table = ttk.Frame(panel)
        table.pack(side="left", fill="both", expand=True)
        self.layer_rows = []
        for r in range(7):
            name = tk.Label(table, text="", font=LINK_FONT, bg=BG, anchor="w", width=11)
            verdict = tk.Label(table, text="", font=("Consolas", 10, "bold"), bg=BG, anchor="w", width=5)
            detail =tk.Label(table, text="", font=LINK_FONT, bg=BG, anchor="w", width=1)
            name.grid(row=r, column=0, sticky="w")
            verdict.grid(row=r, column=1, sticky="w")
            detail.grid(row=r, column=2, sticky="ew")
            self.layer_rows.append((name, verdict, detail))
        table.columnconfigure(2, weight=1)

        faults = ttk.Frame(panel)
        faults.pack(side="right", fill="y", padx=(12, 0))
        ttk.Label(faults, text="Faults", font=("Segoe UI", 10, "bold")).pack(anchor="w")

        self.f_no_fix = tk.BooleanVar()
        ttk.Checkbutton(faults, text="GPS loses fix", variable=self.f_no_fix,
                        command=lambda: self._set_fault("gps_no_fix", self.f_no_fix.get())).pack(anchor="w")
        self.f_garble = tk.BooleanVar()
        ttk.Checkbutton(faults, text="Radio corrupts rows", variable=self.f_garble,
                        command=lambda: self._set_fault("radio_garble", self.f_garble.get())).pack(anchor="w")

        drop = ttk.Frame(faults)
        drop.pack(anchor="w", pady=(2, 4))
        ttk.Label(drop, text="Radio loss").pack(side="left")
        self.f_drop = ttk.Combobox(drop, state="readonly", width=5, values=["0%", "10%", "50%", "100%"])
        self.f_drop.pack(side="left", padx=(6, 0))
        self.f_drop.bind("<<ComboboxSelected>>",
                         lambda e: self._set_fault("radio_drop", int(self.f_drop.get().rstrip("%")) / 100))

        # one time faults
        self.f_buttons = {}
        for key, text in (("usb_unplugged", "Unplug USB"), ("imu_unplugged", "Unplug IMU"),
                          ("sd_removed", "Remove SD card")):
            btn = ttk.Button(faults, text=text, command=lambda k=key: self._one_shot_fault(k))
            btn.pack(fill="x", pady=1)
            self.f_buttons[key] = btn

    def _set_fault(self, key, value):
        if self.session is not None and self.session.twin is not None:
            self.session.twin.faults[key] = value

    def _one_shot_fault(self, key):
        session = self.session
        if session is None or session.twin is None:
            return
        session.twin.faults[key] = True
        if key == "usb_unplugged":
            session.usb.connected = False
        self.f_buttons[key].config(state="disabled")

    def _show_twin(self):
        session = self.session
        report = session.twin.report(session.usb.stats, session.radio.stats)
        colors = {"PASS": GREEN, "FAIL": RED, "LOSS": AMBER, "WAIT": DIM}
        for (name, verdict, detail), (layer, result, text) in zip(self.layer_rows, report):
            name.config(text=layer)
            verdict.config(text=result, fg=colors.get(result, TEXT))
            detail.config(text=text, fg=RED if result == "FAIL" else TEXT)

    def begin(self, session):
        self.session = session
        self.started = time.monotonic()
        self.last_row = None
        for box in [self.sats, self.lat, self.lon, self.elev, *self.imu_fields.values()]:
            box.config(text="---", fg=TEXT)
        self.gps_status.config(text="WAITING", fg=DIM)
        self.note.config(text="")
        can_send = "normal" if session.stop_link() is not None else "disabled"
        self.start_btn.config(state=can_send)
        self.stop_btn.config(state=can_send)
        self.start_sent = False
        self.sending = ""
        if session.stop_link() is not None:
            self.note.config(text="Device waits for START. Press Send START to begin logging.", fg=TEXT)

        if session.twin is not None:
            self.f_no_fix.set(False)
            self.f_garble.set(False)
            self.f_drop.set("0%")
            for btn in self.f_buttons.values():
                btn.config(state="normal")
            self.twin_panel.pack(fill="x", pady=(10, 0), before=self.buttons)
        else:
            self.twin_panel.pack_forget()
        self._poll()

    def end(self):
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None
        self.session = None

    def _poll(self):
        self.job = None
        session = self.session
        row = session.drain()
        if row is not None:
            self.last_row = row
            self._show_row(row)

        usb = session.usb.stats
        if usb.rows_ok == 0:
            waited = time.monotonic() - self.started
            # don't time out while the device is waiting for START
            waiting_for_start = session.stop_link() is not None and not self.start_sent
            if usb.state == "lost" or (waited > NO_DATA_TIMEOUT_S and not waiting_for_start):
                reason = usb.error or f"no valid data after {NO_DATA_TIMEOUT_S:.0f} s"
                self.app.end_display(
                    f"No USB stream from {session.usb_port}: {reason}.\n"
                    "Check the cable and that the device is powered and running.\n"
                    "The device waits for START, pick the radio port to send it.", RED)
                return

        self._show_status()
        self._check_stop()
        self.polls += 1
        if session.twin is not None and self.polls % 5 == 0:
            self._show_twin()
        self.job = self.after(POLL_MS, self._poll)

    def _show_row(self, row):
        self.sats.config(text=fmt(row["satellites"], "d"))
        self.lat.config(text=fmt(row["latitude"], ".6f"))
        self.lon.config(text=fmt(row["longitude"], ".6f"))
        self.elev.config(text=fmt(row["altitude_MSL_m"], ".2f"))
        for key, box in self.imu_fields.items():
            box.config(text=fmt(row[key], ".3f"))

    def _show_status(self):
        session = self.session
        usb = session.usb.stats
        usb_state = usb.status()

        if usb_state in ("stale", "lost"):
            self.gps_status.config(text="NO DATA", fg=RED)
        elif self.last_row is None:
            self.gps_status.config(text="WAITING", fg=DIM)
        elif self.last_row["GPS has fix"]:
            self.gps_status.config(text="LOCKED", fg=GREEN)
        else:
            self.gps_status.config(text="SEARCHING", fg=AMBER)

        # grey out old values when data stops
        color =DIM if usb_state in ("stale", "lost") else TEXT
        for box in [self.sats, self.lat, self.lon, self.elev, *self.imu_fields.values()]:
            box.config(fg=color)

        self.usb_line.config(text=self._link_text("USB  ", session.usb), fg=self._link_color(usb_state))

        if session.radio is None:
            self.radio_line.config(text="Radio  not used", fg=DIM)
        else:
            text = self._link_text("Radio", session.radio)
            m = session.matcher
            pct = m.match_percent()
            if pct is not None:
                text += f"   match {pct:5.1f}%  (differ {m.differ}, missing {m.radio_missing})"
            self.radio_line.config(text=text, fg=self._link_color(session.radio.stats.status()))

        if session.recorder is not None:
            self.rec_line.config(text=f"Rec    {short_path(session.recorder.path)}  ({session.recorder.rows} rows)", fg=TEXT)
        else:
            self.rec_line.config(text="Rec    off", fg=DIM)

    @staticmethod
    def _link_text(label, link):
        s = link.stats
        state = s.status()
        if state == "lost":
            return f"{label}  LOST  {s.error}"
        age = s.age()
        age_text = "-" if age is None else f"{age:4.1f} s ago"
        return f"{label}  {state:<9}  {s.rate_hz:4.1f} Hz   ok {s.rows_ok:<6} bad {s.rows_bad:<4} last {age_text}"

    @staticmethod
    def _link_color(state):
        return {"receiving": GREEN, "waiting": DIM, "stale": AMBER, "lost": RED}.get(state, TEXT)

    def _send_stop(self):
        link = self.session.stop_link()
        if link is None:
            self.note.config(text="No open bluetooth port to send STOP on.", fg=RED)
            return
        port = getattr(link, "port", "radio")
        ok = messagebox.askyesno(
            "Send STOP",
            f"Send the STOP command on {port}?\n\n"
            "The device will close its SD card file and stop sending data.",
            parent=self)
        if not ok:
            return
        self.session.send_stop()
        self.sending = "STOP"
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="disabled")
        self.note.config(text=f"Sending STOP on {port}...", fg=TEXT)

    def _send_start(self):
        link = self.session.stop_link()
        if link is None:
            self.note.config(text="No open bluetooth port to send START on.", fg=RED)
            return
        port = getattr(link, "port", "radio")
        self.session.send_stop(START_BYTE)
        self.sending = "START"
        self.start_sent = True
        self.started = time.monotonic()   # restart the no data timer
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="disabled")
        self.note.config(text=f"Sending START on {port}...", fg=TEXT)

    def _check_stop(self):
        session = self.session
        if session.stop_result in (None, "sending"):
            return
        if session.stop_result == "ok" and self.sending == "START":
            self.note.config(text="START sent. The device should open data.csv and start sending.", fg=TEXT)
        elif session.stop_result == "ok":
            self.note.config(text="STOP sent. The device should close data.csv and stop sending (NO DATA is expected).", fg=TEXT)
        else:
            self.note.config(text=f"Could not send {self.sending}: {session.stop_result}", fg=RED)
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="normal")
        session.stop_result = None


class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("ECEN 4013 Localization Device")
        self.configure(bg=BG)
        self.minsize(900, 400)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, font=LABEL_FONT)
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("TButton", padding=(10, 4))

        self.session = None
        self.menu_screen = MenuScreen(self)
        self.display_screen = DisplayScreen(self)

        self.protocol("WM_DELETE_WINDOW", self.shutdown)
        self.bind_all("<Control-q>", lambda event: self.shutdown())
        self._show(self.menu_screen)

    def _show(self, screen):
        for s in (self.menu_screen, self.display_screen):
            s.pack_forget()
        screen.pack(fill="both", expand=True, padx=14, pady=12)

    def start_display(self, simulated, usb_port, radio_port, record):
        session = Session(simulated, usb_port, radio_port, record)
        try:
            session.start()
        except Exception as err:
            session.stop()
            self.menu_screen.set_message(f"Could not open {usb_port}: {explain_error(err)}", RED)
            return
        self.session = session
        self.display_screen.begin(session)
        self._show(self.display_screen)

    def end_display(self, message="", color=TEXT):
        self.display_screen.end()
        if self.session is not None:
            recorder = self.session.recorder
            self.session.stop()
            self.session = None
            if recorder is not None and not message:
                message = f"Saved {recorder.rows} rows to {short_path(recorder.path)}"
        self.menu_screen.set_message(message, color)
        self.menu_screen.refresh_ports()
        self._show(self.menu_screen)

    def shutdown(self):
        # Exit button, window X, Ctrl+Q
        self.display_screen.end()
        if self.session is not None:
            self.session.stop()
            self.session = None
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
