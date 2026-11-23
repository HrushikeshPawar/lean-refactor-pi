# Camera-ready v20 vs submitted (OpenReview #6)

- Submitted: source `710778a7`, PDF `paper/submission/Pawar_LeanRefactorArena_ClosedTrack_Report.pdf` (sha256 22381cc1…), 20 pages
- Camera-ready: `paper/versions/v20-2026-11-23-camera-ready.pdf` (sha256 dedaf3e1…), 21 pages; main text still ends on page 9, References start on page 10 in both

## Lines changed per source file

| File | Lines + | Lines − | Words + | Words − |
|---|---|---|---|---|
| `paper/main.tex` | 2 | 2 | 7 | 5 |
| `paper/sections/appendix_history.tex` | 1 | 1 | 11 | 2 |
| `paper/sections/approach.tex` | 1 | 1 | 47 | 9 |
| `paper/sections/budget.tex` | 2 | 0 | 89 | 0 |
| `paper/sections/lessons.tex` | 1 | 1 | 48 | 5 |
| `paper/sections/reproduction.tex` | 1 | 1 | 15 | 20 |
| **Total** | | | **217** | **41** |

Source totals: +217 / −41 words (LaTeX markup included). PDF text, both built in final mode: +589 / −412 words, almost all of it identical text moved by reflow (Table 5, Appendix A rows, Figure 5, page numbers).

## Word diff of the source ([-removed-] {+added+})

```
@@ -3,2 +3,2 @@
% [-Submission version: default-]{+Camera-ready: "final"+} option of the competition style, [-unmodified.-]
[-\usepackage{neurips_2026_vericode_competition}-]{+as the template asks.+}
{+\usepackage[final]{neurips_2026_vericode_competition}+}
@@ -24 +24 @@ The harness was built over one month, from the first commit on 3 October 2026 to
The warm-up and final scores are not comparable. The final benchmark {+keeps 13 of the 15 warm-up problems and+} adds [-45 problems,-]{+47 new ones,+} among them the FTheory and Pauli problems whose heartbeats sit in the kernel or the statement (Section~\ref{sec:lessons}).
@@ -72 +72 @@ A run has one spend total, and the run stops when the total reaches its limit (S
The idea of a database of refactoring strategies that the agent retrieves while it works comes from Lean Refactor \citep{leanrefactor}, and is close to the skill library of Voyager \citep{voyager}. \texttt{agent-text/cards.json} holds 27 cards, cut down from a first deck of 78. Each card describes one general rewrite move, with regular-expression triggers, when and how to apply it, a small before-and-after example, and the measured effect on tokens and heartbeats. \texttt{experiments/strategy-bank/mine\_moves.py} counted which kinds of edits, a parent proof and its improved child, lowered cost across our[-development runs, which include-] runs on {+the 15 warm-up problems. The 18 cards in use when the 47 new+} problems [-of this benchmark.-]{+were released came from those runs only, and during the campaign we added 9 cards that name general techniques.+} We wrote one card per kind of edit, with its own example, and \texttt{verify\_cards.py} compiled every example. \texttt{leak\_check.py} rejects a card that contains a benchmark identifier or any 25-character piece of a benchmark proof. The cards name techniques and never give problem-specific code. A model reads a card and decides whether to use it, and the harness never applies one automatically. Each worker's first packet shows up to three cards for its costliest step, and \texttt{patterns} returns up to three more on request. {+The deck is optional:+} \texttt{-{}-no-cards} turns {+it off, and+} the [-deck off.-]{+harness then runs with no cards at all.+} Appendix~\ref{app:examples} shows one card.
@@ -50,0 +51,2 @@ Four checks guard the count. The run writes one settle record per call to \path{
{+\paragraph{No best-of-N.} We never ran the same harness more than once on a problem to pick a winner. The few repeat runs on warm-up problems (Table~\ref{tab:rerun}) were development checks of harness changes. Every run started from scratch from the original proof, with no seeding, and ran end to end. A run could be resumed with a higher limit (US\$0.50 first, then up to US\$2.50), and a resume continues the same run and its spend. Every run stayed under the US\$3 cap. Appendix~\ref{app:budget} gives the cost of each problem's run.+}

@@ -28 +28 @@ Runs therefore start structural jobs first and leave token edits to trim jobs (S
Most ablations in Section~\ref{sec:lessons} are one run (n=1) or two runs. They show direction, not size. No problem ran to the full spend cap (Section~\ref{sec:budget}). The strategy cards were mined from[-development-] runs [-that included benchmark problems.-]{+on the warm-up problems, and 9 of the 27 were added during the campaign; \texttt{-{}-no-cards} runs the harness without them. For budgetary reasons, all submitted runs used the development profile; the OpenRouter profile (DeepSeek thinking \texttt{medium}) is the documented rerun route and has not been run at scale.+}
@@ -15 +15 @@ A rerun will not reproduce \texttt{proofs.jsonl} line for line. Model sampling i
Table~\ref{tab:rerun} gives the repeat runs from our development, each with the code and budget of its time. Six SKI runs on the development code span 11 points, and three Wick runs span 3 points. [-The submitted proofs are-]{+A rerun on+} the [-best we found per problem over many runs, so one run's expected-]{+final code can therefore+} score [-is lower than-]{+above or below+} the submitted [-score.-]{+proof on any one problem.+}
```

## Rendered-text changes (PDF vs PDF, both final mode, reflow included)

```
words (no line numbers): submitted 11952, camera-ready 12129; +589 / -412; 60 change sites

…and its improved child, lowered cost across our
  - development runs, which include
  + 

…across our development runs, which include runs on
  - 
  + the 15 warm-up problems. The 18 cards in use when the 47 new

…our development runs, which include runs on problems
  - of this benchmark.
  + were released came from those runs only, and during the campaign we added 9 cards that name general techniques.

…patterns returns up to three more on request.
  - 
  + The deck is optional:

…up to three more on request. --no-cards turns
  - 
  + it off, and

…to three more on request. --no-cards turns the
  - deck off.
  + harness then runs with no cards at all.

…two things in the request. It lowers the
  - output ceiling to the value in the table, and it passes the thinking level through --thinking. Sol runs at the default level high. The OpenRouter entry for DeepSeek sets medium. The runs behind
  + 

…which compaction at 200,000 tokens avoids (Table 1).
  - 
  + output ceiling to the value in the table, and it passes the thinking level through --thinking. Sol runs at the default level high. The OpenRouter entry for DeepSeek sets medium. The runs behind

…call counts, including merge jobs and compaction summaries.
  - The call that crosses the limit can overshoot it. The largest overshoot we measured is US$0.16, the 2.66 maximum against the US$2.50 limit. The extension doubles every cost component of a DeepSeek call sent in a peak window when it settles it.
  + 

…of score gain for each role (Table 4).
  - 
  + The call that crosses the limit can overshoot it. The largest overshoot we measured is US$0.16, the 2.66 maximum against the US$2.50 limit. The extension doubles every cost component of a DeepSeek call sent in a peak window when it settles it.

…models.yaml and refuses to start if they differ.
  - 
  + No best-of-N. We never ran the same harness more than once on a problem to pick a winner. The few repeat runs on warm-up problems (Table 5) were development checks of harness changes. Every run started from scratch from the original proof, with no seeding, and ran end to end. A run could be resumed with a higher limit (US$0.50 first, then up to US$2.50), and a resume continues the same run and its spend. Every run stayed under the US$3 cap. Appendix A gives the cost of each problem’s run.

…with that limit most problems will reach it.
  - 
  + 7 Table 5: Scores of repeated development runs on the same problem. Problem Runs SKI, development code SKI, earlier code Wick, earlier code

…that limit most problems will reach it. 5
  - 
  + 6 2 3 Scores 57.6 to 68.9 80.86, 79.62 79.81, 76.77, 78.42

…from scratch on every listed toolchain, and writes
  - 7 Table 5: Scores of repeated development runs on the same problem. Problem Runs SKI, development code SKI, earlier code Wick, earlier code 6 2 3 Scores 57.6 to 68.9 80.86, 79.62 79.81, 76.77, 78.42
  + 

…points, and three Wick runs span 3 points.
  - The submitted proofs are
  + A rerun on

…span 3 points. The submitted proofs are the
  - best we found per problem over many runs, so one run’s expected
  + final code can therefore

…over many runs, so one run’s expected score
  - is lower than
  + above or below

…run’s expected score is lower than the submitted
  - score.
  + proof on any one problem.

…we changed in the harness because of it.
  - 
  + 8

…points higher, and it went on to 80.86.
  - 8
  + 

…(Section 4). The strategy cards were mined from
  - 
  + runs on the warm-up 9 problems, and 9 of the 27 were added during the campaign; --no-cards runs the harness without them. For budgetary reasons, all submitted runs used the

…4). The strategy cards were mined from development
  - runs that included benchmark problems.
  + profile; the OpenRouter profile (DeepSeek thinking medium) is the documented rerun route and has not been run at scale.

…No model vendor provided compute or API credits.
  - 9
  + 

…agent for scientific and algorithmic discovery. arXiv:2506.13131, 2025.
  - 
  + 10

…embodied agent with large language models. arXiv:2305.16291, 2023.
  - 10
  + 

…liftBVars_typeCheck Strata bisimilarity_congr_choice Cslib schemaTruthStage_imp LeanPool reduction_perfectCompleteness ArkLib
  - cauchyBinet QuantumInfo typeCheck_to_HasTypeA Strata time_deriv_time_deriv_ Physlib electricField_of_isExtrema nonUniform_step Cslib ps_coprime_case_constant ArkLib ι_timeOrderF_superCommuteF_eq_ Physlib time step1_double LeanPool matsumoto_reduced_aux LeanPool subset_inp Cslib denote_suffix_irrel Strata
  + 

…121 2.50 89.41 88.98 88.83 88.46 88.15 87.49
  - 87.46 87.05 86.97
  + 

…86.97 252/911 64/224 43/209 68/251 257/746 209/1 426
  - 406/1 200 61/429 287/1 372
  + 

…291/3 871 2 142/194 117 10 121/44 263
  - 5 452/143 422 1 746/7 091 4 272/23 499
  + 

…272/23 499 2.00 2.50 2.01 2.50 2.51 2.50
  - 2.02 2.51 2.50 86.33 85.07 84.77 147/368 410/1 105 321/1 217 353/32 853 2 894/37 691 6 910/35 785 2.51 2.51 2.50 83.39 82.00 81.71 81.53 599/2 315 512/1 699 179/364 349/904 3 080/12 847 725/3 038 1 666/29 322 676/4 025 2.50 2.52 2.02 2.53
  + 

…676/4 025 2.50 2.52 2.02 2.53 Problem Project
  - 
  + cauchyBinet QuantumInfo typeCheck_to_HasTypeA Strata time_deriv_time_deriv_ Physlib electricField_of_isExtrema nonUniform_step Cslib ps_coprime_case_constant ArkLib ι_timeOrderF_superCommuteF_eq_ Physlib time step1_double LeanPool matsumoto_reduced_aux LeanPool subset_inp Cslib denote_suffix_irrel Strata

…LeanPool dfsNode_dom LeanPool isPhenoClosedQ10_viable Physlib Charges isPhenoClosedQ5_viableCharges Physlib
  - 
  + Physlib

…dfsNode_dom LeanPool isPhenoClosedQ10_viable Physlib Charges isPhenoClosedQ5_viableCharges Physlib containsPhenoCompletions
  - Physlib
  + 

…Physlib OfMinimallyAllows_viable Completions Score % Tokens Heartbeats Cost
  - 
  + 87.46 87.05 86.97 406/1 200 61/429 287/1 372 5 452/143 422 1 746/7 091 4 272/23 499 2.02 2.51 2.50 86.33 85.07 84.77 147/368 410/1 105 321/1 217 353/32 853 2 894/37 691 6 910/35 785 2.51 2.51 2.50 83.39 82.00 81.71 81.53

…Completions Score % Tokens Heartbeats Cost 81.18 80.15
  - 
  + 599/2 315 512/1 699 179/364 349/904

…Tokens Heartbeats Cost 81.18 80.15 130/407 563/1 509
  - 
  + 3 080/12 847 725/3 038 1 666/29 322 676/4 025

…130/407 563/1 509 339/1 382 1 326/5 964
  - 
  + 2.50 2.52 2.02 2.53

…of the final gain 40% 82% 94% 99%
  - paper/tools/appendix_data.py computes the table and the curves from each run’s cost-ledger.jsonl and ledger.jsonl. Over the whole month of development, the 325 runs that called a real model (Appendix F) recorded US$276.00 at list prices. B Results by project The 60 problems come from seven Lean projects. Table 8 groups the submitted results of Appendix A by project, and Figure 5 plots each problem’s token reduction against its heartbeat reduction. Three patterns stand out. The ten Putnam problems all score above 93%: their reference proofs are long (1,084 to 5,464 tokens), the submitted proofs
  + 

…the harness has no stop besides the budget.
  - 
  + paper/tools/appendix_data.py computes the table and the curves from each run’s cost-ledger.jsonl and ledger.jsonl. Over the whole month of development, the 325 runs that called a real model (Appendix F) recorded US$276.00 at list prices. B Results by project The 60 problems come from seven Lean projects. Table 8 groups the submitted results of Appendix A by project, and Figure 5 plots each problem’s token reduction against its heartbeat reduction.

…33.33–91.53 87.46–96.10 All 60 82.65 70.1 77.8 33.33–99.11
  - 
  + Three patterns stand out. The ten Putnam problems all score above 93%: their reference proofs are long (1,084 to 5,464 tokens), the submitted proofs are 32 to 500 tokens, and both reductions are 88%

…kept the reference proof (33.33%), and the other
  - 
  + 13 100 heartbeat reduction (%) 80 60 40 20 0 −20 0 10 20 30 40 50 60 70 80 90 100 token reduction (%) putnambench Cslib ArkLib Physlib Strata QuantumInfo LeanPool Figure 5: Token reduction against heartbeat reduction for the 60 submitted proofs. Each problem scores the mean of the two reductions and its compatibility, so points further up and to the right score higher.

…and ranked declarations. The shipped code produced it.
  - 13 100 heartbeat reduction (%) 80 60 40 20 0 −20 0 10 20 30 40 50 60 70 80 90 100 token reduction (%) putnambench Cslib ArkLib Physlib Strata QuantumInfo LeanPool Figure 5: Token reduction against heartbeat reduction for the 60 submitted proofs. Each problem scores the mean of the two reductions and its compatibility, so points further up and to the right score higher.
  + 

…of the step with its nested measured spans.
  - 
  + 14

…for the card. The shipped deck passed leak_check.py.
  - 14
  + 

…free; start the next tactic on its own
  - 
  + 15

…one run of letters, digits, ‘.‘, ‘_‘ and
  - 15
  + 

…has a fresh direction. ‘cancel‘ ends a job.
  - 
  + 16

…run numbers and units together, and write a
  - 16
  + 

…best node and score, first tactic lines): {families}
  - 
  + 17

…best node and score, first tactic lines): {families}
  - 17
  + 

…le_of_not_gt hx⟩ rw [min_eq_right hnlt.le, max_eq_right (neg_le_self hn)]
  - 
  + 18

…22,584 fewer heartbeats, and the score went up.
  - 
  + →

…fewer heartbeats, and the score went up. 94.33
  - →
  + 

…mostly on line 23 assumption (16938). That’s suspicious.”
  - 18
  + 

…aty τ ) h_fn ... exact (Denotes_denote hd_app).symm
  - 
  + 19

…and 80.18 about 13 minutes into the run.
  - 19
  + 

…final scores are not comparable. The final benchmark
  - 
  + keeps 13 of the 15 warm-up problems and

…scores are not comparable. The final benchmark adds
  - 45 problems,
  + 47 new ones,

…come from each run’s ledger.jsonl and cost-ledger.jsonl (paper/tools/appendix_data.py).
  - 
  + 20

…models (GPT-6 Luna, Qwen3.8-flash, MiMo 2.6 Pro, unrecorded)
  - 20
  + 21
```
