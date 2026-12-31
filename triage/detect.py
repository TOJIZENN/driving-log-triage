"""Find unusual moments in one drive.

The limits were chosen after looking at the 500 Genesis G70 drives, where
unusual values are rare. Another car may need different ones.
"""
from dataclasses import dataclass

HARD_BRAKE = -2.5        # m/s^2; about 1 in 1,000 readings is below -2.3
FAST_STEERING = 30.0     # degrees per second; 99% of readings are below 9
STEERING_MIN_SPEED = 10  # m/s; fast steering is normal when parking
POOR_TRACKING = 0.4      # m/s^2 between wanted and actual; 99% are below 0.23
MOVING = 1.0             # m/s
MERGE_GAP = 1.0          # seconds; closer moments count as one event


@dataclass(frozen=True)
class Event:
    kind: str
    first: int   # index of the first sample
    last: int    # index of the last sample
    peak: float  # the most extreme value


def tracking_error(sample):
    return abs(sample.lat_wanted - sample.lat_actual)


def _runs(samples, flags, min_seconds=0.0):
    """Group flagged samples into (first, last), joining short gaps."""
    runs = []
    for i, flagged in enumerate(flags):
        if not flagged:
            continue
        if runs and samples[i].t - samples[runs[-1][1]].t <= MERGE_GAP:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return [(a, b) for a, b in runs
            if samples[b].t - samples[a].t >= min_seconds - 1e-6]


def find_events(samples):
    events = []

    braking = [s.accel <= HARD_BRAKE for s in samples]
    for a, b in _runs(samples, braking, 0.2):
        events.append(Event("hard_braking", a, b,
                            min(s.accel for s in samples[a:b + 1])))

    rate = [0.0] + [abs(y.steering_angle - x.steering_angle) / (y.t - x.t)
                    for x, y in zip(samples, samples[1:])]
    steering = [r >= FAST_STEERING and s.speed >= STEERING_MIN_SPEED
                for r, s in zip(rate, samples)]
    for a, b in _runs(samples, steering):
        events.append(Event("sudden_steering", a, b, max(rate[a:b + 1])))

    touch = [s.engaged and s.driver_touch for s in samples]
    for a, b in _runs(samples, touch):
        events.append(Event("driver_touch", a, b, samples[b].t - samples[a].t))

    # Only judge the system's steering when the driver is not steering too.
    poor = [s.engaged and not s.driver_touch and tracking_error(s) >= POOR_TRACKING
            for s in samples]
    for a, b in _runs(samples, poor, 0.3):
        events.append(Event("poor_tracking", a, b,
                            max(tracking_error(s) for s in samples[a:b + 1])))

    for i in range(1, len(samples)):
        if samples[i - 1].engaged and not samples[i].engaged \
                and samples[i].speed >= MOVING:
            events.append(Event("assist_off", i, i, samples[i].speed))

    return sorted(events, key=lambda e: (e.first, e.kind))
