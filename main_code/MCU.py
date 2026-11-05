
# this is MCU file, MCU runs all other parts

# citations:
    # [1.1] https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-i2c-usage
    # [1.2] https://learn.adafruit.com/adafruit-mini-gps-pa1010d-module/circuitpython-python-uart-usage

    # SD card info/citations 
        # [1.3] https://learn.adafruit.com/microsd-optimization-circuitpython/sd-drivers
        # [1.4] https://learn.adafruit.com/adafruit-feather-rp2040-adalogger/pinouts
        # [1.5] https://learn.adafruit.com/adafruit-microsd-spi-sdio/using-sdcardio 
        # [1.6] https://docs.circuitpython.org/en/10.3.1/shared-bindings/sdcardio/index.html


# radio datasheet [2]: https://www.rajguruelectronics.com/Product/707/HC-06%20core%20bluetooth%20module.pdf


    # other info/citations:
        # [3] https://docs.circuitpython.org/en/latest/shared-bindings/time/
        # [4] https://docs.circuitpython.org/en/latest/docs/library/io.html 


# =======================================================================================================

# pin def of micro controller 
import board
# I2C comm
import busio
# SPI interface for the microSD card [1.3]
import sdcardio
# manage and mount filesystems in CircuitPython
import storage
# timer and time stamp functions 
import time

from GPS import setup_comm_gps, update_gps
from IMU import setup_comm_imu, update_imu
from Radio import setup_comm_radio, send_radio, read_radio

class MCU:
    """
    Microcontroller class to run modules 
    """

    def __init__(self, baud_rate=9600, timeout_uart=0, imu_sample_rate=0.025, gps_sample_rate=0.05, output_rate=0.5):
        """
        initilize
        """
        # citation [1.1]
        # initilize I2C communication to microcontroller, SELECTS THE PINS
        # i2c object is the communication lines
        self.i2c = busio.I2C(board.SCL, board.SDA)
        # if we end up using built-in port (STEMMA QT connector on microcontroller):
        # i2c = board.STEMMA_I2C()

        # PASS the i2c object into GPS.py, IMU.py
        # so they share same object 
        self.gps = setup_comm_gps(self.i2c)
        self.imu = setup_comm_imu(self.i2c)

        # citation [1.2]
        # pass uart object to radio
        self.baud_rate = baud_rate # 9600 bps (bits per sec) radio's default baudrate based on datasheet [2]
        self.timeout_uart = timeout_uart # 0 [seconds]
        tx_MCU = board.TX
        rx_MCU = board.RX
        uart = busio.UART(tx_MCU, rx_MCU, baudrate=self.baud_rate, timeout=self.timeout_uart)
        self.radio = setup_comm_radio(uart)


        # IMPORTANT --> radio only takes bytes
            # IMU --> returns 9 float type objects
            # GPS -> returns bool, int, float, float, float


        # define GPS and IMU polling times and how often to transmit all data 

        self.imu_sample_rate = imu_sample_rate # 0.025 [sec], 40 Hz sampling rate
        self.gps_sample_rate = gps_sample_rate # 0.05 [sec], 20 Hz sampling rate
        self.output_rate = output_rate # 0.5 [sec], output all data every 0.5 seconds, 2 Hz output rate 

        # initialize the micro SD card:
        self.sd_spi = busio.SPI(board.SD_CLK, board.SD_MOSI, board.SD_MISO) # citation [1.4]
        # might have to chnaeg CLK --> SCK
        self.cs = board.SD_CS # chip select pin 

        self.sd_card = sdcardio.SDCard(self.sd_spi, self.cs) # citation [1.5]
        self.vfs = storage.VfsFat(self.sd_card) # FAT filesystem interface to access micro SD card files (SD card formatted FAT32)
        storage.mount(self.vfs, "/sd") # directory of filesystem --> /sd

        self.sd_file = None # file not open yet
        self.start_time = None # not started yet 
        self.time_stamp = None # not started yet
        # each time stamp = time.monotonic - start_time

        self.radio_command = None # no initial radio command 
        self.stop_command = b'\x02' # binary 10 = 2 = stop command = 00000010 raw byte

        self.imu_data = None # no data yet 
        self.gps_data = None # no data yet 
        self.output_data = None # no data yet 

        self.imu_timer = None
        self.gps_timer = None # not started yet
        self.output_timer = None


    def run(self):
        """
        MCU runs main loop, aquires data, formats, commands data transmission
        start with opening microSD card file
        """

        self.start_time = time.monotonic() # [sec] starts timer, info [3]

        self.sd_file = open("/sd/data.csv", "w") # will overwritte each time 

        self.imu_timer = time.monotonic() # [sec] starts timer
        self.gps_timer = time.monotonic() # [sec] starts timer
        self.output_timer = time.monotonic() # sec, timer for when to output 

        while self.radio_command != self.stop_command:

            self.handle_commands()

            if time.monotonic() - self.imu_timer >= self.imu_sample_rate:
                self.imu_data = update_imu(self.imu)
                self.imu_timer = time.monotonic() # resets timer

            if time.monotonic() - self.gps_timer >= self.gps_sample_rate:
                self.gps_data = update_gps(self.gps)
                self.gps_timer = time.monotonic() # reset timer

            # time.monotonic() is running timer, if called like x = time.monotoic(), returns float of time snap shot

            if time.monotonic() - self.output_timer >= self.output_rate:
                self.output_data = self.format_data()

                self.output_timer = time.monotonic() # reset timer


    def handle_commands(self):
        """
        MCU reads radio commands START, STOP, RESET and responds
        
        ---> for now only implement stop command 
        """

        self.radio_command = read_radio(self.radio)
        
        # make sure the start, stop, reset messages will still be 
        # recognized by MCU even if broken across several transmissions 

        # stop = binary 10 = 2
        if self.radio_command == self.stop_command:
            time.sleep(0.15) # 0.15 s delay
            self.close_sd() # call function to flush/close SD card files


    def format_data(self):
        """
        Format GPS and IMU measurements and convert to right data type
        (i.e. - radio needs bytes only)
        before data transmission 
        """
        pass

    def send_output_data(self):
        """
        Send data to USB, SD, and radio
        """
        pass

    def close_sd(self):
        """
        Flush and close SD file safely
        """

        self.sd_file.flush()
        time.sleep(0.15) # 0.15 s delay
        self.sd_file.close() 
        time.sleep(0.15) # 0.15 s delay







# TODO: create main loop using time.monotonic()
# TODO: read incoming radio commands (START, STOP, RESET)
# TODO: implement safe SD card closing (flush/close file)
# TODO: format GPS and IMU data into CSV
# TODO: need all data to format to csv/table and transmit data via: USB-C, microSD, radio
# TODO: continuously output data via USB-C, microSD, and radio
