"""Project auditing, optional `lake build`, and `#print axioms` verification."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from lean_cert_kit.scanner import Finding, iter_lean_files, scan_lean_text

STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
_AXIOM_LINE_RE = re.compile(r"^'([^']+)' depends on axioms: \[([^\]]*)\]$")
_NO_AXIOM_RE = re.compile(r"^'([^']+)' does not depend on any axioms$")


@dataclass(frozen=True)
class AxiomResult:
    """Axiom verification result for a single Lean declaration."""

    module: str
    declaration: str
    axioms: list[str]
    non_standard: list[str]
    passed: bool

    def to_dict(self) -> dict:
        return asdict(self)


def find_lean_root(target: Path) -> Path:
    """Resolve the Lean package root (`<dir>` or `<dir>/formal/lean4` or `<dir>/lean`)."""
    target = target.resolve()
    candidates = [
        target,
        target / "formal" / "lean4",
        target / "formal",
        target / "lean",
    ]
    for cand in candidates:
        if any((cand / m).exists() for m in ("lean-toolchain", "lakefile.toml", "lakefile.lean")):
            return cand
    raise FileNotFoundError(
        f"No lean-toolchain or lakefile.(toml|lean) found under {target}"
    )


def resolve_lake_bin() -> str:
    """Locate `lake` executable on PATH or under `~/.elan/bin`."""
    found = shutil.which("lake")
    if found:
        return found
    elan_lake = Path.home() / ".elan" / "bin" / "lake"
    if elan_lake.exists():
        return str(elan_lake)
    raise FileNotFoundError("Could not locate `lake` on PATH or ~/.elan/bin/lake")


def _check_warning_as_error(lean_root: Path) -> bool | None:
    toml_path = lean_root / "lakefile.toml"
    if toml_path.exists():
        txt = toml_path.read_text(encoding="utf-8", errors="ignore")
        return bool(re.search(r"warningAsError\s*=\s*true", txt))
    return None


def verify_axioms(
    lean_root: Path,
    targets: list[str],
    lake_bin: str,
    timeout_s: int = 180,
) -> tuple[bool, list[AxiomResult], str]:
    """Run `#print axioms` via `lake env lean` on `Module:Decl` specs."""
    parsed: list[tuple[str, str]] = []
    imports: list[str] = []
    seen_imports: set[str] = set()
    for spec in targets:
        if ":" not in spec:
            raise ValueError(f"Expected Module:Declaration spec, got {spec!r}")
        mod, decl = spec.split(":", 1)
        parsed.append((mod, decl))
        if mod not in seen_imports:
            seen_imports.add(mod)
            imports.append(mod)

    probe_lines = [f"import {m}" for m in imports] + [""]
    for _, decl in parsed:
        probe_lines.append(f"#print axioms {decl}")
    probe_src = "\n".join(probe_lines) + "\n"

    fd, probe_name = tempfile.mkstemp(prefix="lean_cert_axioms_", suffix=".lean")
    os.close(fd)
    probe_path = Path(probe_name)
    try:
        probe_path.write_text(probe_src, encoding="utf-8")
        proc = subprocess.run(
            [lake_bin, "env", "lean", str(probe_path)],
            cwd=str(lean_root),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    finally:
        probe_path.unlink(missing_ok=True)

    output = (proc.stdout + "\n" + proc.stderr).strip()
    axiom_map: dict[str, list[str]] = {}
    for line in output.splitlines():
        s = line.strip()
        m_ax = _AXIOM_LINE_RE.match(s)
        if m_ax:
            axs = [a.strip() for a in m_ax.group(2).split(",") if a.strip()]
            axiom_map[m_ax.group(1)] = axs
            continue
        m_none = _NO_AXIOM_RE.match(s)
        if m_none:
            axiom_map[m_none.group(1)] = []

    results: list[AxiomResult] = []
    all_ok = proc.returncode == 0
    for mod, decl in parsed:
        if decl not in axiom_map:
            results.append(AxiomResult(mod, decl, [], ["<missing-output>"], False))
            all_ok = False
        else:
            axs = axiom_map[decl]
            bad = [a for a in axs if a not in STANDARD_AXIOMS]
            passed = proc.returncode == 0 and len(bad) == 0
            if not passed:
                all_ok = False
            results.append(AxiomResult(mod, decl, axs, bad, passed))

    return all_ok, results, output


def audit_project(
    target: Path,
    *,
    run_build: bool = False,
    axiom_specs: list[str] | None = None,
    timeout_s: int = 300,
) -> dict:
    """Audit a Lean 4 project and return a structured JSON-serializable receipt."""
    lean_root = find_lean_root(target)
    tc_path = lean_root / "lean-toolchain"
    toolchain = tc_path.read_text(encoding="utf-8").strip() if tc_path.exists() else None
    has_manifest = (lean_root / "lake-manifest.json").exists()
    warning_as_error = _check_warning_as_error(lean_root)

    files = iter_lean_files(lean_root)
    all_findings: list[Finding] = []
    total_loc = 0
    total_theorems = 0
    sha_manifest: dict[str, str] = {}

    for fp in files:
        rel = fp.relative_to(lean_root).as_posix()
        raw_bytes = fp.read_bytes()
        sha_manifest[rel] = hashlib.sha256(raw_bytes).hexdigest()
        findings, loc, thms = scan_lean_text(raw_bytes.decode("utf-8", errors="ignore"), rel)
        all_findings.extend(findings)
        total_loc += loc
        total_theorems += thms

    build_info: dict | None = None
    build_ok = True
    if run_build:
        lake_bin = resolve_lake_bin()
        t0 = time.monotonic()
        proc = subprocess.run(
            [lake_bin, "build"],
            cwd=str(lean_root),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        elapsed = round(time.monotonic() - t0, 3)
        build_ok = proc.returncode == 0
        build_info = {
            "passed": build_ok,
            "exit_code": proc.returncode,
            "elapsed_seconds": elapsed,
            "output_tail": (proc.stdout + "\n" + proc.stderr).strip().splitlines()[-15:],
        }

    axiom_info: list[dict] | None = None
    axioms_ok = True
    if axiom_specs:
        lake_bin = resolve_lake_bin()
        axioms_ok, ax_results, _ = verify_axioms(lean_root, axiom_specs, lake_bin, timeout_s=timeout_s)
        axiom_info = [r.to_dict() for r in ax_results]

    passed = (len(all_findings) == 0) and build_ok and axioms_ok and (toolchain is not None)
    return {
        "status": "PASS" if passed else "FAIL",
        "lean_root": str(lean_root),
        "toolchain": toolchain,
        "has_manifest": has_manifest,
        "warning_as_error": warning_as_error,
        "file_count": len(files),
        "loc": total_loc,
        "theorem_count": total_theorems,
        "error_count": len(all_findings),
        "findings": [f.to_dict() for f in all_findings],
        "build": build_info,
        "axioms": axiom_info,
        "sha256_manifest": sha_manifest,
    }
