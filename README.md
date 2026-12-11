# lean-cert-kit

[![CI](https://github.com/TongLiu678/lean-cert-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/TongLiu678/lean-cert-kit/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/TongLiu678/lean-cert-kit)](https://github.com/TongLiu678/lean-cert-kit/releases)
[![Lean 4](https://img.shields.io/badge/Lean-v4.31.0-blue)](lean/lean-toolchain)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-green.svg)](LICENSE)
[![Dependencies](https://img.shields.io/badge/Python_Deps-Zero_(stdlib_only)-brightgreen)](pyproject.toml)

Zero-dependency Lean 4 certificate kernel, axiom hygiene gate, and GitHub Actions CI generator for proof-carrying AI and systems repositories.

零外部依赖的 Lean 4 证明携带证书内核、公理卫生门禁与 GitHub Actions CI 模板工具。

---

## Why Zero-Mathlib Proof-Carrying Gates?

When Lean 4 certifies runtime witnesses emitted by Python, C, or LLM agents (e.g., driver bounds, KV-cache invariants, routing admissibility), importing full Mathlib adds gigabytes of cache overhead and slows CI. `lean-cert-kit` enforces three invariants with zero third-party dependencies:

1. **Nested-comment-aware static hygiene**: `/- outer /- inner sorry -/ -/` never fools the scanner, and `/-! no sorry -/` docstrings never trigger false positives.
2. **Kernel-level axiom enforcement**: `#assert_clean_axioms` and `--axioms Mod:Decl` reject `sorryAx`, `Lean.ofReduceBool` (`native_decide`), and custom `axiom`s at elaboration time.
3. **One-command CI & fleet governance**: `init-ci` emits self-contained GitHub Actions workflows (no `pip install` needed), and `fleet-audit` summarizes toolchain, hygiene, CI, remote, and worktree health across repositories.

| Capability | Naive `grep sorry` | `lake build` alone | `lean-cert-kit` |
|---|---|---|---|
| Nested `/- ... -/` comment & string awareness | No | N/A | **Yes (state-machine lexer)** |
| Rejects `native_decide` (`Lean.ofReduceBool`) & `unsafe` | Rarely | No | **Yes (static + `#assert_clean_axioms`)** |
| Automated `#print axioms` verification in CI | No | No | **Yes (`--axioms Mod:Decl`)** |
| Emits SHA-256 JSON receipt for downstream gates | No | No | **Yes (`audit --json-out`)** |
| Zero Python & Mathlib runtime dependencies | Yes | Yes | **Yes** |

---

## Pipeline & Architecture

```text
Python / C / Agent Witness
         │
         ▼
   Lean 4 Certificate
         │
         ▼
lean-cert-kit audit (state-machine lexer + lake build + #print axioms)
         │
         ▼
SHA-256 Receipt / GitHub Actions CI Gate
```

---

## Install in Your Repo

```bash
pip install git+https://github.com/TongLiu678/lean-cert-kit.git
lean-cert-kit init-ci .
```

---

## Components

1. **`LeanCertKit` (`lean/`)** — Lightweight Lean 4 (`v4.31.0`, zero Mathlib, `warningAsError = true`):
   - `LeanCertKit.Core`: `CheckStatus`, `CertVerdict`, `SoundChecker`, `seqCompose`, and composition soundness lemmas (`sound_of_check_ok`, `seqCompose_sound`).
   - `LeanCertKit.Audit`: `#assert_clean_axioms <decl>` command using `Lean.collectAxioms` to fail compilation on any axiom outside `{propext, Classical.choice, Quot.sound}`.
2. **`lean-cert-kit` CLI (`src/lean_cert_kit/`)** — Pure Python 3.10+ stdlib:
   - `audit <dir> [--build] [--axioms Mod:Decl ...] [--json-out out.json]`
   - `init-ci <repo> [--test-exe <name>]`
   - `fleet-audit <dir1> <dir2> ... [--format markdown|json]`

---

## Quickstart & End-to-End Demo

```bash
# 1. Build Lean 4 kernel & run Lean tests
(cd lean && lake build && lake exe lean_cert_kit_tests)

# 2. Run end-to-end Python -> Lean 4 gate demo (passes valid cert, rejects forged sorry/native_decide)
PYTHONPATH=src python3 examples/python_to_lean_gate/run_demo.py

# 3. Run Python unit & integration tests
PYTHONPATH=src pytest -q

# 4. Audit this repo with build & axiom checks
PYTHONPATH=src python3 -m lean_cert_kit.cli audit . --build \
  --axioms LeanCertKit.Core:LeanCertKit.sound_of_check_ok \
           LeanCertKit.Core:LeanCertKit.seqCompose_sound

# 5. Generate GitHub Actions CI for another repository
PYTHONPATH=src python3 -m lean_cert_kit.cli init-ci /path/to/repo
```

Expected output from `examples/python_to_lean_gate/run_demo.py`:

```json
{
  "demo": "python_to_lean_gate",
  "valid_certificate": {
    "status": "PASS",
    "build_passed": true,
    "axioms": [
      {
        "module": "DemoCert",
        "declaration": "DemoCert.witness_within_bound",
        "axioms": [],
        "non_standard": [],
        "passed": true
      }
    ]
  },
  "forged_certificate": {
    "status": "FAIL",
    "rejected_tokens": ["sorry", "native_decide"],
    "error_count": 2
  }
}
```
