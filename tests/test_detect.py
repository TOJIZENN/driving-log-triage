import pytest

from helpers import drive
from triage.detect import find_events


def kinds(changes):
    return [e.kind for e in find_events(drive(changes=changes))]


def test_calm_drive_has_no_events():
    assert kinds({}) == []


@pytest.mark.parametrize("changes, expected", [
    ({(5, 6): {"accel": -3}}, ["hard_braking"]),
    ({(5, 6): {"accel": -2.4}}, []),                      # not hard enough
    ({(5, 5.1): {"accel": -3}}, []),                      # a single reading
    ({(5, 20): {"steering_angle": 4}}, ["sudden_steering"]),
    ({(5, 20): {"steering_angle": 2}}, []),               # slow enough
    ({(0, 20): {"speed": 5}, (5, 20): {"steering_angle": 9}}, []),  # parking speed
    ({(5, 6): {"driver_touch": True}}, ["driver_touch"]),
    ({(5, 6): {"driver_touch": True, "engaged": False}}, ["assist_off"]),
    ({(5, 6): {"lat_wanted": 0.5}}, ["poor_tracking"]),
    ({(5, 6): {"lat_wanted": 0.5, "driver_touch": True}}, ["driver_touch"]),
    ({(5, 20): {"engaged": False}}, ["assist_off"]),
    ({(0, 20): {"speed": 0}, (5, 20): {"engaged": False}}, []),     # parked
])
def test_finds_only_real_events(changes, expected):
    assert kinds(changes) == expected


def test_close_touches_are_one_event_and_distant_ones_are_two():
    touch = {"driver_touch": True}
    assert len(kinds({(5, 5.2): touch, (6, 6.2): touch})) == 1
    assert len(kinds({(5, 5.2): touch, (9, 9.2): touch})) == 2
