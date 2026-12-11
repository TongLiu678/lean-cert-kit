"""State-machine Lean 4 lexer and static hygiene scanner."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re

FORBIDDEN_WORD_TOKENS = ("sorry", "admit", "native_decide", "unsafe")
FORBIDDEN_DECL_TOKENS = ("axiom",)
FORBIDDEN_ATTR_TOKENS = ("implemented_by", "extern")

_WORD_PATTERNS = {
    tok: re.compile(rf"\b{re.escape(tok)}\b") for tok in FORBIDDEN_WORD_TOKENS
}
_DECL_PATTERNS = {
    tok: re.compile(rf"(?m)^[ \t]*(?:private[ \t]+|protected[ \t]+)?{re.escape(tok)}\b")
    for tok in FORBIDDEN_DECL_TOKENS
}
_ATTR_PATTERNS = {
    tok: re.compile(rf"@\[[^\]]*\b{re.escape(tok)}\b[^\]]*\]")
    for tok in FORBIDDEN_ATTR_TOKENS
}
_THEOREM_RE = re.compile(
    r"(?m)^[ \t]*(?:private[ \t]+|protected[ \t]+)?(?:theorem|lemma)\b"
)


@dataclass(frozen=True)
class Finding:
    """A single static hygiene violation in a Lean source file."""

    path: str
    line: int
    token: str
    snippet: str

    def to_dict(self) -> dict:
        return asdict(self)


def strip_lean_comments_and_strings(text: str) -> str:
    """Replace Lean comments (including nested `/- ... -/`) and string/char literals
    with spaces while preserving newline positions so line numbers stay exact."""
    out: list[str] = []
    i = 0
    n = len(text)
    block_depth = 0
    in_line_comment = False
    in_string = False

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append("\n")
            i += 1
        elif block_depth > 0:
            if ch == "/" and nxt == "-":
                block_depth += 1
                i += 2
            elif ch == "-" and nxt == "/":
                block_depth -= 1
                i += 2
            else:
                out.append("\n" if ch == "\n" else " ")
                i += 1
        elif in_string:
            if ch == "\\" and i + 1 < n:
                out.append("\n" if text[i + 1] == "\n" else " ")
                i += 2
            elif ch == '"':
                in_string = False
                out.append(" ")
                i += 1
            else:
                out.append("\n" if ch == "\n" else " ")
                i += 1
        else:
            if ch == "-" and nxt == "-":
                in_line_comment = True
                i += 2
            elif ch == "/" and nxt == "-":
                block_depth = 1
                i += 2
            elif ch == '"':
                in_string = True
                out.append(" ")
                i += 1
            else:
                out.append(ch)
                i += 1

    return "".join(out)


def scan_lean_text(text: str, rel_path: str) -> tuple[list[Finding], int, int]:
    """Scan Lean source text, returning `(findings, loc, theorem_count)`."""
    loc = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    stripped = strip_lean_comments_and_strings(text)
    raw_lines = text.splitlines()
    findings: list[Finding] = []

    for token, pattern in (
        *_WORD_PATTERNS.items(),
        *_DECL_PATTERNS.items(),
        *_ATTR_PATTERNS.items(),
    ):
        for match in pattern.finditer(stripped):
            line_no = stripped.count("\n", 0, match.start()) + 1
            snippet = raw_lines[line_no - 1].strip() if line_no <= len(raw_lines) else ""
            findings.append(
                Finding(
                    path=rel_path,
                    line=line_no,
                    token=token,
                    snippet=snippet[:120],
                )
            )

    findings.sort(key=lambda f: (f.line, f.token))
    theorem_count = len(_THEOREM_RE.findall(stripped))
    return findings, loc, theorem_count


def iter_lean_files(lean_root: Path) -> list[Path]:
    """Return sorted `.lean` files under `lean_root`, excluding `.lake` and `lakefile.lean`."""
    skip_dirs = {".lake", ".git", ".worktrees", "worktrees", "node_modules", ".venv", "__pycache__"}
    files: list[Path] = []
    for path in lean_root.rglob("*.lean"):
        if any(part in skip_dirs for part in path.parts):
            continue
        if path.name == "lakefile.lean":
            continue
        files.append(path)
    return sorted(files)
