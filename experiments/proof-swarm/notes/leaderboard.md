# Leaderboard gap notes (2026-10-29)
- Official board scores the 15 warmup rows (app.py: leaderboard_warmup.json, benchmark_data_warmup.jsonl). No per-row data of other teams in vendor/ or repo; only aggregate axis means (results-history.md: leader 93.06, len 88.75 vs our 83.58, hb 90.44 vs 88.31).
- Official vs local: matched within 0.6 pts on all 15 rows (v3, after host fix). Official worker code not public; hb differences 1-3 hb on 5 rows; Putnam ref profile vs denominator differ (up to 27%) but proxy uses official denominators.
- Headroom (30% tokens + hb to 0.3x): total ~64 row-pts (~4.3 mean) ; tokens-only 30%: ~22 row-pts (~1.5 mean). Top: SKI 9.1, Wick 7.5*, EM 7.0, subst 6.3, CCS 4.5, fiber 4.2*, fund 4.1. (* tok/hb estimated)
- Verdict: lag, not ceiling, but concentrated in 5 rows; 2.5 mean pts needs ~60% of aggressive headroom.
