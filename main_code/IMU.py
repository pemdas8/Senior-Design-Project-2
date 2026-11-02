
# this file is for the IMU and it communicates over I2C to the MCU

# citations:
    # [1] https://learn.adafruit.com/adafruit-tdk-invensense-icm-20948-9-dof-imu/python-circuitpython

# =======================================================================================================

# IMU specific module
from firmware.adafruit_imu import adafruit_icm20x # TODO: see if i need to import anything else

def setup_comm_imu(i2c):
    """
    takes i2c object from MCU
    and returns imu object 
    """

    # citation [1]
    X = 0 # NEED TO VERIFY THIS!!! TODO: Do not know defualt address, need to look it up 
    # imu object is the imu driver using the I2C communication lines 
    imu = adafruit_icm20x.ICM20948(i2c, address=X)
    return imu

def update_imu():
    """
    pass
    """
# TODO: finish function and file 