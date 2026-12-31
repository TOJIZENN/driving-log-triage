from triage.loader import Sample

HEADER = ("vEgo,aEgo,steeringAngleDeg,steeringPressed,steer,steerFiltered,latActive,"
          "roll,t,latAccelSteeringAngle,latAccelDesired,latAccelLocalizer,epsFwVersion")


def drive(seconds=20, changes=None):
    """A calm drive at 10 readings a second. changes: {(start, end): {field: value}}"""
    samples = []
    for i in range(seconds * 10):
        values = dict(t=i / 10, speed=25.0, accel=0.0, steering_angle=0.0, engaged=True,
                      driver_touch=False, lat_wanted=0.0, lat_actual=0.0)
        for (start, end), new in (changes or {}).items():
            if start <= i / 10 < end:
                values.update(new)
        samples.append(Sample(**values))
    return samples


def to_csv(samples):
    rows = [f"{s.speed},{s.accel},{s.steering_angle},{s.driver_touch},0,0,{s.engaged},"
            f"0,{s.t},{s.lat_actual},{s.lat_wanted},0,fw" for s in samples]
    return "\n".join([HEADER, *rows]) + "\n"
