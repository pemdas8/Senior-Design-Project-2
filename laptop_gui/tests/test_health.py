
from health import RowMatcher
from schema import parse_line

IMU = "-0.31,-6.71,7.61,0.01,-0.02,-0.02,-65.91,30.64,22.96"


def row(t):
    return parse_line(f"None,{t},False,None,None,None,None,{IMU}")[0]


def test_matches_after_feather_restart():
    m = RowMatcher()
    for i in range(1, 60):
        t = i * 0.5
        m.add("USB", row(t))
        m.add("Radio", row(t))
    # feather restarts, time elapsed starts over
    for i in range(1, 20):
        t = i * 0.5
        m.add("USB", row(t))
        m.add("Radio", row(t))
    assert m.restarts == 1
    assert m.radio_missing == 0
    assert m.match_percent() == 100.0
