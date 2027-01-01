import json
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

import pytest

from .ci import report as ci_report
from .cli import history, render
from .core import category


def pytest_addoption(parser):
    group = parser.getgroup("flaky inspector")
    group.addoption(
        "--flaky-baseline",
        metavar="JSON",
        help="Review known retry recoveries separately using a JSON list of pytest node IDs",
    )
    group.addoption(
        "--flaky-ci",
        action="store_true",
        help="Write CI artifacts and record separate CI history",
    )
    group.addoption(
        "--flaky-max-recovered",
        type=int,
        default=None,
        metavar="N",
        help="Fail if more than N tests recover in this CI run",
    )
    group.addoption(
        "--inspect-flaky",
        action="store_true",
        help="Save local history and build a report",
    )
    group.addoption(
        "--open-flaky", action="store_true", help="Also open the local report"
    )
    group.addoption(
        "--flaky-profile", default="local", help="Separate histories by environment"
    )


def pytest_configure(config):
    if hasattr(config, "workerinput") or config.option.collectonly:
        return
    ci = config.getoption("--flaky-ci")
    limit = config.getoption("--flaky-max-recovered")
    baseline = config.getoption("--flaky-baseline")
    known = []
    if baseline is not None:
        if not ci:
            raise pytest.UsageError("--flaky-baseline requires --flaky-ci")
        try:
            known = json.loads(Path(baseline).read_text(encoding="utf-8-sig"))
        except (ValueError, OSError) as exc:
            raise pytest.UsageError(f"Cannot read baseline: {exc}") from exc
        if not isinstance(known, list) or any(
            not isinstance(node, str) or not node.strip() for node in known
        ):
            raise pytest.UsageError("Expected a JSON array of nonempty node IDs")
    if limit is not None and (limit < 0 or not ci):
        raise pytest.UsageError(
            "--flaky-max-recovered requires --flaky-ci and a nonnegative integer"
        )
    if ci or config.getoption("--inspect-flaky") or config.getoption("--open-flaky"):
        profile = config.getoption("--flaky-profile")
        if not profile.replace("-", "").replace("_", "").isalnum():
            raise pytest.UsageError("Use letters, digits, - or _ in profile names")
        root = config.rootpath / ".flaky-inspector"
        config.pluginmanager.register(
            Recorder(
                root / "ci" / profile if ci else root / profile,
                config.getoption("--open-flaky") and not ci,
                ci,
                limit,
                frozenset(known),
            )
        )


class Recorder:
    def __init__(self, path, launch, ci, limit, known):
        self.known = known
        self.ci = ci
        self.limit = limit
        self.path = path
        self.launch = launch
        self.events = {}
        self.current = {}

    def pytest_runtest_logreport(self, report):
        key = report.nodeid
        if report.when == "setup":
            self.current[key] = None
        if report.failed or report.outcome == "rerun":
            reason = getattr(report.longrepr, "reprcrash", None)
            self.current[key] = [
                "F",
                category(reason.message if reason else str(report.longrepr)),
            ]
        elif report.skipped:
            if not self.current.get(key):
                self.current[key] = ["S", ""]
        elif report.when == "call" and not self.current.get(key):
            self.current[key] = ["P", ""]
        if report.when == "teardown" or report.outcome == "rerun":
            result = self.current.pop(key, None)
            if result:
                self.events.setdefault(key, []).append(result)

    def pytest_sessionfinish(self, session, exitstatus):
        if not self.events or exitstatus not in (0, 1):
            return
        terminal = session.config.pluginmanager.getplugin("terminalreporter")
        try:
            self.path.mkdir(parents=True, exist_ok=True)
            ignore = self.path.parent / ".gitignore"
            if not ignore.exists():
                ignore.write_text("*\n", encoding="utf-8")
            now = datetime.now(timezone.utc) if self.ci else datetime.now()
            stamp = now.strftime("%Y-%m-%d_%H-%M-%S_%f")
            file = self.path / f"{stamp}.json"
            file.write_text(json.dumps(self.events), encoding="utf-8")
            if self.ci:
                previous = [
                    p for p in sorted(self.path.glob("????-??-??_*.json")) if p != file
                ]
                if (
                    ci_report(
                        self.events, [*previous[-29:], file], self.limit, self.known
                    )
                    and not session.exitstatus
                ):
                    session.exitstatus = pytest.ExitCode.TESTS_FAILED
                for expired in previous[:-29]:
                    expired.unlink()
                return
            page = render(history(self.path), self.path)
            if terminal:
                terminal.write_line(f"Flaky Inspector  {page.as_uri()}")
            if self.launch:
                webbrowser.open(page.as_uri())
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            webbrowser.Error,
        ) as exc:
            if self.ci and not session.exitstatus:
                session.exitstatus = pytest.ExitCode.INTERNAL_ERROR
            if terminal:
                terminal.write_line(f"Flaky Inspector skipped report: {exc}")
