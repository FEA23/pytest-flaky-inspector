"""Generate CI artifacts and evaluate only the current run."""

import json
from collections import Counter
from pathlib import Path

from .cli import render


def report(events, paths, limit, known):
    output = Path("flaky-report")
    render(paths, output)
    finals = Counter(run[-1][0] for run in events.values())
    recovered = sorted(
        name
        for name, run in events.items()
        if run[-1][0] == "P" and any(status == "F" for status, _ in run)
    )
    new = sorted(set(recovered) - known)
    exceeded = limit is not None and len(new) > limit
    summary = {
        "history_runs": len(paths),
        "total": len(events),
        "passed": finals["P"],
        "failed": finals["F"],
        "skipped": finals["S"],
        "recovered": len(recovered),
        "recovered_tests": recovered,
        "new_recovered_tests": new,
        "known_recovered_tests": sorted(known.intersection(recovered)),
        "baseline_passed_without_retry": sorted(
            name for name in known if events.get(name) == [["P", ""]]
        ),
        "baseline_not_run": sorted(known.difference(events)),
        "max_recovered": limit,
        "limit_exceeded": exceeded,
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    (output / "recovered.json").write_text(
        json.dumps(recovered, indent=2), encoding="utf-8"
    )
    print(
        f"\nFlaky Inspector | {len(events)} tests | {len(recovered)} recovered | {len(new)} outside baseline | "
        f"{finals['F']} failed | {output}/index.html"
    )
    if exceeded:
        print(f"Flaky Inspector threshold exceeded: {len(new)} > {limit}")
    return exceeded
