
# CSV columns, must match format_data() in main_code/MCU.py

COLUMNS = [
    ("date", ""),
    ("time elapsed", "s"),
    ("GPS has fix", ""),
    ("satellites", ""),
    ("longitude", "deg"),
    ("latitude", "deg"),
    ("altitude_MSL_m", "m"),
    ("acc_x", "m/s^2"),
    ("acc_y", "m/s^2"),
    ("acc_z", "m/s^2"),
    ("gyro_x", "rad/s"),
    ("gyro_y", "rad/s"),
    ("gyro_z", "rad/s"),
    ("magnet_x", "uT"),
    ("magnet_y", "uT"),
    ("magnet_z", "uT"),
]

KEYS = [key for key, _ in COLUMNS]
HEADER = ",".join(KEYS)

# MCU prints None when GPS has no fix
NULL_TOKENS = {"", "none", "nan", "null"}

INT_KEYS = {"satellites"}
BOOL_KEYS = {"GPS has fix"}
TEXT_KEYS = {"date"}


def _to_value(key, text):
    text = text.strip()
    if text.lower() in NULL_TOKENS:
        return None
    if key in TEXT_KEYS:
        return text
    if key in BOOL_KEYS:
        if text.lower() in ("true", "1"):
            return True
        if text.lower() in ("false", "0"):
            return False
        raise ValueError(f"bad bool for {key}: {text!r}")
    if key in INT_KEYS:
        return int(float(text))
    return float(text)


def parse_line(line):
    """
    returns (row, None) for a data row, (None, reason) for anything else
    row is a dict by column name, plus "_raw" = the original line
    """

    line = line.strip()
    if not line:
        return None, "blank"
    # MCU header now has units, e.g. "date,time elapsed (seconds),..."
    if line == HEADER or line.startswith("date,"):
        return None, "header"
    if "," not in line:
        # print statements like "MCU started"
        return None, "text"

    fields = line.split(",")
    if len(fields) != len(KEYS):
        return None, f"expected {len(KEYS)} fields, got {len(fields)}"

    row = {}
    try:
        for key, text in zip(KEYS, fields):
            row[key] = _to_value(key, text)
    except ValueError as err:
        return None, str(err)

    # time elapsed is used to match rows between USB / radio / SD
    if row["time elapsed"] is None:
        return None, "missing time elapsed"

    row["_raw"] = line
    return row, None
