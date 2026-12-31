import pytest

from helpers import HEADER, drive, to_csv
from triage.loader import BadDrive, parse_drive


def test_reads_every_field():
    samples = drive(1, {(0.5, 0.6): {"driver_touch": True, "accel": -1.5}})
    assert parse_drive(to_csv(samples)) == samples


@pytest.mark.parametrize("text, reason", [
    ("", "missing columns"),
    ("t,vEgo\n0,1\n", "missing columns"),
    (HEADER + "\n", "no data rows"),
    (to_csv(drive(1)).replace("25.0", "fast", 1), "vEgo is not a number"),
    (to_csv(drive(1)).replace("25.0", "nan", 1), "vEgo is not a number"),
    (to_csv(drive(1)).replace("True", "maybe", 1), "must be True or False"),
    (to_csv(drive(1) + drive(1)), "time does not move forward"),
])
def test_rejects_bad_files(text, reason):
    with pytest.raises(BadDrive, match=reason):
        parse_drive(text)
