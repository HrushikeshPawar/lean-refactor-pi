# Format levers (putnam_1964_b2 test bed; v0=32 tok/1134 hb)
- proof field = full declaration (app.py:3779, 3783); counter starts after first top-level := following first theorem|lemma (check_proof.py:131-145).
- Space filter app.py:528-555 is a regex list; aux decl/attribute regexes are line-start anchored, theorem/lemma/set_option/open/variable not listed.
- Worker splice/statement check is private (not in repo); arena/engine.py:97-129 is stricter (must start with statement; bans extra theorem/lemma/end/namespace/section/open/set_option).
- Measured: where-helper 47 tok/1297 hb compiles; open/set_option prefix 32 tok (uncounted) but engine rejects; `private def` hide 5 tok, filter None, engine rejects; helper lemma first 122 tok.
- Binius fold_advances: official counter on raw proof = 437 vs local 124 (statement has top-level let :=); reference 1906 = counter(src)-313, so grader presumably neutralizes; unverified, no official per-row data in repo.
