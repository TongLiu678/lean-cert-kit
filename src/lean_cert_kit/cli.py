"""Command-line interface for lean-cert-kit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from lean_cert_kit.auditor import audit_project
from lean_cert_kit.ci_gen import write_workflow
from lean_cert_kit.fleet import audit_fleet, format_fleet_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lean-cert-kit",
        description="Lean 4 certificate hygiene, axiom verification, and GitHub CI kit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Audit a Lean 4 certificate project.")
    p_audit.add_argument("target", type=Path, help="Project root or Lean package directory.")
    p_audit.add_argument("--build", action="store_true", help="Run `lake build`.")
    p_audit.add_argument(
        "--axioms",
        nargs="*",
        default=None,
        help="Optional Module:Decl specs to verify via `#print axioms`.",
    )
    p_audit.add_argument("--json-out", type=Path, default=None, help="Write JSON receipt to file.")

    p_ci = sub.add_parser("init-ci", help="Generate .github/workflows/lean-cert.yml.")
    p_ci.add_argument("repo", type=Path, help="Repository root.")
    p_ci.add_argument("--test-exe", default=None, help="Optional `lake exe <name>` target.")
    p_ci.add_argument("--overwrite", action="store_true", help="Overwrite existing workflow.")

    p_fleet = sub.add_parser("fleet-audit", help="Audit multiple Lean projects at once.")
    p_fleet.add_argument("targets", nargs="+", type=Path, help="List of project directories.")
    p_fleet.add_argument("--format", choices=("markdown", "json"), default="markdown")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "audit":
        report = audit_project(
            args.target,
            run_build=args.build,
            axiom_specs=args.axioms,
        )
        payload = json.dumps(report, indent=2, ensure_ascii=False)
        if args.json_out:
            args.json_out.write_text(payload + "\n", encoding="utf-8")
        print(payload)
        return 0 if report["status"] == "PASS" else 1

    if args.command == "init-ci":
        wf = write_workflow(args.repo, test_exe=args.test_exe, overwrite=args.overwrite)
        print(f"Wrote {wf}")
        return 0

    if args.command == "fleet-audit":
        rows = audit_fleet(args.targets)
        if args.format == "json":
            print(json.dumps(rows, indent=2, ensure_ascii=False))
        else:
            print(format_fleet_markdown(rows))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
