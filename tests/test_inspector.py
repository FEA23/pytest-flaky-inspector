import json
import subprocess
import sys

import pytest

from pytest_flaky_inspector.cli import history, main, render
from pytest_flaky_inspector.core import category, read_run, summarize
from pytest_flaky_inspector.repeat import main as repeat


@pytest.mark.parametrize(
    "runs,kind,changes,recovered",
    [
        (["P", "-", "S", "F"], "Mixed", 1, 0),
        (["FFP", "P", "F"], "Recovered", 1, 1),
        (["F", "F"], "Failed only", 0, 0),
        (["P", "S"], "Passed only", 0, 0),
        (["S"], "Skipped", 0, 0),
    ],
)
def test_summary(runs, kind, changes, recovered):
    (row,) = summarize(
        [{} if s == "-" else {"a": ("a", [[c, ""] for c in s])} for s in runs]
    )
    assert (row["kind"], row["changes"], row["recovered"]) == (kind, changes, recovered)
    assert row["history"] == runs


@pytest.mark.parametrize(
    "message,group",
    [
        ("TimeoutError", "Timeout"),
        ("ConnectionError", "Network"),
        ("assert 1", "Assertion"),
        ("KeyError", "Lookup"),
        ("ValidationError", "Validation"),
        ("Oops", "Other"),
    ],
)
def test_errors(message, group):
    assert category(message) == group


def test_allure(tmp_path):
    for i, (status, start, key) in enumerate(
        [("passed", 20, "x"), ("broken", 10, "x"), ("skipped", 10, "y")]
    ):
        (tmp_path / f"{i}-result.json").write_text(
            json.dumps(
                {"historyId": key, "status": status, "start": start, "name": "case"}
            )
        )
    result = read_run(tmp_path)
    assert result["x"][1] == [["F", "Other"], ["P", ""]]
    assert len(result) == 2


def test_escape(tmp_path):
    path = tmp_path / "test.json"
    path.write_text(json.dumps({"</script><img>": [["P", ""]]}))
    assert "</script><img>" not in render([path], tmp_path).read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        render([path, path], tmp_path)


def test_empty(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main([str(tmp_path)])
    assert exc.value.code == 2


def test_limit(tmp_path):
    for n in range(31):
        (tmp_path / f"2027-01-01_{n:02}.json").touch()
    assert len(history(tmp_path)) == 30


def test_real_run(tmp_path):
    (tmp_path / "test_example.py").write_text("""
import pytest
n=0
def test_retry():
    global n
    n+=1
    assert n>1

@pytest.fixture
def cleanup():
    yield
    raise TimeoutError()

def test_cleanup(cleanup):
    pass

@pytest.mark.skip
def test_skip():
    pass
""")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--inspect-flaky",
            "--reruns",
            "1",
            "--alluredir",
            "allure",
        ],
        cwd=tmp_path,
        check=False,
    )
    assert result.returncode == 1
    folder = tmp_path / ".flaky-inspector/local"
    run = read_run(history(folder)[0])
    assert run["test_example.py::test_retry"][1] == [["F", "Assertion"], ["P", ""]]
    assert run["test_example.py::test_cleanup"][1] == [
        ["F", "Timeout"],
        ["F", "Timeout"],
    ]
    assert run["test_example.py::test_skip"][1] == [["S", ""]]
    assert (folder / "index.html").exists()
    assert list((tmp_path / "allure").glob("*-result.json"))


def test_repeat(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "test_ok.py").write_text("def test_ok(): pass")
    monkeypatch.setattr(sys, "argv", ["flaky-repeat", "2", "test_ok.py"])
    assert repeat() == 0
    assert len(history(tmp_path / ".flaky-inspector/repeat")) == 2
