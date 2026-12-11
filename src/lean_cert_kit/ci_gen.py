"""GitHub Actions workflow generator for Lean 4 certificate repositories."""

from __future__ import annotations

from pathlib import Path
from lean_cert_kit.auditor import find_lean_root


def render_workflow_yaml(lean_subdir: str, test_exe: str | None = None) -> str:
    """Render a self-contained GitHub Actions workflow for Lean 4 hygiene & build."""
    cd_prefix = "" if lean_subdir in ("", ".") else f"{lean_subdir}/"
    working_dir = "." if lean_subdir in ("", ".") else lean_subdir
    exe_step = ""
    if test_exe:
        exe_step = f"""
      - name: Run Lean certificate tests
        working-directory: {working_dir}
        run: lake exe {test_exe}
"""

    return f"""name: Lean Certificate Gate

on:
  push:
    branches: [main, master]
  pull_request:

jobs:
  lean-cert:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install elan and pinned Lean toolchain
        shell: bash
        run: |
          curl -sSf https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain none
          echo "$HOME/.elan/bin" >> "$GITHUB_PATH"
          "$HOME/.elan/bin/elan" toolchain install "$(tr -d '[:space:]' < {cd_prefix}lean-toolchain)"

      - name: Static Lean hygiene gate (no sorry/admit/axiom/native_decide)
        working-directory: {working_dir}
        run: |
          python3 - << 'PY'
          import pathlib, re, sys
          bad = []
          skip = {{".lake", ".git", ".worktrees", "worktrees"}}
          def strip_cs(txt):
              out, i, n, depth, line_c, in_s = [], 0, len(txt), 0, False, False
              while i < n:
                  c, nxt = txt[i], txt[i+1] if i+1 < n else ""
                  if line_c:
                      if c == "\\n": line_c = False; out.append("\\n")
                      i += 1
                  elif depth > 0:
                      if c == "/" and nxt == "-": depth += 1; i += 2
                      elif c == "-" and nxt == "/": depth -= 1; i += 2
                      else: out.append("\\n" if c == "\\n" else " "); i += 1
                  elif in_s:
                      if c == "\\\\" and i+1 < n: out.append("\\n" if nxt == "\\n" else " "); i += 2
                      elif c == '"': in_s = False; out.append(" "); i += 1
                      else: out.append("\\n" if c == "\\n" else " "); i += 1
                  else:
                      if c == "-" and nxt == "-": line_c = True; i += 2
                      elif c == "/" and nxt == "-": depth = 1; i += 2
                      elif c == '"': in_s = True; out.append(" "); i += 1
                      else: out.append(c); i += 1
              return "".join(out)
          for p in sorted(pathlib.Path(".").rglob("*.lean")):
              if any(part in skip for part in p.parts) or p.name == "lakefile.lean":
                  continue
              s = strip_cs(p.read_text(encoding="utf-8", errors="ignore"))
              for kw in ("sorry", "admit", "native_decide", "unsafe"):
                  if re.search(rf"\\b{{kw}}\\b", s):
                      bad.append((str(p), kw))
              if re.search(r"(?m)^[ \\t]*(?:private[ \\t]+|protected[ \\t]+)?axiom\\b", s):
                  bad.append((str(p), "axiom"))
          if bad:
              print("Lean hygiene failures:", bad)
              sys.exit(1)
          print("Static Lean hygiene gate: PASS")
          PY

      - name: Build Lean 4 certificates
        working-directory: {working_dir}
        run: lake build
{exe_step}"""


def write_workflow(repo_root: Path, test_exe: str | None = None, overwrite: bool = False) -> Path:
    """Detect the Lean root inside `repo_root` and write `.github/workflows/lean-cert.yml`."""
    repo_root = repo_root.resolve()
    lean_root = find_lean_root(repo_root)
    rel = lean_root.relative_to(repo_root).as_posix()
    wf_dir = repo_root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    wf_path = wf_dir / "lean-cert.yml"
    if wf_path.exists() and not overwrite:
        raise FileExistsError(f"Workflow already exists: {wf_path}")
    wf_path.write_text(render_workflow_yaml(rel, test_exe=test_exe), encoding="utf-8")
    return wf_path
