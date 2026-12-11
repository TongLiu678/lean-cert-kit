"""Multi-repository Lean portfolio health & git-hygiene auditing."""

from __future__ import annotations

from pathlib import Path
import subprocess

from lean_cert_kit.auditor import audit_project


def _git_info(repo_root: Path) -> dict:
    if not (repo_root / ".git").exists():
        return {"is_git": False, "remotes": 0, "dirty": 0, "worktrees": 0}
    try:
        rem = subprocess.check_output(
            ["git", "-C", str(repo_root), "remote"], stderr=subprocess.DEVNULL
        ).decode().splitlines()
        st = subprocess.check_output(
            ["git", "-C", str(repo_root), "status", "--porcelain"], stderr=subprocess.DEVNULL
        ).decode().splitlines()
        wt = subprocess.check_output(
            ["git", "-C", str(repo_root), "worktree", "list"], stderr=subprocess.DEVNULL
        ).decode().splitlines()
        return {
            "is_git": True,
            "remotes": len(rem),
            "dirty": len(st),
            "worktrees": len(wt),
        }
    except subprocess.SubprocessError:
        return {"is_git": True, "remotes": -1, "dirty": -1, "worktrees": -1}


def audit_fleet(paths: list[Path]) -> list[dict]:
    """Audit a collection of Lean project directories without building."""
    rows: list[dict] = []
    for p in paths:
        git = _git_info(p)
        has_ci = (p / ".github" / "workflows").exists()
        try:
            report = audit_project(p, run_build=False)
            rows.append(
                {
                    "name": p.name,
                    "path": str(p),
                    "status": report["status"],
                    "toolchain": report["toolchain"] or "-",
                    "files": report["file_count"],
                    "loc": report["loc"],
                    "theorems": report["theorem_count"],
                    "hygiene_errors": report["error_count"],
                    "warning_as_error": report["warning_as_error"],
                    "has_ci": has_ci,
                    **git,
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "name": p.name,
                    "path": str(p),
                    "status": "ERROR",
                    "error": str(exc),
                    "has_ci": has_ci,
                    **git,
                }
            )
    return rows


def format_fleet_markdown(rows: list[dict]) -> str:
    """Render fleet audit rows as a Markdown table."""
    lines = [
        "| Project | Status | Toolchain | Files | LOC | Theorems | Hygiene Err | CI | Remotes | Dirty | Worktrees |",
        "|---|---|---|---:|---:|---:|---:|:---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['name']}` | {r.get('status','-')} | `{r.get('toolchain','-')}` | "
            f"{r.get('files',0)} | {r.get('loc',0)} | {r.get('theorems',0)} | "
            f"{r.get('hygiene_errors','-')} | {'yes' if r.get('has_ci') else 'no'} | "
            f"{r.get('remotes',0)} | {r.get('dirty',0)} | {r.get('worktrees',0)} |"
        )
    return "\n".join(lines)
