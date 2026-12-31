"""Suggest a likely cause for an event, with the evidence behind it.

These are simple rules that give a reviewer a starting point. They are not
proof: the data has no video, no brake pedal signal and no reason for a
takeover. When no rule fits, the event is marked "unexplained".
"""
from dataclasses import dataclass

from .detect import tracking_error

UNEXPLAINED = "unexplained"
UNEXPLAINED_BRIEF = "unexplained_brief_touch"


@dataclass(frozen=True)
class Cause:
    label: str
    evidence: str


def _between(samples, start, end):
    return [s for s in samples if start <= s.t <= end]


def suggest_cause(event, samples):
    start, end = samples[event.first].t, samples[event.last].t
    before = _between(samples, start - 2, start - 0.05)

    if event.kind == "hard_braking":
        slowest = min(s.speed for s in _between(samples, start, end + 5))
        if slowest < 2:
            return Cause("braking_to_a_stop", f"speed fell to {slowest:.1f} m/s")
        if samples[-1].t < end + 5:
            return Cause(UNEXPLAINED, "recording ended before the outcome was clear")
        return Cause("sharp_slowdown_while_moving",
                     f"lowest speed was {slowest:.1f} m/s, so the car did not stop")

    if event.kind == "sudden_steering":
        near = _between(samples, start - 0.5, end + 0.5)
        if any(s.driver_touch for s in near):
            return Cause("driver_steering", "driver was turning the wheel")
        if not samples[event.first].engaged:
            return Cause("assist_was_off", "steering assist was not on")

    if event.kind == "driver_touch":
        error = max((tracking_error(s) for s in before if s.engaged), default=0)
        if error >= 0.3:
            return Cause("steering_off_target",
                         f"steering was {error:.2f} m/s^2 off in the 2 s before")
        bend = max((abs(s.lat_wanted) for s in before), default=0)
        if bend >= 1:
            return Cause("in_a_bend",
                         f"system asked for {bend:.2f} m/s^2 sideways in the 2 s before")
        if event.peak < 0.5:
            return Cause(UNEXPLAINED_BRIEF, f"no rule matched; lasted {event.peak:.1f} s")

    if event.kind == "poor_tracking":
        bend = max(abs(s.lat_wanted) for s in samples[event.first:event.last + 1])
        if bend >= 1:
            return Cause("in_a_bend", f"system asked for {bend:.2f} m/s^2 sideways")
        if any(s.driver_touch for s in before):
            return Cause("after_driver_touch", "driver steered in the 2 s before")

    if event.kind == "assist_off":
        # Steering afterwards is expected, so only steering before counts.
        if any(s.driver_touch for s in _between(samples, start - 1, start)):
            return Cause("driver_steering", "driver steered in the 1 s before")
        near = _between(samples, start - 1, start + 1)
        hardest = min(s.accel for s in near)
        if hardest <= -1:
            return Cause("while_braking", f"reached {hardest:.1f} m/s^2 within 1 s")

    return Cause(UNEXPLAINED, "no rule matched")


def priority(event, cause):
    """1 = look first, 3 = look last."""
    if event.kind == "hard_braking":
        return 1 if event.peak <= -4 or cause.label != "braking_to_a_stop" else 2
    if cause.label == "after_driver_touch":
        return 2  # the dataset notes say steering can lag after a touch
    if cause.label == "steering_off_target" or event.kind == "poor_tracking":
        return 1
    if cause.label in (UNEXPLAINED_BRIEF, "driver_steering", "assist_was_off"):
        return 3
    return 2
