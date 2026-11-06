
# this file will be for GUI

# IMPORTANT ---> only latest transmission is displayed, BUT NEED TO SAVE all logs into CSV fiel !!!

# radio and usb_c data streams will be formated for csv file 
# BUT ----> it will transmit data to be fit into the csv files, not transmit a file itself, 
# SO -----> make sure the laptop can recieve data from radio/USB-C and plop it into the right matrix box

# --- example table/csv -------------
# --- make sure units are clear:
# ---- EX: --- 11/1/26 ---- 142 seconds --- T/F ---- 4 satellites --- degrees --- etc. --- meters (MSL) --- m/s^2 ------------ rad/s -------------- micro T ----
# --- cols ----- date ----- time --- gps_has_fix ----- satellites --- long. --- lat. --- altitude (MSL) --- X acc --- etc. --- X gry --- etc. --- X magnetic ------
# --- rows --- data_1 --- data_2 --- data_3 ------------ data_4 ----- etc. ----------------------------------------------------------------------- data last ---

# SO --> rows of transmitted data are:
    # in order
    # each row is from same time stamp
    # table of columns must be on the GUI end and accept data to correct spots 