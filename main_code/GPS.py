
# this file will use I2C for the GPS to communicate to the microcontroller 

# GPS has LED that blinks when has satellite fix
# LED off otherwise
# GPS updates about ~ 1 Hz rate (datasheet [3]), up to 10 Hz update rate (datahseet [2] pg 3)

# another LED that is green when device powered

# LED info: https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/pinouts + check datasheets


# citations:
    # [1] https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-i2c-usage


# datasheet: [2] https://cdn-learn.adafruit.com/downloads/pdf/adafruit-mini-gps-pa1010d-module.pdf
# datasheet: [3] https://cdn-learn.adafruit.com/assets/assets/000/084/295/original/CD_PA1010D_Datasheet_v.03.pdf?1573833002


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