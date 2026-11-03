
# this file is for the IMU and it communicates over I2C to the MCU

# citations:
    # [1] https://learn.adafruit.com/adafruit-tdk-invensense-icm-20948-9-dof-imu/python-circuitpython


# datasheet: [2] https://www.mouser.com/datasheet/2/737/adafruit_tdk_invensense_icm_20948_9_dof_imu-1900825.pdf
# datasheet: [3] https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000189-icm-20948-v1.5.pdf


# =======================================================================================================

# IMU specific module
from firmware.adafruit_imu import adafruit_icm20x

def setup_comm_imu(i2c):
    """
    takes i2c object from MCU
    and returns imu object 
    """

    X = 0x69 # from datasheet [2], pg 8
    # citation [1]
    # imu object is the imu driver using the I2C communication lines 
    imu = adafruit_icm20x.ICM20948(i2c, address=X) # IMU module (adafruit_icm20x) wakes the device
    return imu

def update_imu(imu):
    """
    for MCU to get the imu data
    """

    # citation [1]
    acc_X, acc_Y, acc_Z = imu.acceleration # m/s^2
    # adafruit_icm20x library module says gyro returns in rad/sec and that
    # values returned are: Tuple[float, float, float]
    rad_per_sec_X, rad_per_sec_Y, rad_per_sec_Z = imu.gyro # radians/sec
    magnetic_X, magnetic_Y, magnetic_Z = imu.magnetic # uT 

    return acc_X, acc_Y, acc_Z, rad_per_sec_X, rad_per_sec_Y, rad_per_sec_Z, magnetic_X, magnetic_Y, magnetic_Z

    # unpacked items are jsut float type 
    