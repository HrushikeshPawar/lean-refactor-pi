inter 85.14 -> 87.15 (full pass v4.29-31): the claude-push/inter/best.lean proof had not been taken into current.jsonl; Nat.le_induction refine.
- Further try: merging hsplit have/simp/rw into one rw .. at hP fails (pattern needs the init form from the simp at hsplit).
