from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .engine import DEFAULT_CATALOG, load_catalog, validate_file
from .report import to_json, to_markdown, to_text

FORMATTERS = {"text": to_text, "json": to_json, "markdown": to_markdown}


def collect_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(p.glob("*.yaml")) + sorted(p.glob("*.yml"))
        else:
            files.append(p)
    return files


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="proto-validate",
        description="Validate prototype vehicle build configurations before they go to the workshop.",
    )
    parser.add_argument("paths", nargs="+", help="config files or directories with *.yaml")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="reference catalog YAML")
    parser.add_argument("--format", choices=FORMATTERS, default="text")
    parser.add_argument("-o", "--output", help="write report to file instead of stdout")
    parser.add_argument(
        "--strict", action="store_true", help="treat warnings as errors for the exit code",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    catalog = load_catalog(args.catalog)

    files = collect_files(args.paths)
    if not files:
        print("no configuration files found", file=sys.stderr)
        return 2

    results = [validate_file(f, catalog) for f in files]
    report = FORMATTERS[args.format](results)

    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
    else:
        print(report)

    failed = any(not r.is_valid for r in results)
    if args.strict:
        failed = failed or any(r.warnings for r in results)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
