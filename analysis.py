"""Daily, per-person descriptive statistics and transparent alert rules."""
from collections import defaultdict, deque
from datetime import date
import json
import math
from pathlib import Path

import numpy as np

TRAITS = ("mood", "energy", "social", "motivation", "sleep")
ROOT = Path(__file__).resolve().parent
DEFAULT = json.loads((ROOT / "rules.json").read_text())


def validate(rows, rules):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a non-empty JSON array")
    if rules.keys() != DEFAULT.keys():
        raise ValueError("Supply exactly the keys in rules.json")
    for key, value in rules.items():
        if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid threshold: {key}")
        if key.endswith("_days") or key in ("window", "minimum"):
            if type(value) is not int:
                raise ValueError(f"Expected whole days: {key}")
    if rules["minimum"] > rules["window"] or rules["low"] > 10:
        raise ValueError("Check minimum, window and low thresholds")
    groups = defaultdict(dict)
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
            raise ValueError(f"Invalid participant at row {i}")
        d = date.fromisoformat(str(row.get("date")))
        person = groups[row["id"]]
        if d in person or d.isoformat() != row["date"]:
            raise ValueError(f"Duplicate or noncanonical date at row {i}")
        status = row.get("status")
        if status not in ("present", "absent", "missing"):
            raise ValueError(f"Invalid status at row {i}")
        values = [row.get(t) for t in TRAITS]
        if status == "present":
            if not all(type(v) in (float, int) and 0 <= v <= 10 for v in values):
                raise ValueError(f"Expected five scores in [0, 10] at row {i}")
        elif any(v is not None for v in values):
            raise ValueError(f"Unexpected scores at row {i}")
        person[d] = values if status == "present" else status
    return groups


def analyse(rows, rules=None):
    r = DEFAULT if rules is None else rules
    groups = validate(rows, r)
    alerts, profiles = [], []
    for pid, records in sorted(groups.items()):
        history = deque(maxlen=r["window"])
        weeks = defaultdict(set)
        streak = defaultdict(int)
        previous = None
        days = []
        for day, values in sorted(records.items()):
            if previous is None or (day - previous).days != 1:
                streak.clear()
            previous = day
            present = isinstance(values, list)
            ready = len(history) >= r["minimum"]
            base = np.mean(history, axis=0) if ready else None
            sd = np.std(history, axis=0) if ready else None
            days.append(dict(date=day.isoformat(), scores=values if present else None,
                             status="present" if present else values,
                             baseline=base.round(3).tolist() if ready else None,
                             sd=sd.round(3).tolist() if ready else None))

            def flag(kind, trait, observed, expected, level, reason):
                key = (kind, trait)
                week = day.isocalendar()[:2]
                recurring = any(w != week for w in weeks[key])
                weeks[key].add(week)
                alerts.append(dict(id=pid, date=day.isoformat(), type=kind, trait=trait,
                                   severity=level, observed=round(float(observed), 3),
                                   baseline=None if expected is None else round(float(expected), 3),
                                   recurring=recurring, explanation=reason))

            if not present:
                count = streak["absence"] + 1 if values == "absent" else 0
                streak.clear()
                streak["absence"] = count
                if count == r["absence_days"]:
                    flag("Absence", "attendance", count, None, "High",
                         f"{count} consecutive recorded absences")
                continue
            streak["absence"] = 0
            for j, trait in enumerate(TRAITS):
                value = values[j]
                expected = base[j] if ready else None
                streak[trait] = streak[trait] + 1 if value <= r["low"] else 0
                if streak[trait] == r["low_days"]:
                    flag("Sustained low", trait, value, expected, "Medium",
                         f'{streak[trait]} consecutive days at or below {r["low"]}')
                if not ready:
                    continue
                drop = expected - value
                if drop >= max(r["decline"], r["sigma"] * sd[j]):
                    flag("Sudden decline", trait, value, expected,
                         "High" if drop >= 1.6 * r["decline"] else "Low",
                         f"{drop:.2f} below prior mean (SD {sd[j]:.2f})")
                if trait == "social":
                    streak["withdrawal"] = (streak["withdrawal"] + 1
                                            if drop >= r["social_drop"] else 0)
                    if streak["withdrawal"] == r["withdrawal_days"]:
                        flag("Withdrawal", trait, value, expected, "High",
                             f'{streak["withdrawal"]} consecutive days below personal social baseline by ≥ {r["social_drop"]}')
            history.append(values)
        valid = [d["scores"] for d in days if d["scores"] is not None]
        profiles.append(dict(id=pid, days=days,
                             averages=np.mean(valid, axis=0).round(3).tolist() if valid else None))
    return dict(traits=TRAITS, rules=r, profiles=profiles, alerts=sorted(alerts, key=lambda a: a["date"]))
