import argparse
import json
import webbrowser
from pathlib import Path

from .core import read_run, summarize


def history(folder):
    return sorted(folder.glob("????-??-??_*.json"))[-30:]


def render(paths, out):
    if not paths:
        raise ValueError("No runs. Start with pytest --inspect-flaky")
    if (
        len({p.resolve() for p in paths}) != len(paths)
        or len({p.is_file() for p in paths}) > 1
    ):
        raise ValueError("Use distinct runs of one format")
    rows = summarize([read_run(p) for p in paths])
    payload = json.dumps({"labels": [p.name for p in paths], "tests": rows}, indent=2)
    out.mkdir(parents=True, exist_ok=True)
    page = out / "index.html"
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    page.write_text(
        template.replace("__DATA__", payload.replace("<", r"\u003c")), encoding="utf-8"
    )
    return page.resolve()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Review local history or Allure directories, oldest first."
    )
    parser.add_argument("inputs", nargs="*", type=Path)
    parser.add_argument("--profile", default="local")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args(argv)
    if not args.profile.replace("-", "").replace("_", "").isalnum():
        parser.error("Invalid profile")
    folder = Path(".flaky-inspector") / args.profile
    try:
        page = render(
            args.inputs or history(folder),
            args.output or (Path("inspection") if args.inputs else folder),
        )
        print(page.as_uri())
        if args.open:
            webbrowser.open(page.as_uri())
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        webbrowser.Error,
    ) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
