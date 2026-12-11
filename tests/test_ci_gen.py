from pathlib import Path
from lean_cert_kit.ci_gen import render_workflow_yaml, write_workflow


def test_render_workflow_subdir_and_exe():
    yml = render_workflow_yaml("formal/lean4", test_exe="kudacert_tests")
    assert "working-directory: formal/lean4" in yml
    assert "formal/lean4/lean-toolchain" in yml
    assert "run: lake exe kudacert_tests" in yml


def test_write_workflow(tmp_path: Path):
    lean_dir = tmp_path / "formal" / "lean4"
    lean_dir.mkdir(parents=True)
    (lean_dir / "lean-toolchain").write_text("leanprover/lean4:v4.31.0\n", encoding="utf-8")
    (lean_dir / "lakefile.toml").write_text('name = "demo"\n', encoding="utf-8")
    wf = write_workflow(tmp_path)
    assert wf == tmp_path / ".github" / "workflows" / "lean-cert.yml"
    assert wf.exists()
