"""Build the offline report from the demo or a local JSON array."""
import argparse
import json
from pathlib import Path

from analysis import ROOT, analyse
from demo import generate, evaluate


def render(result, demo):
    payload = json.dumps(dict(result, demo=demo), allow_nan=False, separators=(",", ":"))
    return (ROOT / "report.html").read_text(encoding="utf8").replace(
        "__DATA__", payload.replace("<", r"\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--rules", type=Path, default=ROOT / "rules.json")
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    try:
        rules = json.loads(args.rules.read_text(encoding="utf8"))
        if not isinstance(rules, dict):
            raise ValueError("Expected a JSON object for rules")
        files = {}
        if args.input:
            rows = json.loads(args.input.read_text(encoding="utf-8-sig"))
        else:
            rows, labels = generate()
            files.update(observations=rows, labels=labels)
        result = analyse(rows, rules)
        if not args.input:
            files["evaluation"] = evaluate(labels, result["alerts"])
        files["alerts"] = result["alerts"]
        out = args.out
        targets = [out / (k + ".json") for k in files] + [out / "report.html"]
        if any(p.resolve() in [t.resolve() for t in targets] for p in (args.input, args.rules) if p):
            raise ValueError("Choose another output directory to protect your input")
        out.mkdir(parents=True, exist_ok=True)
        for key, data in files.items():
            (out / (key + ".json")).write_text(json.dumps(data, indent=2), encoding="utf8")
        targets[-1].write_text(render(result, not args.input), encoding="utf8")
        print(f"{len(rows)} records, {len(result['alerts'])} alerts. Open {targets[-1].resolve()}")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
