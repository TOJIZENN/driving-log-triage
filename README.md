# Driving Log Triage Tool

A command-line tool that reads recorded drives, finds unusual moments, suggests a likely cause for each and writes a "Top Issues" report.

It uses real drives with the openpilot driver-assistance system switched on, from comma.ai's public [commaSteeringControl](https://huggingface.co/datasets/commaai/commaSteeringControl) dataset (MIT licence). Built with Python, SQLite and pytest.

## Results on 500 one-minute drives

From one car model (Genesis G70, 2018), with 7.7 hours of steering assist:

- 388 events found
- 124 given a likely cause; 264 marked "unexplained" for a person to check
- Most urgent group: 23 cases of poor steering tracking in bends

Full table: [reports/top_issues.md](reports/top_issues.md)

## Run it

Needs Python 3.11 or newer and no other packages.

1. Download [GENESIS_G70_2018.zip](https://huggingface.co/datasets/commaai/commaSteeringControl/resolve/main/data/GENESIS_G70_2018.zip) (26 MB) into `data/`.
2. Run:

```bash
python3 -m triage load data/GENESIS_G70_2018.zip
python3 -m triage report --out reports/top_issues.md
python3 -m triage show 176
python3 -m triage review 176 traffic_ahead --comment "Needs video to confirm"
```

`show` prints the data around one event. `review` saves the cause a person decided on, and the report then counts how often they agreed with the tool.

## What it looks for

| Event | Rule |
|---|---|
| Hard braking | Slowing by 2.5 m/s² or more for at least 0.2 s |
| Sudden steering | Wheel turning 30°/s or faster, above 10 m/s |
| Driver touch | Driver turns the wheel while the assist is on |
| Poor tracking | Steering 0.4 m/s² or more away from what the system asked for, for at least 0.3 s |
| Assist off | Steering assist switches off while the car is moving |

I set these limits after looking at the data, so that they pick out rare readings. For example, 99% of steering errors are below 0.23 m/s².

## How it works

| File | Job |
|---|---|
| `triage/loader.py` | Reads the zip and rejects damaged files with a reason |
| `triage/detect.py` | Finds events and joins ones less than a second apart |
| `triage/causes.py` | Suggests a cause, with evidence, and a priority from 1 to 3 |
| `triage/store.py` | Stores everything in SQLite; ranks issues with CTEs and window functions |
| `triage/report.py` | Writes the report |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Limitations

- **Causes are suggestions.** No one has checked them against the truth, so the tool's accuracy is unknown.
- There is no video, brake pedal signal or takeover reason in the data. That is why most events stay unexplained.
- A driver touch is not always a problem. For example, it may be the driver starting a lane change.
- The limits were set using the same 500 drives, from one car model. Other cars may need different ones.
