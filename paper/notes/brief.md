# Brief for section writers

You write ONE part of a competition report (LaTeX) for the Lean Refactor Arena closed track. Repo: /mnt/SharedDrive/ActiveProjects/lean-refactor-pi. Paper dir: paper/. Main file: paper/main.tex (read it: macros \ownerTODO, \pending, \officialscore, \expectedscore, \totalcost, \meancost, \maxcost, \reproEM ... \reproPutnamB). Write only the files your task names. Do not edit main.tex, other sections, or anything outside paper/sections/. Do not run git, do not commit. Do not run Lean, `arena`, `lake`, or anything that starts a model or a paid run; a campaign is live on this machine. Reading files and running small Python over JSON files is fine.

## Read first
1. paper/notes/facts.md: the verified fact sheet. Cite numbers from it. If you add a number not in it, verify it in the repo files and mention it in your final reply.
2. paper/neurips_2026_vericode_workshop_competition.tex lines 76-206: what the organizers require.
3. The repo docs your section needs (named in your task).

## Audience and goal
Reviewers are the competition chair and maintainers of Lean repositories (Strata, PhysLib, CSLib, ArkLib). They check that the result is real, honestly accounted for, within budget and reproducible from the code archive. They do not score novelty. They know Lean well and LLM agents less well. Write for a tired Lean expert reading on the first pass. This is the author's first paper: make it precise, specific and calm. Specific numbers beat adjectives.

## Writing standard (mandatory)
Apply the pstack technical-writing and unslop skills. Load them with the Skill tool (skills `pstack:technical-writing` and `pstack:unslop`) before writing, then re-check your text against them before finishing. In short:
- Explanation mode for the paper body; tables for reference facts.
- Short everyday words. Real names for files, flags, commands and tools in \texttt{}.
- Active voice, name the actor ("the harness compiles", "Sol delegates"). First person singular is fine for decisions ("I set the limit at \$2.50"), the author is solo. Prefer "we" only if consistent; pick "we" (common in papers) and keep it throughout. USE "we".
- No em dashes (---) anywhere. No semicolons as connectors. No colons as mid-sentence connectors. No AI vocabulary (crucial, delve, pivotal, showcase, underscore, leverage, robust, seamless, novel, comprehensive, notably, furthermore, additionally). No "not just X but Y". No rule-of-three padding. No hedging stacks. No generic conclusions.
- Mix sentence lengths. Have a view where explanation allows it.
- Sentence case for section and subsection titles, except the four required section headings, which must be exactly: Approach, Models, Budget accounting, Reproduction.
- Every claim of a measurement says its n when n is small ("one run", "two runs").

## Honesty rules (mandatory)
- Never claim or imply that every submitted proof came from one harness run, or from the harness alone, or that the submission equals a single campaign. The submission took, for each row, the best verified proof from our development runs. Where your section needs to say how the submitted file was assembled, write \ownerTODO{provenance sentence} instead of inventing wording.
- Never claim a full \$3 run. Never call a row "tight" or "near its ceiling"; ceilings are unknown.
- Do not name other teams. Do not mention the session transcripts, Claude, minions, or internal ticket ids.
- Use \officialscore for the official p14 score and \expectedscore for 82.65; never invent an official number.
- Rerun numbers that are still pending use the \repro... macros.
- Name the OpenRouter profile as the reproduction route. Anything about subscription billing goes behind \ownerTODO.

## LaTeX rules
- Compiles with pdflatex under paper/main.tex. Packages available: booktabs, tikz (arrows.meta, positioning, fit, backgrounds, calc), pgfplots, longtable, listings, xcolor, amsmath, hyperref. No siunitx.
- Escape \$, \%, \_, \#. Use \texttt{} for code; long identifiers may need \allowbreak or \path{}.
- Labels: sec:<name>, fig:<name>, tab:<name>. Reference with Section~\ref{} / Table~\ref{} / Figure~\ref{}.
- Citations: put BibTeX entries you need in paper/sections/<yourfile>.bib (only real, verifiable works: Lean 4, Mathlib, the Pi coding agent repo if a URL exists in the repo, Diátaxis is NOT needed). Cite with \citep{}. Keep citations few.
- When done, run `cd paper && pdflatex -interaction=nonstopmode -halt-on-error main.tex` ONLY if all other section files exist; otherwise check your file by creating a scratch wrapper in /tmp (your own name) that \input's only your file with the same preamble, and compile that. Fix all errors in your file.

## Final reply (to the coordinator)
Under 200 words: files written, approximate length in pages, numbers you added beyond facts.md with their source, open \ownerTODO items, anything in facts.md you found wrong.
