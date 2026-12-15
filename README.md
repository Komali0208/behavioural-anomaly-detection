# Fieldnotes · Behavioural anomaly detection and reporting

A Python and NumPy project that compares daily wellbeing check-ins with each participant’s own recent history. It produces an offline report for human review and machine-readable JSON alerts.

![The synthetic cohort overview showing weekly alerts, a severity breakdown and participant profiles](docs/overview.png)

**[Download the interactive sample report](https://raw.githubusercontent.com/Komali0208/behavioural-anomaly-detection/main/sample/report.html)** and open the saved HTML in a browser with JavaScript enabled. GitHub may display the source as text. No server, external scripts or account required.

Try participant **P003** and choose **Social** to see the decline against the moving baseline. Filter the register to **Withdrawal** and **Recurring only**, then click a participant ID to inspect their chart. The register filters leave the cohort totals unchanged.

## Run the project

With Python 3.13 on Windows, run these commands in PowerShell from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python run.py
Start-Process .\output\report.html
```

On macOS or Linux use `python3.13 -m venv .venv` and substitute `.venv/bin/python` for the Windows interpreter. After setup, **`python run.py`** in the activated environment reproduces the entire demo.

The [sample folder](sample) contains a copy of the generated observations, planted scenario labels, [evaluation](sample/evaluation.json), [alerts](sample/alerts.json) and self-contained HTML. Re-running replaces same-named outputs. Use a separate output folder for each dataset.

## Analyse local check-ins

```sh
python run.py --input checkins.local.json --rules rules.json --out output/local
```

Supply a UTF-8 JSON array with one record per participant per date. Use pseudonymous IDs and five numeric scores from 0 to 10, where higher values indicate more positive self-reports. Sleep measures perceived quality rather than hours.

```json
[
  {"id":"A01","date":"2026-01-01","status":"present","mood":8,"energy":7,"social":6,"motivation":8,"sleep":7.5},
  {"id":"A01","date":"2026-01-02","status":"missing"},
  {"id":"A01","date":"2026-01-03","status":"absent"}
]
```

An absent day requires an explicit record. A missing entry or a calendar gap breaks consecutive-day rules. Neither contributes scores. Duplicate dates, invalid values and partial present records fail validation. The input order does not matter.

**Privacy** — The HTML embeds individual observations. Keep private inputs and outputs out of version control and share only with authorised reviewers. The default output directory and files ending in `.local.json` are ignored.

## Method

The pipeline validates and groups observations, sorts each history by date and computes the per-trait mean and population standard deviation over the previous 14 valid check-ins. It needs seven earlier check-ins for baseline comparisons. Today's values enter the window only after scoring. Profile averages cover the full observed period.

| Rule | Default trigger | Review priority |
| --- | --- | --- |
| Sudden decline | Drop from baseline of at least 2.5 points and at least 2 standard deviations | Low, or High for a drop of at least 4 points |
| Sustained low | A trait scores 4 or below on three consecutive days | Medium |
| Withdrawal | Social engagement falls at least 2 points below its moving baseline for three consecutive days | High |
| Absence | Two consecutive recorded absences | High |

Edit [rules.json](rules.json) to change the thresholds. High-priority sudden declines use 1.6 times the absolute decline threshold. The absolute floor remains in effect when prior variability is zero. Sustained low and absence can trigger before a baseline exists.

Each streak fires once when it reaches its threshold. Sudden declines can fire on multiple days. A recurring alert means the same participant, trait and rule appeared in an earlier ISO week. The chart groups weeks by Monday. For absence, the observed value counts days and the baseline is null. Other alerts show the score and prior mean when available.

## Synthetic evaluation

Seed 42 generates 50 fictional participants over 90 days, with variation in starting scores, gradual drift, weekly fluctuations, missing observations and recovery. Forty participants receive two planted episodes each. Ten receive no planted events. Labels are used for evaluation only.

| Scenario | Episodes with a matching alert |
| --- | ---: |
| Sudden decline | 20 / 20 |
| Sustained low | 20 / 20 |
| Withdrawal | 20 / 20 |
| Absence | 20 / 20 |

The run produced **222 alerts** across 4,500 records, including 120 recurring alerts and zero alerts among the ten controls. A match requires the correct person, rule and trait within the labelled interval. A single episode can trigger several rules. This measures coverage of deliberately constructed scenarios only. It does not estimate real-world precision or establish clinical validity.

Long gaps can leave stale baselines. Gradual changes can be absorbed by the rolling window. Self-reports and missingness can reflect many circumstances. Review context before acting on any flag.

## Verification

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python run.py
python check_browser.py
```

The last command uses installed Google Chrome through Playwright in headless mode and refreshes the overview screenshot. The suite checks statistical boundaries, streaks, calendar gaps, participant isolation, recurrence, invalid input, HTML escaping, CLI behaviour, synthetic regression and interactive report controls.
