# Core.InitsUpdatesComm (opus)
No winner. opus-best.lean = the current submission, 64 tok / 175 hb, proxy 89.10 (ref 224/4251).
Rate: 1 tok = 0.149 pts and 100 hb = 0.78 pts, so 1 tok = 19 hb. Strata does not import Mathlib
(no convert, no #count_heartbeats). Local compile: q.sh (~2 s, checks errors only).
Tried:
- grind for the disjointness instead of `simp_all/intro/cases`: 62 tok, 1144 hb (arena). Much worse.
- `apply updatedStatesInit <;> solve_by_elim [...]` for conjunct 1: -1 tok, but f1 (with grind) measured 2872 hb.
  solve_by_elim alone costs about 1700 hb.
- a plain `solve_by_elim [updatedStatesInit,...]` fails. grind on the whole second conjunct fails.
- plain simp_all leaves `List.map Prod.fst (zip ..)`, so List.unzip_zip and both length lets stay.
- convert: not available. Term-mode versions are 65-67 tok.
No linter warnings on the current proof.
