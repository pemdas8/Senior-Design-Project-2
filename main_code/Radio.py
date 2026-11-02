
# this file will use UART for the microcontroller to communcate to the radio
# so MCU TX will transmit data to radio
# radio RX will recieve this data
# radio TX will transmit back to MCU
# MCU RX will recieve radio's feedback
# radio sends data over bluetooth to laptop internally

# =======================================================================================================

import board
import busio

def setup_comm_radio(uart):
    """
    takes uart object from MCU
    and returns radio object 
    """

    # TODO: finish here 
    return None