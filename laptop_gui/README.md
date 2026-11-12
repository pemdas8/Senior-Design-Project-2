
# Laptop GUI

runs on the laptop, do NOT copy this folder to the feather

## setup

    py -m pip install -r laptop_gui\requirements.txt

## run

    py laptop_gui\app.py

- Device: pick the feather USB port. radio port is optional, pair the HC-05 in windows bluetooth settings first (PIN 1234) and pick its Outgoing COM port
- HC-05 LED: fast blink = not connected, double blink = connected, slow blink = AT mode (no data, power up with EN/KEY low)
- Digital twin: no hardware, runs main_code on the laptop with fake sensors / SD / USB / radio
- logs save to laptop_gui\logs
- if a port says busy, close Mu / Thonny / serial monitor

## twin

checks each layer: L1 sensors, L2 MCU, L3 SD / USB / radio, L4 GUI

faults: GPS loses fix, radio corrupts rows, radio loss %, unplug USB, unplug IMU, remove SD card

## tests

    py -m pytest laptop_gui\tests -q

run these after changing main_code

## files

- app.py - GUI
- schema.py - csv columns, must match MCU.format_data()
- links.py - USB / radio serial ports
- health.py - link counters, USB vs radio matching
- recorder.py - saves csv log
- twin/run_twin.py - digital twin
- twin/fake_hw.py - fake board, busio, sdcardio, storage
- twin/fake_sensors.py - fake GPS and IMU
