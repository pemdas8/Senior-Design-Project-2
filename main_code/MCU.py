
# this is main file, MCU runs all other parts

# citations:
    # [1] https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-i2c-usage

# radio datasheet [2]: https://www.rajguruelectronics.com/Product/707/HC-06%20core%20bluetooth%20module.pdf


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

# citation [1]
# pass uart object to radio
X = 9600 # bps (bits per sec) radio's default baudrate based on datasheet [2]
Y = 0 # TODO: need to figure out what timeout is 
tx_MCU = board.TX
rx_MCU = board.RX
uart = busio.UART(tx_MCU, rx_MCU, baudrate=X, timeout=Y)
radio = setup_comm_radio(uart, tx_MCU, rx_MCU) # TODO: radio setup with uart

# TODO: finish file: 

# TODP: I2C: need to set up logic for GPS/IMU take turns talking

# TODO: IMU: need to figure out the update rate for all 3 and how to set, 
# AND --> need to figure out how to START IMU measurements, I think it starts in "sleep"?

# vs GPS auto starts taking measurements as soon as it's powered???
# GPS datasheet [3] from the GPS.py file, go to pg 7 to see the power modes and how to force continuous data tracking
# pg 14 has the GPS specs, pg 17 for data and units it measures

# TODO: UART: need to finish this

# TODO: need all data to format to csv/table and send to laptop via: USB-C, microSD, radio 