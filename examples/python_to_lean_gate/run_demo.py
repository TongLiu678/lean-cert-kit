#!/usr/bin/env python3
"""End-to-end demo: Python witness -> Lean 4 kernel gate -> JSON receipt."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from lean_cert_kit.auditor import audit_project  # noqa: E402


VALID_CERT_LEAN = """/-
Demo proof-carrying certificate generated from Python witness data.
-/

namespace DemoCert

def witnessValue : Nat := 42
def upperBound : Nat := 64

theorem witness_within_bound : witnessValue ≤ upperBound := by
  decide

end DemoCert
"""

FORGED_CERT_LEAN = """namespace DemoCert

theorem forged_claim : 1 = 2 := by
  sorry

theorem opaque_native : 2 + 2 = 4 := by
  native_decide

end DemoCert
"""


def _write_demo_project(root: Path, cert_src: str) -> None:
    (root / "lean-toolchain").write_text("leanprover/lean4:v4.31.0\n", encoding="utf-8")
    (root / "lakefile.toml").write_text(
        'name = "demo_cert"\nversion = "0.1.0"\ndefaultTargets = ["DemoCert"]\n\n'
        '[[lean_lib]]\nname = "DemoCert"\n\n[leanOptions]\nwarningAsError = true\n',
        encoding="utf-8",
    )
    (root / "lake-manifest.json").write_text(
        '{"version": "1.1.0", "packagesDir": ".lake/packages", "packages": [], "name": "demo_cert", "lakeDir": ".lake"}\n',
        encoding="utf-8",
    )
    (root / "DemoCert.lean").write_text(cert_src, encoding="utf-8")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="lean_cert_kit_demo_"))
    try:
        good_dir = tmp / "good"
        good_dir.mkdir()
        _write_demo_project(good_dir, VALID_CERT_LEAN)
        good_report = audit_project(
            good_dir,
            run_build=True,
            axiom_specs=["DemoCert:DemoCert.witness_within_bound"],
        )
        assert good_report["status"] == "PASS", good_report

        bad_dir = tmp / "forged"
        bad_dir.mkdir()
        _write_demo_project(bad_dir, FORGED_CERT_LEAN)
        bad_report = audit_project(bad_dir, run_build=False)
        assert bad_report["status"] == "FAIL", bad_report
        bad_tokens = [f["token"] for f in bad_report["findings"]]
        assert "sorry" in bad_tokens and "native_decide" in bad_tokens, bad_report

        summary = {
            "demo": "python_to_lean_gate",
            "valid_certificate": {
                "status": good_report["status"],
                "build_passed": good_report["build"]["passed"],
                "axioms": good_report["axioms"],
            },
            "forged_certificate": {
                "status": bad_report["status"],
                "rejected_tokens": bad_tokens,
                "error_count": bad_report["error_count"],
            },
        }
        print(json.dumps(summary, indent=2))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
