
# this is main file, MCU runs all other parts

# citations:
    # [1] https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-i2c-usage


# =======================================================================================================

# pin def of micro controller 
import board
# I2C comm
import busio
# timing module 
import time

from GPS import setup_comm_gps, update_gps
from IMU import setup_comm_imu, update_imu
from Radio import setup_comm_radio

# citation [1]
# initilize I2C communication to microcontroller, SELECTS THE PINS
# i2c object is the communication lines
i2c = busio.I2C(board.SCL, board.SDA) # verify these are the pins we connect to on the microcontroller
# if we end up using built-in port (STEMMA QT connector on microcontroller):
# i2c = board.STEMMA_I2C()

# PASS the i2c object into GPS.py, IMU.py
# so they share same object 
gps = setup_comm_gps(i2c)
imu = setup_comm_imu(i2c)

# pass uart object to radio 
# TODO: define UART object 
radio = setup_comm_radio(UART) # TODO: radio setup with uart

# TODO: finish file