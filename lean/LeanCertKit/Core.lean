/-
Copyright (c) 2026 Tong Liu / lean-cert-kit contributors. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
-/

namespace LeanCertKit

/-- Verdict returned by a decidable runtime or static certificate checker. -/
inductive CheckStatus where
  | ok
  | rejected (reason : String)
  deriving DecidableEq, Repr, BEq

/-- Certificate judgment pairing a status with a soundness predicate. -/
structure CertVerdict (Spec : Prop) where
  status : CheckStatus
  deriving DecidableEq, Repr

/-- A checker is sound if `check x = .ok` implies `Spec x`. -/
structure SoundChecker (α : Type) (Spec : α → Prop) where
  check : α → CheckStatus
  sound : ∀ x, check x = .ok → Spec x

/-- If a sound checker returns `.ok`, the target specification holds. -/
theorem sound_of_check_ok {α : Type} {Spec : α → Prop}
    (c : SoundChecker α Spec) {x : α} (h : c.check x = .ok) : Spec x :=
  c.sound x h

/-- Sequential composition of two independent sound checkers on paired inputs. -/
def seqCompose {α β : Type} {SpecA : α → Prop} {SpecB : β → Prop}
    (cA : SoundChecker α SpecA) (cB : SoundChecker β SpecB) :
    SoundChecker (α × β) (fun p => SpecA p.1 ∧ SpecB p.2) where
  check p :=
    match cA.check p.1 with
    | .ok => cB.check p.2
    | .rejected r => .rejected r
  sound p h := by
    cases hA : cA.check p.1 with
    | ok =>
        rw [hA] at h
        exact ⟨cA.sound p.1 hA, cB.sound p.2 h⟩
    | rejected r =>
        rw [hA] at h
        cases h

/-- Composed checker acceptance guarantees both component specifications. -/
theorem seqCompose_sound {α β : Type} {SpecA : α → Prop} {SpecB : β → Prop}
    (cA : SoundChecker α SpecA) (cB : SoundChecker β SpecB) {a : α} {b : β}
    (h : (seqCompose cA cB).check (a, b) = .ok) : SpecA a ∧ SpecB b :=
  (seqCompose cA cB).sound (a, b) h

end LeanCertKit
