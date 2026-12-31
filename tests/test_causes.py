import pytest

from helpers import drive
from triage.causes import priority, suggest_cause
from triage.detect import find_events

TOUCH = {"driver_touch": True}


def causes(changes, kind):
    samples = drive(changes=changes)
    return [suggest_cause(e, samples).label
            for e in find_events(samples) if e.kind == kind]


@pytest.mark.parametrize("kind, changes, expected", [
    ("hard_braking", {(5, 6): {"accel": -3}, (8, 20): {"speed": 0}}, "braking_to_a_stop"),
    ("hard_braking", {(5, 6): {"accel": -3}}, "sharp_slowdown_while_moving"),
    ("hard_braking", {(17, 18): {"accel": -3}}, "unexplained"),  # recording ends
    ("sudden_steering", {(5, 20): {"steering_angle": 9}, (4.9, 5.2): TOUCH}, "driver_steering"),
    ("sudden_steering", {(5, 20): {"steering_angle": 9}, (0, 20): {"engaged": False}},
     "assist_was_off"),
    ("sudden_steering", {(5, 20): {"steering_angle": 9}}, "unexplained"),
    ("driver_touch", {(4, 5): {"lat_wanted": 0.35}, (5, 6): TOUCH}, "steering_off_target"),
    ("driver_touch", {(4, 5): {"lat_wanted": 1.2, "lat_actual": 1.2}, (5, 6): TOUCH}, "in_a_bend"),
    ("driver_touch", {(5, 5.2): TOUCH}, "unexplained_brief_touch"),
    ("driver_touch", {(5, 6): TOUCH}, "unexplained"),
    ("poor_tracking", {(5, 6): {"lat_wanted": 1.5, "lat_actual": 1}}, "in_a_bend"),
    ("poor_tracking", {(4, 5): TOUCH, (5, 6): {"lat_wanted": 0.5}}, "after_driver_touch"),
    ("poor_tracking", {(5, 6): {"lat_wanted": 0.5}}, "unexplained"),
    ("assist_off", {(4.5, 4.8): TOUCH, (5, 20): {"engaged": False}}, "driver_steering"),
    ("assist_off", {(5, 20): {"engaged": False}, (5.5, 6): TOUCH}, "unexplained"),
    ("assist_off", {(5, 20): {"engaged": False}, (5.2, 6): {"accel": -1.5}}, "while_braking"),
])
def test_suggested_cause(kind, changes, expected):
    assert causes(changes, kind) == [expected]


def test_priority_puts_poor_steering_above_brief_touches():
    def first(changes):
        samples = drive(changes=changes)
        event = find_events(samples)[0]
        return priority(event, suggest_cause(event, samples))
    assert first({(5, 6): {"lat_wanted": 0.5}}) == 1
    assert first({(5, 5.2): TOUCH}) == 3
