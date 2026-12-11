from lean_cert_kit.scanner import scan_lean_text, strip_lean_comments_and_strings


def test_strip_nested_block_comments_and_strings():
    src = '''/-!
No sorry or native_decide here!
/- nested comment with axiom bad : False and sorry -/
still inside outer comment: admit
-/
-- line comment: sorry native_decide
def msg : String := "do not flag sorry or axiom"
theorem clean_thm : True := trivial
'''
    stripped = strip_lean_comments_and_strings(src)
    assert "sorry" not in stripped
    assert "native_decide" not in stripped
    assert "axiom" not in stripped
    assert "admit" not in stripped
    findings, loc, thms = scan_lean_text(src, "Clean.lean")
    assert findings == []
    assert thms == 1
    assert loc == 8


def test_detects_real_violations_with_exact_lines():
    src = """theorem t1 : False := by
  sorry

axiom custom_ax : False
theorem t2 : 1 + 1 = 2 := by native_decide
"""
    findings, _, thms = scan_lean_text(src, "Bad.lean")
    tokens = [(f.line, f.token) for f in findings]
    assert (2, "sorry") in tokens
    assert (4, "axiom") in tokens
    assert (5, "native_decide") in tokens
    assert thms == 2
