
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
        # [5] https://www.geeksforgeeks.org/python/python-convert-string-to-bytes/ 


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

    def __init__(self, baud_rate=9600, timeout_uart=0, imu_sample_rate=0.025, gps_sample_rate=0.05, output_rate=0.5, date=None):
        """
        initilize MCU class
        """

        self.date = date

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

        # define GPS and IMU polling times and how often to transmit all data 

        self.imu_sample_rate = imu_sample_rate # 0.025 [sec], 40 Hz sampling rate
        self.gps_sample_rate = gps_sample_rate # 0.05 [sec], 20 Hz sampling rate
        self.output_rate = output_rate # 0.5 [sec], output all data every 0.5 seconds, 2 Hz output rate 

    # commented out because the feather AUTO initializes the SD card and AUTO mounts
        # # initialize the micro SD card:
        # self.sd_spi = busio.SPI(board.SD_CLK, board.SD_MOSI, board.SD_MISO) # citation [1.4]
        # # might have to chnaeg CLK --> SCK
        # self.cs = board.SD_CS # chip select pin 

        # self.sd_card = sdcardio.SDCard(self.sd_spi, self.cs) # citation [1.5]
        # self.vfs = storage.VfsFat(self.sd_card) # FAT filesystem interface to access micro SD card files (SD card formatted FAT32)
        # storage.mount(self.vfs, "/sd") # directory of filesystem --> /sd

        self.sd_file = None # file not open yet
        self.start_time = None # not started yet 
        self.time_stamp = None # not started yet
        # each time stamp = time.monotonic - start_time

        self.radio_command = None # no initial radio command 
        self.stop_command = b'\x02' # binary 10 = 2 = stop command = 00000010 raw byte
        self.start_command = b'\x01' # binary 01 = 1 = start command

        self.imu_data = None # no data yet 
        self.gps_data = None # no data yet 
        self.output_data_str = None # no data yet 
        self.output_data_bytes = None

        self.imu_timer = None
        self.gps_timer = None # not started yet
        self.output_timer = None

        self.row_of_data_dict = {"date":None, "time elapsed":None, "GPS has fix":None, "satellites":None, "longitude":None, "latitude":None, "altitude_MSL_m":None,
                        "acc_x": None, "acc_y": None, "acc_z": None, "gyro_x": None, "gyro_y": None, "gyro_z": None, "magnet_x": None, "magnet_y": None, "magnet_z": None}

        self.header = ("date,time elapsed (seconds),GPS has fix (boolean),satellites (count),"
                        "longitude (degrees),latitude (degrees),altitude (meters: MSL),"
                        "acc_x (m/s^2),acc_y (m/s^2),acc_z (m/s^2),"
                        "gyro_x (rad/s),gyro_y (rad/s),gyro_z (rad/s),"
                        "magnet_x (uT),magnet_y (uT),magnet_z (uT)\n"
                        )


    def run(self):
        """
        MCU runs main loop, aquires data, formats, commands data transmission
        start with opening microSD card file
        """

        while True:

            self.handle_commands() # checks if radio sent START signal

            if self.radio_command == self.start_command: # if radio sent START, enter main loop

                self.imu_timer = time.monotonic() # [sec] starts timer
                self.gps_timer = time.monotonic() # [sec] starts timer
                self.output_timer = time.monotonic() # sec, timer for when to output 

                self.start_time = time.monotonic() # [sec] starts timer, info [3]

                self.sd_file = open("/sd/data.csv", "w") # will overwritte each time you open the file
                # header for the csv file in micro SD card
                # self.sd_file.write("date,time elapsed,GPS has fix,satellites,longitude,latitude,altitude_MSL_m,acc_x,acc_y,acc_z,gyro_x,gyro_y,gyro_z,magnet_x,magnet_y,magnet_z\n")
                # formatted now to have units
                # CSV files: the ',' is whta seperate the cols   
                
                # one time write header to all 3 channels
                self.sd_file.write(self.header)
                print(self.header)
                send_radio(self.radio, self.header.encode("utf-8")) 

                while self.radio_command != self.stop_command: # exit if radio sends STOP

                    if time.monotonic() - self.imu_timer >= self.imu_sample_rate:
                        self.imu_data = update_imu(self.imu)
                        self.imu_timer = time.monotonic() # resets timer

                    if time.monotonic() - self.gps_timer >= self.gps_sample_rate:
                        self.gps_data = update_gps(self.gps)
                        self.gps_timer = time.monotonic() # reset timer

                    # time.monotonic() is running timer, if called like x = time.monotoic(), returns float of time snap shot

                    if time.monotonic() - self.output_timer >= self.output_rate:
                        if self.gps_data is not None:
                            if self.imu_data is not None:
                                self.format_data()
                                self.send_output_data()
                        self.output_timer = time.monotonic() # reset timer

                    self.handle_commands() # checks if radio sent STOP signal 


    def handle_commands(self):
        """
        MCU reads radio commands START, STOP, RESET and responds
        
        ---> for now only implement STOP and START command 
        """

        self.radio_command = read_radio(self.radio)
        
        # make sure the start, stop, reset messages will still be 
        # recognized by MCU even if broken across several transmissions 

        # stop = binary 10 = 2
        # start = binary 01 = 1
        if self.radio_command == self.stop_command:
            time.sleep(0.15) # 0.15 s delay
            self.close_sd() # call function to flush/close SD card files


    def format_data(self):
        """
        Format GPS and IMU measurements and convert to right data type
        (i.e. - radio needs bytes only)
        before data transmission 
        """

        # self.row_of_data_dict = {"date":None, "time elapsed":None, "GPS has fix":None, "satellites":None, "longitude":None, "latitude":None, "altitude_MSL_m":None,
                        # "acc_x": None, "acc_y": None, "acc_z": None, "gyro_x": None, "gyro_y": None, "gyro_z": None, "magnet_x": None, "magnet_y": None, "magnet_z": None}

        # IMPORTANT --> radio only takes bytes
            # IMU --> returns 9 float type objects
            # GPS -> returns bool, int, float, float, float

        self.row_of_data_dict["date"] = self.date # None type or string type
        self.row_of_data_dict["time elapsed"] = time.monotonic() - self.start_time # float type [sec]

        self.row_of_data_dict["GPS has fix"] = self.gps_data[0] # bool type
        self.row_of_data_dict["satellites"] = self.gps_data[1] # int type
        self.row_of_data_dict["longitude"] = self.gps_data[2] # float [degrees]
        self.row_of_data_dict["latitude"] = self.gps_data[3] # float [degrees]
        self.row_of_data_dict["altitude_MSL_m"] = self.gps_data[4] # float [meters]

        self.row_of_data_dict["acc_x"] = self.imu_data[0] # float [m/s^2]
        self.row_of_data_dict["acc_y"] = self.imu_data[1] # float
        self.row_of_data_dict["acc_z"] = self.imu_data[2] # float

        self.row_of_data_dict["gyro_x"] = self.imu_data[3] # float [rad/s]
        self.row_of_data_dict["gyro_y"] = self.imu_data[4] # float
        self.row_of_data_dict["gyro_z"] = self.imu_data[5] # float

        self.row_of_data_dict["magnet_x"] = self.imu_data[6] # float [micro Tesla]
        self.row_of_data_dict["magnet_y"] = self.imu_data[7] # float
        self.row_of_data_dict["magnet_z"] = self.imu_data[8] # float

        self.output_data_str = (
                        f"{self.row_of_data_dict['date']},{self.row_of_data_dict['time elapsed']},{self.row_of_data_dict['GPS has fix']},{self.row_of_data_dict['satellites']},"
                        f"{self.row_of_data_dict['longitude']},{self.row_of_data_dict['latitude']},{self.row_of_data_dict['altitude_MSL_m']},{self.row_of_data_dict['acc_x']},"
                        f"{self.row_of_data_dict['acc_y']},{self.row_of_data_dict['acc_z']},{self.row_of_data_dict['gyro_x']},{self.row_of_data_dict['gyro_y']},"
                        f"{self.row_of_data_dict['gyro_z']},{self.row_of_data_dict['magnet_x']},{self.row_of_data_dict['magnet_y']},{self.row_of_data_dict['magnet_z']}\n"
                        )

        self.output_data_bytes = self.output_data_str.encode("utf-8") # info [5]


    def send_output_data(self):
        """
        Send data to USB, SD, and radio
        """

        send_radio(self.radio, self.output_data_bytes)
        self.sd_file.write(self.output_data_str)
        print(self.output_data_str, end="")
        self.sd_file.flush() # force write of all data
        
        

    def close_sd(self):
        """
        Flush and close SD file safely
        """

        if self.sd_file is not None:
            self.sd_file.flush()
            time.sleep(0.15) # 0.15 s delay
            self.sd_file.close() 
            time.sleep(0.15) # 0.15 s delay
            self.sd_file = None
            time.sleep(0.1) # 0.1 s delay


# TODO: read / respond to incoming radio commands (RESET)
