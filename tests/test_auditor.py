from pathlib import Path
from lean_cert_kit.auditor import audit_project

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_audit_self_static_and_axioms():
    # Static + axiom probe (using already-built LeanCertKit)
    report = audit_project(
        REPO_ROOT,
        run_build=False,
        axiom_specs=[
            "LeanCertKit.Core:LeanCertKit.sound_of_check_ok",
            "LeanCertKit.Core:LeanCertKit.seqCompose_sound",
        ],
    )
    assert report["status"] == "PASS"
    assert report["error_count"] == 0
    assert report["warning_as_error"] is True
    assert report["toolchain"] == "leanprover/lean4:v4.31.0"
    assert len(report["axioms"]) == 2
    assert all(ax["passed"] for ax in report["axioms"])


def test_audit_rejects_sorry_in_temp_project(tmp_path: Path):
    (tmp_path / "lean-toolchain").write_text("leanprover/lean4:v4.31.0\n", encoding="utf-8")
    (tmp_path / "lakefile.toml").write_text(
        'name = "bad"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    (tmp_path / "Bad.lean").write_text(
        "theorem oops : False := by sorry\n", encoding="utf-8"
    )
    report = audit_project(tmp_path, run_build=False)
    assert report["status"] == "FAIL"
    assert report["error_count"] == 1
    assert report["findings"][0]["token"] == "sorry"
