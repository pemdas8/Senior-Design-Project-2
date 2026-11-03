
# this file will use I2C for the GPS to communicate to the microcontroller 

# GPS starts in full power mode (datasheet [3], pg 7, 1.9.1)
# once satellite lcoked/aquired, enters lower pwoer mode (tracking mode)

# GPS has LED that blinks when has satellite fix
# LED off otherwise
# GPS updates about ~ 1 Hz rate (datasheet [3]), up to 10 Hz update rate (datahseet [2] pg 3)

# GPS datasheet [3] pg 14 has the GPS specs, pg 17 for data and units it measures

# another LED that is green when device powered

# LED info: https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/pinouts + check datasheets


# citations:
    # [1] https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-i2c-usage

# extra info:
    # https://docs.circuitpython.org/projects/gps/en/latest/api.html
    # https://github.com/adafruit/Adafruit_CircuitPython_GPS/blob/main/docs/details.rst


# datasheet: [2] https://cdn-learn.adafruit.com/downloads/pdf/adafruit-mini-gps-pa1010d-module.pdf
# datasheet: [3] https://cdn-learn.adafruit.com/assets/assets/000/084/295/original/CD_PA1010D_Datasheet_v.03.pdf


# =======================================================================================================

# GPS specific module
from firmware.adafruit_gps import adafruit_gps

def setup_comm_gps(i2c):
    """
    takes i2c from MCU.py
    gives back gps object to MCU
    """

    # citation [1]
    # this uses the GPS specific module, initilize the GPS 
    X = 0x10 # Defualt address is 0x10 according to links above
    # gps object is the gps driver using the I2C communication lines 
    gps = adafruit_gps.GPS_GtopI2C(i2c, address=X, debug=False) 
    return gps

def update_gps(gps):
    """
    for MCU to get gps data
    """

    # this reads latest gps data
    gps.update()
    # the has_fix is attribute of device, tells you if there is valid satellite connection and data 
    if gps.has_fix:
        # units: satellites [number], latitude and longitude [degrees], altitude_m [meters]
        return True, gps.satellites, gps.latitude, gps.longitude, gps.altitude_m # datasheet [2] pg 26-28 ish
    else:
        return False, None, None, None, None 

    # data types are in order: bool, int, float, float, float
    