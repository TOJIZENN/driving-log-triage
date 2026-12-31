import zipfile

import pytest

from helpers import drive, to_csv
from triage import store
from triage.__main__ import main


@pytest.fixture
def files(tmp_path):
    archive = tmp_path / "drives.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("CAR/00000.csv", to_csv(drive()))
        z.writestr("CAR/00001.csv", to_csv(drive(changes={
            (5, 6): {"accel": -3}, (12, 12.2): {"driver_touch": True}})))
        z.writestr("CAR/00002.csv", "broken")
    return str(archive), str(tmp_path / "t.db")


def test_load_report_show_and_review(files, capsys):
    archive, db = files
    main(["--db", db, "load", archive])
    assert "Loaded 2 drives, skipped 1." in capsys.readouterr().out

    main(["--db", db, "report"])
    out = capsys.readouterr().out
    assert "Drives checked: 2 (1 skipped)" in out
    assert "Events found: 2" in out and "No likely cause found: 1" in out
    assert out.index("Hard braking") < out.index("Driver touch")  # priority order

    main(["--db", db, "show", "1"])
    out = capsys.readouterr().out
    assert "CAR/00001, 5.0 to 5.9 s" in out and "Sharp slowdown while moving" in out

    main(["--db", db, "review", "1", "sharp_slowdown_while_moving", "--comment", "ok"])
    main(["--db", db, "review", "2", "lane_change"])
    capsys.readouterr()
    main(["--db", db, "report"])
    assert "Reviewed by a person: 2, who agreed with 1 " in capsys.readouterr().out


def test_load_keeps_existing_reviews_unless_told_to_replace(files, tmp_path):
    archive, db = files
    main(["--db", db, "load", archive])
    store.review(store.connect(db), 1, "mine")
    with pytest.raises(SystemExit, match="already exists"):
        main(["--db", db, "load", archive])
    bad = tmp_path / "bad.zip"
    bad.write_text("not a zip")
    with pytest.raises(SystemExit, match="Could not load"):
        main(["--db", db, "load", str(bad), "--replace"])
    assert store.get_event(store.connect(db), 1)["reviewed_cause"] == "mine"


@pytest.mark.parametrize("command", [["show", "99"], ["review", "99", "x"]])
def test_unknown_event(files, command):
    archive, db = files
    main(["--db", db, "load", archive])
    with pytest.raises(SystemExit, match="No event 99"):
        main(["--db", db, *command])


def test_report_needs_a_database(tmp_path):
    with pytest.raises(SystemExit, match="Run the load command first"):
        main(["--db", str(tmp_path / "none.db"), "report"])
