
from schema import HEADER, KEYS, parse_line

# GPS locked
LOCKED = ("None,12.5,True,8,-97.0698,36.1225,292.41,"
          "-0.31,-6.71,7.61,0.01,-0.02,-0.02,-65.91,30.64,22.96")

# no fix
SEARCHING = ("None,3.0,False,None,None,None,None,"
             "-0.31,-6.71,7.61,0.01,-0.02,-0.02,-65.91,30.64,22.96")


def test_header_matches_mcu():
    # from MCU.run()
    mcu_header = ("date,time elapsed,GPS has fix,satellites,longitude,latitude,altitude_MSL_m,"
                  "acc_x,acc_y,acc_z,gyro_x,gyro_y,gyro_z,magnet_x,magnet_y,magnet_z")
    assert HEADER == mcu_header


def test_locked_row():
    row, reason = parse_line(LOCKED + "\r\n")
    assert reason is None
    assert row["GPS has fix"] is True
    assert row["satellites"] == 8
    # longitude comes before latitude
    assert row["longitude"] == -97.0698
    assert row["latitude"] == 36.1225
    assert row["altitude_MSL_m"] == 292.41
    assert row["gyro_z"] == -0.02
    assert row["magnet_x"] == -65.91
    assert row["date"] is None
    assert row["_raw"] == LOCKED


def test_searching_row():
    row, reason = parse_line(SEARCHING)
    assert reason is None
    assert row["GPS has fix"] is False
    assert row["latitude"] is None
    assert row["satellites"] is None
    assert row["acc_z"] == 7.61


def test_blank_and_header_are_not_errors():
    assert parse_line("") == (None, "blank")
    assert parse_line("   \r\n") == (None, "blank")
    assert parse_line(HEADER) == (None, "header")
    assert parse_line("date,time elapsed (seconds),GPS has fix (boolean)," + "x," * 12 + "x") == (None, "header")


def test_text_lines_ignored():
    assert parse_line("MCU started") == (None, "text")


def test_short_row_rejected():
    row, reason = parse_line(",".join(LOCKED.split(",")[:10]))
    assert row is None
    assert "16" in reason


def test_garbled_number_rejected():
    fields = LOCKED.split(",")
    fields[KEYS.index("acc_x")] = "-0.3#1"
    row, reason = parse_line(",".join(fields))
    assert row is None
    assert "-0.3#1" in reason


def test_missing_time_rejected():
    fields = LOCKED.split(",")
    fields[1] = "None"
    assert parse_line(",".join(fields))[0] is None
