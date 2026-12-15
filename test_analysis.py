from datetime import date, timedelta
import json
import subprocess
import sys

import pytest

from analysis import DEFAULT, ROOT, TRAITS, analyse
from demo import generate, evaluate
from run import render


def series(*scores, pid="A"):
    rows = []
    for i, v in enumerate(scores):
        row = dict(date=(date(2025, 12, 22) + timedelta(days=i)).isoformat(), id=pid)
        if isinstance(v, str):
            row["status"] = v
        else:
            row.update(dict.fromkeys(TRAITS, 8))
            row.update(v if isinstance(v, dict) else {"mood": v})
            row["status"] = "present"
        rows.append(row)
    return rows


def test_previous_valid_window_no_leakage():
    rows = series(1, *([8]*7), "missing", *([6]*7), 3)
    p = analyse(rows[::-1])["profiles"][0]
    assert p["days"][6]["baseline"] is None
    assert p["days"][7]["baseline"][0] == 7
    assert p["days"][-1]["baseline"][0] == 7
    assert p["days"][-1]["sd"][0] == 1
    assert p["averages"][0] == 6.375


def test_minimum_and_variability():
    assert not analyse(series(*([8]*6), 2))["alerts"]
    assert not analyse(series(*([1, 9]*4), 2))["alerts"]
    for score, level in [(5.5, "Low"), (4, "High")]:
        a, = analyse(series(*([8]*7), score))["alerts"]
        assert (a["severity"], a["baseline"], a["observed"]) == (level, 8, score)


def test_low_streak_and_custom_rule():
    rows = series(4, 4, 4, 4, 6, 3, 3)
    a, = analyse(rows)["alerts"]
    assert a["severity"] == "Medium" and a["date"] == rows[2]["date"]
    assert len(analyse(rows, dict(DEFAULT, low_days=2))["alerts"]) == 2


def test_social_decline_and_recovery():
    rows = series(*([8]*10), *([{"social": 4}]*3), 8, 8)
    a, = [a for a in analyse(rows)["alerts"] if a["type"] == "Withdrawal"]
    assert a["trait"] == "social" and a["date"] == rows[12]["date"]


def test_absence_missing_gap_and_isolation():
    rows = series("absent", "missing", "absent", "absent", "absent")
    result = analyse(rows + series(8, 8, pid="B"))
    a, = result["alerts"]
    assert a["id"] == "A" and a["date"] == rows[3]["date"]
    assert result["profiles"][0]["averages"] is None
    assert not analyse([rows[0], rows[2]])["alerts"]
    assert not analyse(series(2, 3, "missing", 2))["alerts"]


def test_recurrence_across_iso_year_boundary():
    rows = series("absent", "absent", 8, "absent", "absent", 8, 8, "absent", "absent")
    assert [a["recurring"] for a in analyse(rows)["alerts"]] == [False, False, True]


@pytest.mark.parametrize("bad", [{"mood": float("nan")}, {"social": True}, {"energy": -1},
                                 {"sleep": 11}, {"id": ""}, {"date": "2026-02-30"},
                                 {"status": "unknown"}, {"status": "missing"}])
def test_invalid_data(bad):
    with pytest.raises(ValueError):
        analyse([dict(series(8)[0], **bad)])


def test_duplicates_and_bad_rules():
    with pytest.raises(ValueError):
        analyse(series(8)*2)
    for update in [dict(window=4), dict(minimum=0), dict(low_days=1.2), dict(bad=2)]:
        with pytest.raises(ValueError):
            analyse(series(8), dict(DEFAULT, **update))


def test_untrusted_id():
    name = "</script><img src=x onerror=alert(1)>"
    html = render(analyse(series(8, pid=name)), False)
    assert name not in html and r"\u003c/script>" in html


def test_demo_regression():
    rows, labels = generate()
    assert (rows, labels) == generate()
    assert len(rows) == 4500 and len(labels) == 80
    result = analyse(rows)
    assert len(result["profiles"]) == 50
    assert len(result["alerts"]) == 222
    metrics = evaluate(labels, result["alerts"])
    assert metrics.pop("control_alerts") == 0
    assert all(c == {"matched": 20, "total": 20} for c in metrics.values())


def test_custom_cli(tmp_path):
    source = tmp_path / "records.json"
    source.write_text(json.dumps(series(3, 3, 3)))
    cmd = [sys.executable, str(ROOT / "run.py"), "--input", str(source), "--out", str(tmp_path)]
    subprocess.run(cmd, check=True)
    assert json.loads((tmp_path / "alerts.json").read_text())[0]["type"] == "Sustained low"
    assert "__DATA__" not in (tmp_path / "report.html").read_text(encoding="utf8")
    source.write_text("[]")
    assert subprocess.run(cmd, capture_output=True).returncode == 2
