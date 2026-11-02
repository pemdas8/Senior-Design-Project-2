
# download CircuitPython 10.3.1 for the feather
# it needs to be loaded onto the feather an afterwards, you can run python on the feather

# https://circuitpython.org/board/adafruit_feather_rp2040_adalogger/

# https://learn.adafruit.com/adafruit-feather-rp2040-adalogger/install-circuitpython

# 1st link is to download and has list all modules it includes, 2nd is instructions how to load onto feather and also has reset/reboot option if needed

    # features of the CircuitPython:

        # feather can now run python code
        # comes with libraries to make coding easier:

            # feather board/pin definitions
                # board module
                # lets you define board and pin names
                # https://docs.circuitpython.org/en/10.3.1/shared-bindings/board/

            # USB interface module
                # "The usb_cdc module allows access to USB CDC (serial) communications."
                # https://docs.circuitpython.org/en/10.3.1/shared-bindings/usb_cdc/

            # The CIRCUITPY Drive
                # "When CircuitPython finishes installing, or you plug a CircuitPython board into your computer with CircuitPython already installed,
                # the board shows up on your computer as a USB drive called CIRCUITPY."
                # https://learn.adafruit.com/adafruit-feather-rp2040-adalogger/the-circuitpy-drive

            # I2C, UART, SPI interface
                # busio module
                # communication module 
                # https://docs.circuitpython.org/en/10.3.1/shared-bindings/busio/

                # UART ex:
                    # https://learn.adafruit.com/circuitpython-essentials/circuitpython-uart-serial

            # SD card interface
                # example from link uses modules: sdcardio, board, storage, os, all included in the download
                # "sdcardio – Interface to an SD card via the SPI bus"
                # https://docs.circuitpython.org/en/latest/shared-bindings/sdcardio/

            # Timing control
                # "time – time and timing related functions"
                # https://docs.circuitpython.org/en/latest/shared-bindings/time/

            # LED programming
                # digitalio
                    # examples here: 
                    # https://docs.circuitpython.org/en/latest/shared-bindings/digitalio/
                    # https://learn.adafruit.com/adafruit-feather-rp2040-adalogger/blink 

                # neopixel 
                    # (need seperate download at -- https://docs.circuitpython.org/projects/neopixel/en/latest/)
                    # example:
                    # https://learn.adafruit.com/adafruit-feather-rp2040-adalogger/neopixel



# =============================================================================================================================


# seperate downlaods needed: 

    # GPS 
        # Info:
            # https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-setup
            # https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-i2c-usage 

        # download:
            # https://github.com/adafruit/Adafruit_CircuitPython_GPS


    # IMU
        # Info:
            # https://learn.adafruit.com/adafruit-tdk-invensense-icm-20948-9-dof-imu/python-circuitpython
        
        Download:
            # https://github.com/adafruit/Adafruit_CircuitPython_ICM20X

            # Dependencies (must go download): 
                # https://github.com/adafruit/Adafruit_CircuitPython_Register



# ==============================================================================================================================


# lots fo examples and documentation to check out

# https://github.com/adafruit/Adafruit_Learning_System_Guides/tree/main/CircuitPython_Templates

