# Token counter notes
Counter: vendor/lean-refactor/.../check_proof.py::_proof_length (arena/engine.py wraps it). Not BPE.
Steps: strip /- -/ comments, cut each line at first "--" (even in strings), drop blank lines, strip; drop attributes; find first top-level ":=" of theorem/lemma; count only text AFTER ":=".
Lexer per line: runs of [alnum . _ '] (unicode letters/digits/subscripts incl) = 1 token (so Nat.foo_bar_baz, h.1.2 = 1); every other char = 1 token (brackets, comma, ';', ':', unicode symbols); fixed joins: := != && -. -> <- .. ... :: :> <;> ;; == || => <= >= ⁻¹ ?_ . Newlines free, spaces free, blank lines free; ":=" at end of line adds +1 (empty first line).
Cost table (tokens): ident any length 1; ( ) 2; ⟨a,b⟩ 5, And.intro a b 3; f (g x) 5, f $ g x 4 ($ valid Lean, f $ x needs ws, not forbidden); f <| g x 5 (<| = 2); (by simp) 4, $ by simp 3; ; costs 1 vs newline 0; simp only [a,b] 7 vs simp [a,b] 6; rw [a]\n rw [b] 9 vs rw [a,b] 6; intro a b 3 vs 2 intros 5; fun x => 3 = λ x ↦ 3 ; <;> 1 ; all_goals 1; open X in 3; ∘ₗ 2; ‹_› 3; (x : ℝ) 5; ∑ i ∈ s, f 6.
Submitted proofs tokens: SKI 133 (7.5 chars/tok), EM 360 (6.8; 88 brackets, 35 paren pairs, 20 ':=', 20 ','), CCS 68, Wick 327 (41 commas, 20 [ ], 11 arrows, 10 ':='). Structure not spelling dominates.
Edits tested (counted, not compiled): EM -6 (360->354), Wick -6/-7, CCS -1, SKI 0. Total ~ -13 of 888.
