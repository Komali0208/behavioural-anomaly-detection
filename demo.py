"""Reproducible fictional observations and independent scenario labels."""
from datetime import date, timedelta
import numpy as np
from analysis import TRAITS


def generate(seed=42):
    rng = np.random.default_rng(seed)
    rows, labels = [], []
    scenarios = [
        ("Sudden decline", "energy", 1, 3.5),
        ("Sustained low", "mood", 4, 3.2),
        ("Withdrawal", "social", 4, 3.7),
        ("Absence", "attendance", 3, None),
    ]
    for n in range(50):
        pid = f"P{n+1:03}"
        centre = rng.uniform(6.4, 8.3, 5)
        drift = rng.uniform(-0.7, 0.7, 5)
        kind, trait, length, target = scenarios[n % 4]
        starts = [18 + n % 14, 57 + n % 13] if n < 40 else []
        for i in range(90):
            day = date(2026, 1, 1) + timedelta(days=i)
            row = dict(id=pid, date=day.isoformat(), status="present")
            values = centre + drift * i / 90 + rng.normal(0, .47, 5)
            values += .25 * np.sin(i * 2 * np.pi / 7)
            if rng.random() < .035:
                row["status"] = "missing"
            for start in starts:
                offset = i - start
                if offset == 0:
                    labels.append(dict(id=pid, type=kind, trait=trait, start=day.isoformat(),
                                       end=(day + timedelta(days=length-1)).isoformat()))
                if 0 <= offset < length:
                    row["status"] = "absent" if target is None else "present"
                    if target is not None:
                        values[TRAITS.index(trait)] = target + rng.uniform(-.25, .25)
                elif length <= offset < length + 3 and target is not None:
                    values[TRAITS.index(trait)] -= (length + 3 - offset) * .45
            if row["status"] == "present":
                row.update(zip(TRAITS, values.clip(0, 10).round(1).tolist()))
            rows.append(row)
    return rows, labels


def evaluate(labels, alerts):
    results = {}
    for label in labels:
        hit = any(all(a[k] == label[k] for k in ("id", "type", "trait"))
                  and label["start"] <= a["date"] <= label["end"] for a in alerts)
        counts = results.setdefault(label["type"], {"matched": 0, "total": 0})
        counts["matched"] += int(hit)
        counts["total"] += 1
    results["control_alerts"] = sum(a["id"] not in {l["id"] for l in labels} for a in alerts)
    return results
