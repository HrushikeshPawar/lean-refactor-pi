Score: the mean of three percentages: token reduction, heartbeat reduction and compatibility.
Token reduction: percent fewer tokens than the reference proof ({reference_tokens} tokens).
Heartbeat reduction: percent fewer heartbeats than the reference proof ({reference_heartbeats} heartbeats).
Compatibility: percent of the listed versions on which the proof compiles. Scores in a run are measured on the measurement version; the harness reports when the best fails on another version, and submit checks every version.
A proof that does not compile scores zero.
Rates: 1 token = {points_per_token} points; 100 heartbeats = {points_per_100_heartbeats} points; 1 version = {points_per_lost_version} points.
On this theorem one token is worth {heartbeats_per_token:.1f} heartbeats: once heartbeats are near their floor, tokens carry most of the remaining points.
Token count: proof text after `:=`, without comments and attributes.
Each identifier or number counts 1 token, whatever its length.
Each other nonspace character counts 1 token, except these groups, which count 1 token each: `:= != && -. -> ← .. ... :: :> <;> ;; == || => <= >= ⁻¹ ?_`.
Spaces and line breaks count 0; a tab counts 1.
Examples: `exact foo` = {example_short} tokens; `⟨a, b⟩` = {example_pair} tokens.
