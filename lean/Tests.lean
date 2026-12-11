import LeanCertKit

open LeanCertKit

def positiveChecker : SoundChecker Nat (fun n => n > 0) where
  check n := if n > 0 then .ok else .rejected "non-positive"
  sound n h := by
    by_cases hn : n > 0
    · exact hn
    · simp [hn] at h

def boundedChecker (bound : Nat) : SoundChecker Nat (fun n => n ≤ bound) where
  check n := if n ≤ bound then .ok else .rejected "exceeds bound"
  sound n h := by
    by_cases hb : n ≤ bound
    · exact hb
    · simp [hb] at h

#assert_clean_axioms LeanCertKit.sound_of_check_ok
#assert_clean_axioms LeanCertKit.seqCompose_sound
#assert_clean_axioms positiveChecker
#assert_clean_axioms boundedChecker

def main : IO Unit := do
  let pairChecker := seqCompose positiveChecker (boundedChecker 10)
  if pairChecker.check (3, 7) != .ok then
    throw (IO.userError "expected (3, 7) to pass")
  if pairChecker.check (0, 7) == .ok then
    throw (IO.userError "expected (0, 7) to fail")
  IO.println "lean_cert_kit_tests: all passed"
