import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml


def run(folder, case, *flags, expected=0):
    (folder / "test_sample.py").write_text(case, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--flaky-ci", *flags],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == expected, result.stdout + result.stderr
    if expected in (0, 1):
        output = folder / "flaky-report"
        assert (output / "index.html").is_file()
        return json.loads((output / "summary.json").read_text(encoding="utf-8"))
    return None


RETRY = """n=0
def test_once():
    global n
    n+=1
    assert n>1
"""


def test_gate_and_history(tmp_path):
    args = ["--reruns", "1", "--flaky-max-recovered", "0"]
    summary = run(tmp_path, RETRY, *args, expected=1)
    assert (
        summary["limit_exceeded"]
        and summary["recovered"] == 1
        and summary["failed"] == 0
    )
    second = run(tmp_path, "def test_once(): pass", *args)
    assert second["history_runs"] == 2 and second["recovered"] == 0
    assert (
        run(tmp_path, RETRY, "--reruns=1", "--flaky-profile=stage")["history_runs"] == 1
    )


def test_parallel(tmp_path):
    summary = run(
        tmp_path,
        RETRY + "\ndef test_ok(): pass",
        "--reruns=1",
        "--flaky-max-recovered=1",
        "-n",
        "2",
        "--junitxml=junit.xml",
        "--alluredir=allure",
    )
    assert summary["recovered"] == 1 and summary["passed"] == 2
    assert (tmp_path / "junit.xml").is_file()
    assert list((tmp_path / "allure").glob("*-result.json"))


def test_failed(tmp_path):
    summary = run(
        tmp_path,
        "def test_fails(): assert False",
        "--flaky-max-recovered=10",
        expected=1,
    )
    assert summary["failed"] == 1 and not summary["limit_exceeded"]


@pytest.mark.parametrize(
    ("code", "source", "flags"),
    [(5, "", []), (2, "def syntax(", []), (4, "", ["--flaky-max-recovered=-1"])],
)
def test_exit_codes(tmp_path, code, source, flags):
    run(tmp_path, source, *flags, expected=code)


def test_gitlab():
    config = yaml.safe_load(
        (Path(__file__).parents[1] / "gitlab-ci.example.yml").read_text(
            encoding="utf-8"
        )
    )
    job = config["pytest-inspector"]
    assert job["artifacts"]["when"] == "always"
    assert job["cache"]["when"] == "always"
    assert all(isinstance(line, str) for line in job["script"])


def test_baseline(tmp_path):
    known = "test_sample.py::test_once"
    args = ["--reruns=1", "--flaky-max-recovered=0", "--flaky-baseline=known.json"]
    (tmp_path / "known.json").write_text(json.dumps([known, "other"]))
    result = run(tmp_path, RETRY, *args)
    assert result["known_recovered_tests"] == [known]
    assert result["baseline_not_run"] == ["other"]
    assert json.loads((tmp_path / "flaky-report/recovered.json").read_text()) == [known]
    assert run(tmp_path, RETRY.replace("test_once", "test_new"), *args, expected=1)[
        "new_recovered_tests"
    ] == ["test_sample.py::test_new"]
    assert run(tmp_path, "def test_once(): pass", *args)[
        "baseline_passed_without_retry"
    ] == [known]
    assert (
        run(tmp_path, "def test_once(): assert False", *args, expected=1)["failed"] == 1
    )


@pytest.mark.parametrize("data", ["{}", '[""]', "[123]", "bad"])
def test_bad_baseline(tmp_path, data):
    (tmp_path / "known.json").write_text(data)
    run(tmp_path, "def test_ok(): pass", "--flaky-baseline=known.json", expected=4)
