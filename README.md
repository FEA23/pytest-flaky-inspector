# pytest-flaky-inspector

[Русское руководство](https://github.com/FEA23/pytest-flaky-inspector/blob/main/GUIDE_RU.md) · [Contributing](https://github.com/FEA23/pytest-flaky-inspector/blob/main/CONTRIBUTING.md) · [MIT](https://github.com/FEA23/pytest-flaky-inspector/blob/main/LICENSE)

A green test run can hide a failed first attempt. Track those recoveries in pytest, compare them against a reviewed list, and fail CI only when the number of unlisted recoveries exceeds your budget. A final test failure still fails the job.

## Install from GitHub

Python 3.10+ and pytest 8+. Install into your test environment. The plugin stays idle until you opt in.

```sh
python -m pip install https://github.com/FEA23/pytest-flaky-inspector/releases/download/v0.3.0/pytest_flaky_inspector-0.3.0-py3-none-any.whl
python -m pytest --open-flaky
```

The first invocation records a snapshot. Run the same tests again to compare outcomes. To inspect retries, use your existing retry settings or install pytest-rerunfailures and pass `--reruns 1` for tests that are safe to repeat.

[See a sample report](https://github.com/FEA23/pytest-flaky-inspector/blob/main/examples/report.html) · [Send feedback](https://github.com/FEA23/pytest-flaky-inspector/issues/new?template=bug.md)

Download the standalone HTML example and open it locally. All sample results are synthetic. If you try the plugin, a useful first report includes your pytest version, the expected attempt sequence and the sequence shown.

## Try it in a fresh virtual environment

From the repository root, run the synthetic example. It includes a test that intentionally fails once, a stable test and a skip.

```sh
python -m pip install -e ".[test]"
python -m pytest examples/demo.py --reruns 1 --flaky-ci --flaky-max-recovered 0
```

Expect exit code **1** because one retry recovered. Inspect `flaky-report/index.html` in your browser. Now explicitly acknowledge that single recovery.

```sh
python -m pytest examples/demo.py --reruns 1 --flaky-ci --flaky-max-recovered 0 --flaky-baseline examples/known.json
```

Expect exit code **0**, two passes including one recovery, and one skip. The report still counts every attempt.

| File in flaky-report | Purpose |
| --- | --- |
| index.html | Search and filter up to 30 snapshots offline |
| summary.json | Inspect current counts, threshold status, known and new recoveries |
| recovered.json | Review exact pytest node IDs before copying accepted entries into a separate baseline |

Use a JSON array of strings for the baseline. An absent baseline treats all recoveries as new. Do not refresh it automatically. Parameter IDs must match exactly. A missing test is recorded separately from a test that passed without retry. A single clean run cannot establish that a defect has been fixed.

Local and CI pytest history with a self-contained, English and Russian HTML report.
No service, database, external scripts or CI setup required. Python 3.10+ and pytest 8+.
See [Russian guide](https://github.com/FEA23/pytest-flaky-inspector/blob/main/GUIDE_RU.md).

## Quick start

Install the wheel into the same virtual environment as pytest, or run `python -m pip install .` from this source directory. In your test project run:

```sh
python -m pytest --open-flaky
python -m pytest --inspect-flaky --flaky-profile dev
flaky-inspector --profile dev --open
flaky-repeat 5 tests/test_api.py::test_status --open
```

The plugin is opt-in. The first flag records and opens a report. The second just records and renders. Use PyCharm's pytest additional arguments for the same flags. Run the viewer from pytest's root directory. A browser with JavaScript enabled is required for filtering.

## Reproduce a failure

flaky-repeat runs a path or node ID 1–30 times in new Python processes, using the repeat profile by default. Pass extra pytest options after a double dash. Only repeat tests whose side effects are safe. Exit code 1 means at least one run failed. Collection and infrastructure errors stop the loop. Each run uses the project's normal pytest configuration. For within-run retries install pytest-rerunfailures and pass `--reruns 2` to pytest.

## Interpretation and limitations

Each cell represents one invocation. P means passed, F failed or broken, S skipped (including xfail), - absent. FP means a failed attempt followed by success. Recovered takes priority over changes between runs. Failure counts use final outcomes, excluding skips and absences. Error groups count individual attempts using message keywords. They are hints. Changes in code, fixtures, parameters or environment can also explain different results. A single failure is insufficient evidence of flakiness.

Use stable pytest parameter IDs. Keep profiles separate per branch and environment. Each node ID is assumed to represent one test per run plus retries. Avoid concurrent writers to the same profile. The latest 30 completed snapshots are shown. Older files remain available until deleted. Reports and snapshots can contain sensitive node IDs, including parameter values. Avoid secrets in IDs. The plugin does not store raw exception traces. It creates a local .gitignore under .flaky-inspector. Check ignored files before sharing.

## Existing Allure data

```sh
flaky-inspector results/first results/second --open -o inspection
```

Pass distinct Allure 2 result directories oldest first, one clean directory per run. Results use historyId, falling back to name and parameters. Same-ID results within one directory are treated as attempts ordered by start and stop times. Tied timestamps are rejected. Keep this output private. The viewer overwrites index.html in the chosen output directory. You can also pass a list of snapshot JSON files of one format.

## Development

```sh
python -m pip install -e . pytest-rerunfailures allure-pytest pytest-xdist pyyaml ruff
python -m pytest -q
ruff check .
```

## GitLab CI

See [gitlab-ci.example.yml](https://github.com/FEA23/pytest-flaky-inspector/blob/main/gitlab-ci.example.yml) for a consumer job. Install the wheel in the pytest environment, run from the project root and add `--flaky-ci --flaky-profile stage` to the existing invocation. The CI mode never opens a browser. Archive flaky-report/ even on failures. Cache .flaky-inspector/ci/ separately by branch, environment and suite. Run one pytest invocation per job. Shared caches need serialized writers. A missing cache starts fresh.

The report shows up to 30 runs. summary.json describes the current run. Recovered tests are a subset of passed tests. Optional `--flaky-max-recovered N` returns 1 when more than N distinct tests outside the optional baseline fail then pass within this invocation. Retries are never enabled automatically. Normal pytest failures keep their original exit status. CI report errors fail an otherwise successful run with code 3. Empty runs, interruptions and collection errors may produce no report. Use a clean workspace per job.
