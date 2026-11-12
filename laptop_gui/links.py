
# USB / radio links, each one reads in its own thread and puts (name, row) on a queue
# only the main thread touches tkinter

import queue
import threading

import serial
import serial.tools.list_ports

from health import LinkStats
from schema import parse_line


ADAFRUIT_VID = 0x239A   # feather usb vendor id


def list_ports():
    """
    returns list of (device, description, kind), kind = "feather", "bluetooth" or ""
    """
    ports = []
    for p in sorted(serial.tools.list_ports.comports()):
        if p.vid == ADAFRUIT_VID:
            kind = "feather"
        elif "bluetooth" in (p.description or "").lower():
            kind = "bluetooth"
        else:
            kind = ""
        ports.append((p.device, p.description, kind))
    return ports


def explain_error(err):
    text = str(err)
    if "FileNotFoundError" in text or "could not find" in text.lower():
        return "port not found (unplugged, or the COM number changed - press Refresh)"
    if "PermissionError" in text or "Access is denied" in text:
        return "port is busy - close Mu, Thonny, or any serial monitor using it"
    if "ClearCommError" in text or "device does not recognize" in text.lower():
        return "device disconnected"
    if "Write timeout" in text:
        return ("write timed out - use the HC-05 Outgoing COM port, and check the HC-05 is connected "
                "(LED double blinks every ~2 s, not fast blinking)")
    return text


class Link:

    def __init__(self, name, out_queue):
        self.name = name
        self.out_queue = out_queue
        self.stats = LinkStats()
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._open()
        self.stats.state = "open"
        self._thread = threading.Thread(target=self._run, name=f"{self.name} reader", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        try:
            self._cancel()
        except Exception:
            pass
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        try:
            self._close()
        except Exception:
            pass
        if self.stats.state == "open":
            self.stats.state = "closed"

    def _run(self):
        while not self._stop.is_set():
            try:
                line = self._read_line()
            except Exception as err:
                # cable pulled
                if not self._stop.is_set():
                    self.stats.state = "lost"
                    self.stats.error = explain_error(err)
                return
            if line is None:
                continue
            row, reason = parse_line(line)
            if row is not None:
                self.stats.good_row()
                self.out_queue.put((self.name, row))
            elif reason not in ("blank", "header", "text"):
                self.stats.bad_row(reason)


class SerialLink(Link):
    """
    feather USB or HC-05 bluetooth COM port
    """

    def __init__(self, name, out_queue, port, baud=9600):
        super().__init__(name, out_queue)
        self.port = port
        self.baud = baud
        self._serial = None
        self._buffer = b""
        self._lines = []

    def _open(self):
        # no write_timeout = write() can block forever on a bluetooth port
        self._serial = serial.Serial(self.port, self.baud, timeout=0.2, write_timeout=1.0)

    def _cancel(self):
        # unblock any read / write still waiting (windows only)
        if self._serial is not None and hasattr(self._serial, "cancel_write"):
            self._serial.cancel_read()
            self._serial.cancel_write()

    def _close(self):
        if self._serial is not None:
            self._serial.close()

    def _read_line(self):
        # readline() can return half a line on timeout, so split lines here
        while not self._lines:
            chunk = self._serial.read(self._serial.in_waiting or 1)
            if not chunk:
                return None
            self._buffer += chunk
            *done, self._buffer = self._buffer.split(b"\n")
            self._lines.extend(done)
        return self._lines.pop(0).decode("utf-8", errors="replace")

    def write(self, data):
        self._serial.write(data)


class LoopLink(Link):
    """
    in memory link for the twin
    """

    def __init__(self, name, out_queue, on_write=None):
        super().__init__(name, out_queue)
        self.on_write = on_write
        self._incoming = queue.Queue()
        self.connected = True

    def _open(self):
        pass

    def _cancel(self):
        pass

    def _close(self):
        pass

    def _read_line(self):
        if not self.connected:
            raise OSError("simulated link disconnected")
        try:
            return self._incoming.get(timeout=0.2)
        except queue.Empty:
            return None

    def feed(self, line):
        self._incoming.put(line)

    def write(self, data):
        if self.on_write is not None:
            self.on_write(data)
