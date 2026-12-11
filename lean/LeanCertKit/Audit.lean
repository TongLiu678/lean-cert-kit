/-
Copyright (c) 2026 Tong Liu / lean-cert-kit contributors. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
-/
import Lean

namespace LeanCertKit.Audit

open Lean Elab Command

/-- Standard axioms permitted in clean Lean 4 proofs. -/
def standardAxioms : Array Name :=
  #[``propext, ``Classical.choice, ``Quot.sound]

/-- Fail elaboration if `id` depends on any axiom outside `standardAxioms`
(such as `sorryAx`, `Lean.ofReduceBool` from `native_decide`, or custom `axiom`s). -/
elab "#assert_clean_axioms " id:ident : command => do
  let declName ← liftCoreM <| realizeGlobalConstNoOverloadWithInfo id
  let axioms ← collectAxioms declName
  let nonStd := axioms.filter fun ax => !standardAxioms.contains ax
  if !nonStd.isEmpty then
    throwError m!"non-standard axioms used by {declName}: {nonStd.toList}"

end LeanCertKit.Audit
