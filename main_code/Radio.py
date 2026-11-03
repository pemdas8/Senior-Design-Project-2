
# this file will use UART for the microcontroller to communcate to the radio
# HC06 slave only device, so canot start its own connection, can only wait and listen
# so MCU TX will transmit data to radio
# radio RX will recieve this data
# radio TX will transmit back to MCU
# MCU RX will recieve radio's feedback
# radio sends data over bluetooth to laptop internally

# bluetooth latency low -- antenna at ~2.4GHz (2.4GHz digital wireless transceiver)
# 1-3 Mbps data transmission over bluetooth / transmitts a 32 byte message in 256 - 85 micro seconds

# since this is a transiever chip, i want to try to have radio recieve data over bluetooth, from laptop, to "start, "stop", "reset"


# citations:
    # [1] https://docs.circuitpython.org/en/latest/shared-bindings/busio/#busio.UART

    # extra info 
        # [2] https://learn.adafruit.com/circuitpython-essentials/circuitpython-uart-serial
        # [3] https://www.cytron.io/tutorial/bluetooth-hc-05-master-slave-configuration-using-circuitpython


# datasheet [4]: https://www.mouser.com/datasheet/2/758/hc06-1142930.pdf


# =======================================================================================================

import board
import busio

def setup_comm_radio(uart):
    """
    takes uart object from MCU
    and returns radio object 
    """

    radio = uart
    return radio

def send_radio(radio, message):
    """
    MCU is sending data to radio
    """

    radio.write(message) # this lets MCU write to the bus [1]
    # write bytes, returns number bytes written 
    return None

def read_radio(radio):
    """
    MCU read the radio's response 
    """

    # will read everything that arrives until uart connection times out
    return radio.read() # this lets MCU read radio response [1]
    # message must be in bytes!
    # since timeout is set to zero, MCU does not wait to read info here
    # TODO: make sure the start, stop, reset messages will still be recognized by MCU even if broken across
    # several transmissions 
    # maybe try start = 1, stop = 2, reset = 3 ?
    