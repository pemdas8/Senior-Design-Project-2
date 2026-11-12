
# STOP must never block the GUI thread

import threading
import time

import serial

from app import Session


def make_session():
    session = Session(True, None, None, False)
    session.radio.stats.state = "open"
    return session


def test_stuck_write_does_not_block():
    session = make_session()
    hold = threading.Event()
    session.radio.write = lambda data: hold.wait()   # bluetooth write that never finishes
    start = time.monotonic()
    session.send_stop()
    assert time.monotonic() - start < 0.1
    assert session.stop_result == "sending"
    hold.set()
    time.sleep(0.1)
    assert session.stop_result == "ok"


def test_write_timeout_gives_message():
    session = make_session()

    def timeout(data):
        raise serial.SerialTimeoutException("Write timeout")

    session.radio.write = timeout
    session.send_stop()
    time.sleep(0.1)
    assert "Outgoing" in session.stop_result


def test_stop_goes_to_radio():
    session = make_session()
    sent = []
    session.radio.write = sent.append
    session.send_stop()
    time.sleep(0.1)
    assert sent == [b"\x02"]


def test_no_stop_link_without_radio_or_bluetooth():
    session = Session(False, "COM99", None, False)
    assert session.stop_link() is None
