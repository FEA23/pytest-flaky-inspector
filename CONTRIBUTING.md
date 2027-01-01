# Contributing

Start with a small example that reproduces your problem. Include your pytest version, the exact command, and whether retries or xdist workers were enabled. Substitute synthetic test data before sharing anything.

From a checkout with a fresh virtual environment run

```sh
python -m pip install -e ".[test]"
python -m pytest -q
ruff check .
```

For changes to counting rules, add a test covering attempts, final outcomes and exit status. Keep the report offline and verify that untrusted labels render as text. For CLI changes update the English and Russian guides. Use a focused pull request with reproduction steps and the test results.

For security concerns, use GitHub private vulnerability reporting if enabled. Otherwise open an issue asking for a private channel without disclosing sensitive details.
