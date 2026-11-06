
# this is the main file

# in Circuit Python, code.py is the main file that executes automatically

# "CircuitPython looks for code.py and executes the code within the file automatically when the board starts up or resets"
    # link for info : https://learn.adafruit.com/welcome-to-circuitpython?view=all

# this file will be the outermost layer of code
# call GUI here and initilaize MCU file




# here is quick program to start testing while waiting for GUI build 

from MCU import MCU
mcu = MCU()
print("MCU started")
mcu.run()
print("MCU stopped")

# to STOP data transmison --> IMPORTNAT ---> MUST STOP DATA TRANSMISION before shutting program down to avoid sd card corruption 
# STOP via laptop to radio bluetooth 