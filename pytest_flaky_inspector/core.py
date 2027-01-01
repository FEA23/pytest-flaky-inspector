import itertools
import json
from collections import Counter, defaultdict

GROUPS = {
    "Timeout": ("timeout", "timed out"),
    "Network": ("connectionerror", "connectionrefused", "connectionreset", "gaierror"),
    "Assertion": ("assertionerror", "assert "),
    "Validation": ("validationerror",),
    "Lookup": ("keyerror", "indexerror", "nosuchelement"),
}


def category(message):
    for group, markers in GROUPS.items():
        if any(m in message.lower() for m in markers):
            return group
    return "Other"


def read_run(path):
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data:
            raise ValueError(f"{path} has no test records")
        for events in data.values():
            if (
                not isinstance(events, list)
                or not events
                or any(
                    not isinstance(e, list)
                    or len(e) != 2
                    or e[0] not in ("P", "S", "F")
                    or e[1] not in (*GROUPS, "Other", "")
                    for e in events
                )
            ):
                raise ValueError(f"Invalid event in {path}")
        return {key: (key, attempts) for key, attempts in data.items()}
    runs = defaultdict(list)
    for file in sorted(path.glob("*-result.json")):
        row = json.loads(file.read_text(encoding="utf-8"))
        name = row.get("fullName") or row["name"]
        identity = row.get("historyId") or json.dumps(
            [name, row.get("parameters", [])], sort_keys=True
        )
        status = {
            "passed": "P",
            "failed": "F",
            "broken": "F",
            "skipped": "S",
            "unknown": "S",
        }[row["status"]]
        message = (row.get("statusDetails") or {}).get("message") or ""
        runs[identity].append(
            (
                row["start"],
                row.get("stop", 0),
                name,
                [status, category(message) if status == "F" else ""],
            )
        )
    if not runs:
        raise ValueError(f"No Allure results in {path}")
    result = {}
    for key, rows in runs.items():
        rows.sort(key=lambda r: r[:2])
        if len({r[:2] for r in rows}) != len(rows):
            raise ValueError(f"Ambiguous attempt order for {rows[0][2]} in {path}")
        result[key] = (rows[-1][2], [r[-1] for r in rows])
    return result


def summarize(runs):
    rows = []
    for key in sorted(set().union(*runs)):
        history = []
        errors = Counter()
        recovered = 0
        finals = []
        for run in runs:
            if key not in run:
                history.append("-")
                continue
            name, attempts = run[key]
            history.append("".join(a for a, _ in attempts))
            errors.update(b or "Other" for a, b in attempts if a == "F")
            if history[-1][-1] in "PF":
                finals.append(history[-1][-1])
                recovered += int(history[-1].endswith("P") and "F" in history[-1])
        changes = sum(a != b for a, b in itertools.pairwise(finals))
        kind = (
            "Recovered"
            if recovered
            else "Mixed"
            if changes
            else "Failed only"
            if "F" in finals
            else "Passed only"
            if finals
            else "Skipped"
        )
        rows.append(
            {
                "name": name,
                "id": key,
                "history": history,
                "kind": kind,
                "recovered": recovered,
                "failures": finals.count("F"),
                "runs": len(finals),
                "changes": changes,
                "errors": dict(errors),
            }
        )
    order = ["Recovered", "Mixed", "Failed only", "Passed only", "Skipped"]
    return sorted(
        rows,
        key=lambda r: (
            order.index(r["kind"]),
            -r["recovered"],
            -r["changes"],
            r["name"],
        ),
    )
