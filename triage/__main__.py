"""Command line: python -m triage {load,report,show,review}"""
import argparse
import os
import sys
import zipfile
from pathlib import Path

from . import causes, detect, loader, report, store


def load(args):
    target = Path(args.db)
    if target.exists() and not args.replace:
        sys.exit(f"{target} already exists. Add --replace to rebuild it; "
                 "saved reviews will be lost.")
    # Build next to the target and swap at the end, so a failed load
    # never damages an existing database.
    building = target.with_name(target.name + ".building.db")
    building.unlink(missing_ok=True)
    db = store.connect(building)
    drives = skipped = 0
    try:
        with db:
            store.create(db)
            for drive_id, samples, error in loader.read_zip(args.zip, args.limit):
                if error:
                    store.add_skipped(db, drive_id, error)
                    skipped += 1
                    continue
                found = []
                for event in detect.find_events(samples):
                    cause = causes.suggest_cause(event, samples)
                    found.append((event, cause, causes.priority(event, cause)))
                store.add_drive(db, drive_id, samples, found)
                drives += 1
        db.close()
        if not drives:
            sys.exit("No usable drives found.")
        os.replace(building, target)
    except (OSError, zipfile.BadZipFile) as error:
        sys.exit(f"Could not load {args.zip}: {error}")
    finally:
        db.close()
        building.unlink(missing_ok=True)
    print(f"Loaded {drives} drives, skipped {skipped}.")


def open_db(args):
    if not Path(args.db).exists():
        sys.exit(f"{args.db} not found. Run the load command first.")
    return store.connect(args.db)


def make_report(args):
    text = report.build(open_db(args))
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Saved {args.out}")
    else:
        print(text, end="")


def show(args):
    db = open_db(args)
    e = store.get_event(db, args.event) or sys.exit(f"No event {args.event}.")
    print(f"Event {e['id']}: {report.words(e['kind'])}, priority {e['priority']}")
    print(f"Drive {e['drive_id']}, {e['start_t']:.1f} to {e['end_t']:.1f} s")
    print(f"Likely cause: {report.words(e['suggested_cause'])} ({e['evidence']})")
    if e["reviewed_cause"]:
        print(f"Reviewed as: {report.words(e['reviewed_cause'])}. {e['comment']}")
    print("\n     t  speed  accel  wheel  assist  touch  wanted  actual")
    for s in store.samples_around(db, e):
        print(f"{s['t']:6.1f} {s['speed']:6.1f} {s['accel']:6.2f} "
              f"{s['steering_angle']:6.1f}  {'on ' if s['engaged'] else 'off'}     "
              f"{'yes' if s['driver_touch'] else '-  '}  "
              f"{s['lat_wanted']:6.2f}  {s['lat_actual']:6.2f}")


def save_review(args):
    if not store.review(open_db(args), args.event, args.cause, args.comment):
        sys.exit(f"No event {args.event}.")
    print(f"Saved review for event {args.event}.")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="triage", description="Triage driving logs.")
    parser.add_argument("--db", default="triage.db")
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("load", help="read drives and find events")
    p.add_argument("zip")
    p.add_argument("--limit", type=int, help="only read this many drives")
    p.add_argument("--replace", action="store_true")
    p.set_defaults(run=load)
    p = commands.add_parser("report", help="write the Top Issues report")
    p.add_argument("--out")
    p.set_defaults(run=make_report)
    p = commands.add_parser("show", help="show one event and the data around it")
    p.add_argument("event", type=int)
    p.set_defaults(run=show)
    p = commands.add_parser("review", help="record the cause you decided on")
    p.add_argument("event", type=int)
    p.add_argument("cause")
    p.add_argument("--comment", default="")
    p.set_defaults(run=save_review)
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
