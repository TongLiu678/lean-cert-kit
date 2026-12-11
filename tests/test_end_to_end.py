import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_end_to_end_demo_passes(tmp_path: Path):
    demo = REPO_ROOT / "examples" / "python_to_lean_gate" / "run_demo.py"
    res = subprocess.run(
        [sys.executable, str(demo)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["valid_certificate"]["status"] == "PASS"
    assert payload["valid_certificate"]["build_passed"] is True
    assert payload["forged_certificate"]["status"] == "FAIL"
    assert set(payload["forged_certificate"]["rejected_tokens"]) == {"sorry", "native_decide"}


def test_fleet_audit_cli_json():
    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "lean_cert_kit.cli",
            "fleet-audit",
            str(REPO_ROOT),
            "--format",
            "json",
        ],
        cwd=str(REPO_ROOT),
        env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(REPO_ROOT / "src")},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, res.stderr
    rows = json.loads(res.stdout)
    assert len(rows) == 1
    assert rows[0]["name"] == "lean-cert-kit"
    assert rows[0]["status"] == "PASS"
    assert rows[0]["has_ci"] is True
