"""Read drives from a comma.ai commaSteeringControl zip file."""
import csv
import io
import math
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath


class BadDrive(ValueError):
    """A drive file that cannot be trusted."""


@dataclass(frozen=True)
class Sample:
    t: float               # seconds from the start of the drive
    speed: float           # m/s
    accel: float           # m/s^2, negative means slowing down
    steering_angle: float  # degrees
    engaged: bool          # was the steering assist on?
    driver_touch: bool     # was the driver turning the wheel?
    lat_wanted: float      # sideways acceleration the system asked for, m/s^2
    lat_actual: float      # sideways acceleration worked out from the wheel angle


NUMBERS = {
    "t": "t",
    "speed": "vEgo",
    "accel": "aEgo",
    "steering_angle": "steeringAngleDeg",
    "lat_wanted": "latAccelDesired",
    "lat_actual": "latAccelSteeringAngle",
}
FLAGS = {"engaged": "latActive", "driver_touch": "steeringPressed"}


def parse_drive(text):
    """Turn one CSV file into samples. Raises BadDrive if anything looks wrong."""
    reader = csv.DictReader(io.StringIO(text))
    missing = set(NUMBERS.values()) | set(FLAGS.values())
    missing -= set(reader.fieldnames or [])
    if missing:
        raise BadDrive(f"missing columns: {', '.join(sorted(missing))}")
    samples = []
    for line, row in enumerate(reader, start=2):
        values = {}
        for name, column in NUMBERS.items():
            try:
                values[name] = float(row[column])
            except (TypeError, ValueError):
                raise BadDrive(f"line {line}: {column} is not a number") from None
            if not math.isfinite(values[name]):
                raise BadDrive(f"line {line}: {column} is not a number")
        for name, column in FLAGS.items():
            if row[column] not in ("True", "False"):
                raise BadDrive(f"line {line}: {column} must be True or False")
            values[name] = row[column] == "True"
        if samples and values["t"] <= samples[-1].t:
            raise BadDrive(f"line {line}: time does not move forward")
        samples.append(Sample(**values))
    if not samples:
        raise BadDrive("no data rows")
    return samples


def read_zip(path, limit=None):
    """Yield (drive_id, samples, error). Bad drives give samples=None and a reason."""
    with zipfile.ZipFile(path) as archive:
        names = sorted(n for n in archive.namelist() if n.endswith(".csv"))
        for name in names[:limit]:
            drive_id = "/".join(PurePosixPath(name).with_suffix("").parts[-2:])
            try:
                yield drive_id, parse_drive(archive.read(name).decode("utf-8")), None
            except (BadDrive, UnicodeDecodeError) as error:
                yield drive_id, None, str(error)
