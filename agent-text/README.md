# Agent-facing text

This directory contains the exact text sent to the model. Keep templates logic-free: put conditionals, pluralization,
sorting, and ready-made fragments in Python or TypeScript, then pass the completed fragments as values.

## Editing templates

Each `.md` file is a template keyed by its path without the extension. Placeholders use `{name}` or `{name:fmt}`;
supported formats are `d`, `.Nf`, and `g`. Literal braces are written `{{` and `}}`. Rendering is strict: all
placeholders must be supplied by a value or `numbers.yaml`, and supplied values must be used.

YAML files contain maps with two-space indentation. Values are plain or JSON double-quoted strings, or `|-` / `|`
block scalars. `numbers.yaml` plain scalars are numbers and are available to every template. Do not add YAML features
such as lists, anchors, or flow style; both runtimes intentionally implement only this small subset.

The budget table counts whitespace-separated words in each raw template. Regenerate it with `uv run arena-check text budget --write`.

<!-- budget:start -->
| Template | Words | Where shown | Per run |
| --- | ---: | --- | --- |
| `messages/assembly.assembled` | 13 | Agent messages and notices | when the matching event occurs |
| `messages/assembly.assembly_failed` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.call_cap` | 10 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.call_line` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.call_line_id` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.calls` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.output_cut` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.script_error` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.status_failed` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.status_ok` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.stop_late` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.stop_never` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.stop_running` | 12 | Agent messages and notices | when the matching event occurs |
| `messages/code-mode.timeout` | 16 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.best` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.compaction_header` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.evidence` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.evidence_heading` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.failed_experiment` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.finding` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.findings_heading` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.focus` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.focus_heading` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.hole` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.holes_heading` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.job` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.jobs_heading` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.library` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.library_heading` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.map_heading` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.no_best` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.no_strategy` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.note` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.omitted` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.read` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.read_heading` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.seed_header` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.strategy` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/compaction-memory.strategy_heading` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/continuation.cause_clause` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/continuation.request_failed` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/continuation.skeleton` | 17 | Agent messages and notices | when the matching event occurs |
| `messages/continuation.turn_cut` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/continuation.turn_ended_with_text` | 52 | Agent messages and notices | when the matching event occurs |
| `messages/errors.ambiguous_symbol` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.cold_session_unavailable` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.cold_verification_paused` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/errors.command_failed` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.command_no_result` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/errors.declaration_missing` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.draft_limit` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/errors.draft_missing` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/errors.draft_operation_text` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.empty_arguments` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.evaluation_mode` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.extra_command` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/errors.fill_hole` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.fill_text` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.forbidden_construct` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/errors.goal_blocked` | 19 | Agent messages and notices | when the matching event occurs |
| `messages/errors.goal_position` | 14 | Agent messages and notices | when the matching event occurs |
| `messages/errors.heartbeat_cap` | 18 | Agent messages and notices | when the matching event occurs |
| `messages/errors.invalid_declaration` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/errors.invalid_run_id` | 3 | Agent messages and notices | when the matching event occurs |
| `messages/errors.lean_admission` | 15 | Agent messages and notices | when the matching event occurs |
| `messages/errors.lean_context_timeout` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/errors.lean_timeout` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/errors.lean_timeout_partial` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/errors.lean_timeout_progress` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.library_file_missing` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.library_path` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.measure_version_missing` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.merge_operation_take` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.mode_invalid` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.module_missing` | 11 | Agent messages and notices | when the matching event occurs |
| `messages/errors.node_reference_invalid` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.operation_type_invalid` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.over_computation_limit` | 15 | Agent messages and notices | when the matching event occurs |
| `messages/errors.parent_ignored` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.pinned_project_path` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.pinned_statement_missing` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.profile_compile_failed` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.profile_instrumentation_failed` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.profile_missing` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.profile_proof_compile` | 11 | Agent messages and notices | when the matching event occurs |
| `messages/errors.profile_requires_complete` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.profile_timeout` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.project_file_missing` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.proof_utility_parse` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.request` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/errors.request_bare` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.run_exists` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.run_theorem_mismatch` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.run_uninitialized` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.source_commit_mismatch` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.source_line_range` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.source_path_missing` | 10 | Agent messages and notices | when the matching event occurs |
| `messages/errors.source_range_order` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.source_search_failed` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.source_versions_changed` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/errors.stall_target` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/errors.stall_threshold` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.standalone_row` | 8 | Agent messages and notices | when the matching event occurs |
| `messages/errors.statement_modified_first` | 15 | Agent messages and notices | when the matching event occurs |
| `messages/errors.statement_modified_suffix` | 10 | Agent messages and notices | when the matching event occurs |
| `messages/errors.stopped_run` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/errors.theorem_location_missing` | 10 | Agent messages and notices | when the matching event occurs |
| `messages/errors.toolchains_missing` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/errors.turn_cut` | 23 | Agent messages and notices | when the matching event occurs |
| `messages/footer` | 8 | Agent messages and notices | after each tool result |
| `messages/notices.block_shell` | 7 | Agent messages and notices | when the matching event occurs |
| `messages/notices.block_workspace` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/notices.closest_tool` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/phase.stall_focus` | 14 | Agent messages and notices | when the matching event occurs |
| `messages/run.preflight` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume` | 10 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_job` | 11 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_job_best` | 12 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_job_line` | 11 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_no_focus` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_roster_head` | 17 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_roster_tail` | 22 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_state_ended` | 2 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_state_failed` | 4 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_state_queued` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_state_resumed` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/run.resume_state_running` | 1 | Agent messages and notices | when the matching event occurs |
| `messages/run.system_prompt` | 18 | Agent messages and notices | when the matching event occurs |
| `messages/salvage.fill_many` | 9 | Agent messages and notices | when the matching event occurs |
| `messages/salvage.fill_none` | 5 | Agent messages and notices | when the matching event occurs |
| `messages/salvage.fill_one` | 10 | Agent messages and notices | when the matching event occurs |
| `messages/salvage.salvaged` | 6 | Agent messages and notices | when the matching event occurs |
| `messages/salvage.salvaged_unseen` | 11 | Agent messages and notices | when the matching event occurs |
| `messages/trim.result_stub` | 9 | Agent messages and notices | when a repeat is shortened |
| `packet/cards-team` | 60 | Initial theorem packet | once per run |
| `packet/cards-worker` | 63 | Initial theorem packet | once per run |
| `packet/code-mode.ideas` | 285 | Initial theorem packet | once per run |
| `packet/code-mode.sol` | 19 | Initial theorem packet | once per run |
| `packet/code-mode.sol_and_workers` | 18 | Initial theorem packet | once per run |
| `packet/code-mode.worker` | 13 | Initial theorem packet | once per run |
| `packet/island` | 176 | Initial theorem packet | once per run |
| `packet/island_heartbeats` | 140 | Initial theorem packet | once per run |
| `packet/island_tokens` | 234 | Initial theorem packet | once per run |
| `packet/merge` | 88 | Initial theorem packet | once per run |
| `packet/price-table` | 12 | Prices action replies | when the table is requested |
| `packet/price-table.clipped` | 2 | Prices action replies | when the table is requested |
| `packet/price-table.coordinates` | 19 | Prices action replies | when the table is requested |
| `packet/price-table.detail` | 9 | Prices action replies | when the table is requested |
| `packet/price-table.detail_assumption` | 20 | Prices action replies | when the table is requested |
| `packet/price-table.detail_head` | 14 | Prices action replies | when the table is requested |
| `packet/price-table.detail_row` | 11 | Prices action replies | when the table is requested |
| `packet/price-table.hotspot` | 19 | Prices action replies | when the table is requested |
| `packet/price-table.hotspot_omitted` | 8 | Prices action replies | when the table is requested |
| `packet/price-table.legend` | 14 | Prices action replies | when the table is requested |
| `packet/price-table.missing_hb` | 18 | Prices action replies | when the table is requested |
| `packet/price-table.next` | 4 | Prices action replies | when the table is requested |
| `packet/price-table.no_hb` | 10 | Prices action replies | when the table is requested |
| `packet/price-table.row` | 11 | Prices action replies | when the table is requested |
| `packet/price-table.row_no_hb` | 9 | Prices action replies | when the table is requested |
| `packet/price-table.summary` | 28 | Prices action replies | when the table is requested |
| `packet/scoring` | 191 | Initial theorem packet | once per run |
| `packet/search` | 190 | Initial theorem packet | once per run |
| `packet/sections.fixed.anchor_best` | 13 | Initial theorem packet | once per run |
| `packet/sections.fixed.anchor_hole` | 9 | Initial theorem packet | once per run |
| `packet/sections.fixed.anchor_island` | 14 | Initial theorem packet | once per run |
| `packet/sections.fixed.anchor_proof` | 8 | Initial theorem packet | once per run |
| `packet/sections.fixed.anchor_steps` | 13 | Initial theorem packet | once per run |
| `packet/sections.fixed.budget_certification_failed` | 8 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_external` | 5 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_line` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_location_missing` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_proof` | 3 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_signature_missing` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_signatures_omitted` | 13 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_statement` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.catalog_unknown` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.context_missing` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.dependency_intro` | 13 | Initial theorem packet | once per run |
| `packet/sections.fixed.dependency_name` | 1 | Initial theorem packet | once per run |
| `packet/sections.fixed.dependency_preview` | 9 | Initial theorem packet | once per run |
| `packet/sections.fixed.dependency_summary` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.earlier_conclusion` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.earlier_line` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.earlier_mention` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.earlier_reason` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.earlier_rewrite` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.earlier_usage` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.goal` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.goal_coverage` | 30 | Initial theorem packet | once per run |
| `packet/sections.fixed.goal_fit_omissions` | 7 | Initial theorem packet | once per run |
| `packet/sections.fixed.goal_shared` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.imports` | 3 | Initial theorem packet | once per run |
| `packet/sections.fixed.island_family` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.library_line` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.merge_card` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.merge_diff` | 3 | Initial theorem packet | once per run |
| `packet/sections.fixed.merge_node` | 10 | Initial theorem packet | once per run |
| `packet/sections.fixed.namespace` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.none` | 1 | Initial theorem packet | once per run |
| `packet/sections.fixed.numbered_source` | 8 | Initial theorem packet | once per run |
| `packet/sections.fixed.packet_not_certifiable` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.pin` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.pins` | 17 | Initial theorem packet | once per run |
| `packet/sections.fixed.profile_line` | 11 | Initial theorem packet | once per run |
| `packet/sections.fixed.profile_selfref` | 33 | Initial theorem packet | once per run |
| `packet/sections.fixed.profile_total` | 16 | Initial theorem packet | once per run |
| `packet/sections.fixed.root_namespace` | 2 | Initial theorem packet | once per run |
| `packet/sections.fixed.signature` | 6 | Initial theorem packet | once per run |
| `packet/sections.fixed.source` | 5 | Initial theorem packet | once per run |
| `packet/sections.fixed.standalone_source` | 11 | Initial theorem packet | once per run |
| `packet/sections.fixed.type_construct` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.type_coverage` | 10 | Initial theorem packet | once per run |
| `packet/sections.fixed.type_definition` | 5 | Initial theorem packet | once per run |
| `packet/sections.fixed.used_intro` | 21 | Initial theorem packet | once per run |
| `packet/sections.fixed.used_line` | 4 | Initial theorem packet | once per run |
| `packet/sections.fixed.used_preview` | 9 | Initial theorem packet | once per run |
| `packet/sections.fixed.worker_goal_omitted` | 13 | Initial theorem packet | once per run |
| `packet/sections.fixed.worker_hole_goal` | 3 | Initial theorem packet | once per run |
| `packet/sections.required.dependencies` | 3 | Initial theorem packet | once per run |
| `packet/sections.required.environment` | 2 | Initial theorem packet | once per run |
| `packet/sections.required.reference` | 5 | Initial theorem packet | once per run |
| `packet/sections.required.source` | 2 | Initial theorem packet | once per run |
| `packet/sections.titles.anchor_prices` | 8 | Initial theorem packet | once per run |
| `packet/sections.titles.anchored` | 11 | Initial theorem packet | once per run |
| `packet/sections.titles.cards` | 8 | Initial theorem packet | once per run |
| `packet/sections.titles.dependencies` | 3 | Initial theorem packet | once per run |
| `packet/sections.titles.earlier` | 6 | Initial theorem packet | once per run |
| `packet/sections.titles.goals` | 4 | Initial theorem packet | once per run |
| `packet/sections.titles.hypothesis` | 2 | Initial theorem packet | once per run |
| `packet/sections.titles.island` | 2 | Initial theorem packet | once per run |
| `packet/sections.titles.library` | 3 | Initial theorem packet | once per run |
| `packet/sections.titles.merge` | 6 | Initial theorem packet | once per run |
| `packet/sections.titles.pinned` | 2 | Initial theorem packet | once per run |
| `packet/sections.titles.profile` | 5 | Initial theorem packet | once per run |
| `packet/sections.titles.reference` | 7 | Initial theorem packet | once per run |
| `packet/sections.titles.scope` | 13 | Initial theorem packet | once per run |
| `packet/sections.titles.source` | 2 | Initial theorem packet | once per run |
| `packet/sections.titles.team` | 1 | Initial theorem packet | once per run |
| `packet/sections.titles.types` | 4 | Initial theorem packet | once per run |
| `packet/sections.titles.worker` | 1 | Initial theorem packet | once per run |
| `packet/sections.titles.worker_goals` | 6 | Initial theorem packet | once per run |
| `packet/task` | 10 | Initial theorem packet | once per run |
| `packet/team` | 1280 | Initial theorem packet | once per run |
| `packet/team-cost` | 10 | Initial theorem packet | once per run |
| `packet/trim` | 118 | Initial theorem packet | once per run |
| `packet/worker` | 412 | Initial theorem packet | once per run |
| `replies/await_results.cursor` | 13 | Tool replies | when the matching tool result occurs |
| `replies/await_results.identity` | 7 | Tool replies | when the matching tool result occurs |
| `replies/await_results.job_ids` | 17 | Tool replies | when the matching tool result occurs |
| `replies/await_results.timeout` | 18 | Tool replies | when the matching tool result occurs |
| `replies/await_results.timeout_job` | 11 | Tool replies | when the matching tool result occurs |
| `replies/cancel.actor` | 6 | Tool replies | when the matching tool result occurs |
| `replies/cancel.identity` | 13 | Tool replies | when the matching tool result occurs |
| `replies/cancel.job` | 5 | Tool replies | when the matching tool result occurs |
| `replies/cancel.job_id` | 5 | Tool replies | when the matching tool result occurs |
| `replies/cancel.ownership` | 9 | Tool replies | when the matching tool result occurs |
| `replies/check.could_not_run` | 7 | Tool replies | when the matching tool result occurs |
| `replies/check.diagnostic` | 6 | Tool replies | when the matching tool result occurs |
| `replies/check.failed` | 8 | Tool replies | when the matching tool result occurs |
| `replies/check.passed` | 8 | Tool replies | when the matching tool result occurs |
| `replies/check.queued` | 7 | Tool replies | when the matching tool result occurs |
| `replies/delegate.active` | 16 | Tool replies | when the matching tool result occurs |
| `replies/delegate.actor` | 6 | Tool replies | when the matching tool result occurs |
| `replies/delegate.anchor_proof` | 29 | Tool replies | when the matching tool result occurs |
| `replies/delegate.anchor_step` | 15 | Tool replies | when the matching tool result occurs |
| `replies/delegate.anchor_trim` | 12 | Tool replies | when the matching tool result occurs |
| `replies/delegate.follow_up` | 11 | Tool replies | when the matching tool result occurs |
| `replies/delegate.hole` | 12 | Tool replies | when the matching tool result occurs |
| `replies/delegate.identity` | 14 | Tool replies | when the matching tool result occurs |
| `replies/delegate.job` | 5 | Tool replies | when the matching tool result occurs |
| `replies/delegate.merge` | 21 | Tool replies | when the matching tool result occurs |
| `replies/delegate.node` | 10 | Tool replies | when the matching tool result occurs |
| `replies/delegate.objective` | 12 | Tool replies | when the matching tool result occurs |
| `replies/delegate.ownership` | 9 | Tool replies | when the matching tool result occurs |
| `replies/delegate.recovering` | 8 | Tool replies | when the matching tool result occurs |
| `replies/delegate.scope` | 19 | Tool replies | when the matching tool result occurs |
| `replies/delegate.steps` | 14 | Tool replies | when the matching tool result occurs |
| `replies/delegate.task` | 7 | Tool replies | when the matching tool result occurs |
| `replies/ideas.best_head` | 6 | Tool replies | when the matching tool result occurs |
| `replies/ideas.best_on` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.best_proof` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_dead` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_head` | 8 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_open` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_row` | 7 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_tried` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_untried` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_untried_line` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.board_untried_step` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.change` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.change_tactics` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.covered` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.dead_head` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.effect_hb` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.effect_hb_proof` | 6 | Tool replies | when the matching tool result occurs |
| `replies/ideas.effect_tok` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.error` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.exhausted` | 16 | Tool replies | when the matching tool result occurs |
| `replies/ideas.fails` | 6 | Tool replies | when the matching tool result occurs |
| `replies/ideas.gap_merge` | 20 | Tool replies | when the matching tool result occurs |
| `replies/ideas.gap_structure` | 22 | Tool replies | when the matching tool result occurs |
| `replies/ideas.gap_structure_none` | 14 | Tool replies | when the matching tool result occurs |
| `replies/ideas.gap_structure_open` | 18 | Tool replies | when the matching tool result occurs |
| `replies/ideas.harness_assembly` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.harness_other` | 6 | Tool replies | when the matching tool result occurs |
| `replies/ideas.harness_salvage` | 9 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_attempt` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_line` | 8 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_ref` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_silent` | 7 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_status_in_best` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_status_parked` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_status_promising` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_status_proposed` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_status_refuted` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_status_trying` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.idea_unknown` | 5 | Tool replies | when the matching tool result occurs |
| `replies/ideas.island_best_heartbeats` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.island_best_score` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.island_best_tokens` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.island_none` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.label_compiles` | 24 | Tool replies | when the matching tool result occurs |
| `replies/ideas.line_of` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.merge_goal` | 11 | Tool replies | when the matching tool result occurs |
| `replies/ideas.merge_take` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.merge_take_part` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.more` | 12 | Tool replies | when the matching tool result occurs |
| `replies/ideas.named_node` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.no_gain` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.noted` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.own_vs_run` | 9 | Tool replies | when the matching tool result occurs |
| `replies/ideas.portfolio` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.portfolio_best_heartbeats` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.portfolio_best_score` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.portfolio_best_tokens` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.query_bad` | 27 | Tool replies | when the matching tool result occurs |
| `replies/ideas.query_head` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.query_none` | 6 | Tool replies | when the matching tool result occurs |
| `replies/ideas.query_row` | 12 | Tool replies | when the matching tool result occurs |
| `replies/ideas.query_unknown` | 5 | Tool replies | when the matching tool result occurs |
| `replies/ideas.refuted` | 7 | Tool replies | when the matching tool result occurs |
| `replies/ideas.role_sol` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.saves` | 6 | Tool replies | when the matching tool result occurs |
| `replies/ideas.status_dead` | 2 | Tool replies | when the matching tool result occurs |
| `replies/ideas.status_failed` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.status_kept` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.status_pending` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.status_win` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.technique_head` | 4 | Tool replies | when the matching tool result occurs |
| `replies/ideas.unlabelled` | 1 | Tool replies | when the matching tool result occurs |
| `replies/ideas.view_none` | 7 | Tool replies | when the matching tool result occurs |
| `replies/ideas.when` | 3 | Tool replies | when the matching tool result occurs |
| `replies/ideas.where` | 4 | Tool replies | when the matching tool result occurs |
| `replies/jobs.job_ids` | 15 | Tool replies | when the matching tool result occurs |
| `replies/jobs.unknown_input` | 10 | Tool replies | when the matching tool result occurs |
| `replies/merge.hypothesis` | 5 | Tool replies | when the matching tool result occurs |
| `replies/patterns.bad_input` | 15 | Tool replies | when the matching tool result occurs |
| `replies/patterns.card` | 19 | Tool replies | when the matching tool result occurs |
| `replies/patterns.card_at` | 7 | Tool replies | when the matching tool result occurs |
| `replies/patterns.down` | 2 | Tool replies | when the matching tool result occurs |
| `replies/patterns.mixed` | 1 | Tool replies | when the matching tool result occurs |
| `replies/patterns.none` | 6 | Tool replies | when the matching tool result occurs |
| `replies/patterns.pushed_proof` | 14 | Tool replies | when the matching tool result occurs |
| `replies/patterns.seen_all` | 30 | Tool replies | when the matching tool result occurs |
| `replies/patterns.seen_note` | 8 | Tool replies | when the matching tool result occurs |
| `replies/patterns.unknown` | 2 | Tool replies | when the matching tool result occurs |
| `replies/patterns.unknown_node` | 5 | Tool replies | when the matching tool result occurs |
| `replies/patterns.up` | 2 | Tool replies | when the matching tool result occurs |
| `replies/price-row` | 18 | Compile replies | when a scored proof is compiled |
| `replies/price-row.changed` | 3 | Compile replies | when a scored proof is compiled |
| `replies/price-row.dominant_step` | 14 | Compile replies | when a scored proof is compiled |
| `replies/price-row.parenthesis` | 1 | Compile replies | when a scored proof is compiled |
| `replies/price-row.repeat_tokens` | 10 | Compile replies | when a scored proof is compiled |
| `replies/price-row.row_root` | 12 | Compile replies | when a scored proof is compiled |
| `replies/price-row.versions_full` | 1 | Compile replies | when a scored proof is compiled |
| `replies/price-row.versions_pending` | 4 | Compile replies | when a scored proof is compiled |
| `replies/price-row.vs_best` | 3 | Compile replies | when a scored proof is compiled |
| `replies/price-row.vs_node` | 3 | Compile replies | when a scored proof is compiled |
| `replies/team.anchor_hole` | 1 | Tool replies | when the matching tool result occurs |
| `replies/team.anchor_merge` | 1 | Tool replies | when the matching tool result occurs |
| `replies/team.anchor_node` | 1 | Tool replies | when the matching tool result occurs |
| `replies/team.anchor_steps` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.author_sol` | 1 | Tool replies | when the matching tool result occurs |
| `replies/team.await_cancel_empty` | 6 | Tool replies | when the matching tool result occurs |
| `replies/team.await_cancel_summary` | 8 | Tool replies | when the matching tool result occurs |
| `replies/team.await_card` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.await_check` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.await_finding` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.await_finding_checked` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.await_head` | 4 | Tool replies | when the matching tool result occurs |
| `replies/team.await_no_work` | 12 | Tool replies | when the matching tool result occurs |
| `replies/team.await_report` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.await_running` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.await_settled` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.await_settled_reason` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.await_stopped` | 4 | Tool replies | when the matching tool result occurs |
| `replies/team.cancel_done` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.card_compare` | 14 | Tool replies | when the matching tool result occurs |
| `replies/team.card_compare_node` | 7 | Tool replies | when the matching tool result occurs |
| `replies/team.card_empty` | 7 | Tool replies | when the matching tool result occurs |
| `replies/team.card_field` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.card_field_long` | 25 | Tool replies | when the matching tool result occurs |
| `replies/team.card_floor` | 59 | Tool replies | when the matching tool result occurs |
| `replies/team.card_head` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.card_saved` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.card_unmeasured` | 28 | Tool replies | when the matching tool result occurs |
| `replies/team.delegate_messaged` | 8 | Tool replies | when the matching tool result occurs |
| `replies/team.delegate_resumed` | 11 | Tool replies | when the matching tool result occurs |
| `replies/team.delegate_reused` | 7 | Tool replies | when the matching tool result occurs |
| `replies/team.delegate_started` | 13 | Tool replies | when the matching tool result occurs |
| `replies/team.gap_started` | 23 | Tool replies | when the matching tool result occurs |
| `replies/team.gap_structure_task` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.gap_structure_task_none` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.idle_ended` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.idle_ended_job` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.idle_fill` | 39 | Tool replies | when the matching tool result occurs |
| `replies/team.idle_slots` | 6 | Tool replies | when the matching tool result occurs |
| `replies/team.island_best` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.island_best_heartbeats` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.island_best_tokens` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.island_continue` | 20 | Tool replies | when the matching tool result occurs |
| `replies/team.island_continue_heartbeats` | 14 | Tool replies | when the matching tool result occurs |
| `replies/team.island_continue_tokens` | 21 | Tool replies | when the matching tool result occurs |
| `replies/team.island_line` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.island_line_axis` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.island_new_structure` | 19 | Tool replies | when the matching tool result occurs |
| `replies/team.island_none` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.island_open` | 8 | Tool replies | when the matching tool result occurs |
| `replies/team.job_card` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.job_failed` | 16 | Tool replies | when the matching tool result occurs |
| `replies/team.job_line` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.job_open_ask` | 4 | Tool replies | when the matching tool result occurs |
| `replies/team.job_queued` | 24 | Tool replies | when the matching tool result occurs |
| `replies/team.job_task` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.jobs_head` | 12 | Tool replies | when the matching tool result occurs |
| `replies/team.jobs_none` | 6 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_auto_task` | 26 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_continue` | 24 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_hint` | 37 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_new_node` | 6 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_new_nodes` | 32 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_role_heartbeats` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_role_score` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_role_tokens` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.merge_started` | 15 | Tool replies | when the matching tool result occurs |
| `replies/team.message_acted` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.message_delivered` | 6 | Tool replies | when the matching tool result occurs |
| `replies/team.message_queued` | 8 | Tool replies | when the matching tool result occurs |
| `replies/team.message_status_line` | 7 | Tool replies | when the matching tool result occurs |
| `replies/team.node_scored` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.node_unscored` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.nodes_none` | 4 | Tool replies | when the matching tool result occurs |
| `replies/team.nodes_summary` | 4 | Tool replies | when the matching tool result occurs |
| `replies/team.open_ask_line` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_axis` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_head` | 17 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_node` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_node_base` | 12 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_nodes_head` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_none` | 18 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_own_step` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_row` | 16 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_same` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_unmatched` | 29 | Tool replies | when the matching tool result occurs |
| `replies/team.recipe_unpriced` | 19 | Tool replies | when the matching tool result occurs |
| `replies/team.reject` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.reject_bare` | 3 | Tool replies | when the matching tool result occurs |
| `replies/team.role_family` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.role_heartbeats` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.role_merge` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.role_proof` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.role_step` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.role_tokens` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.role_trim` | 2 | Tool replies | when the matching tool result occurs |
| `replies/team.steer_best` | 9 | Tool replies | when the matching tool result occurs |
| `replies/team.steer_task` | 4 | Tool replies | when the matching tool result occurs |
| `replies/team.token_short` | 36 | Tool replies | when the matching tool result occurs |
| `replies/team.token_short_step` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.toolchain_fail` | 45 | Tool replies | when the matching tool result occurs |
| `replies/team.toolchain_fail_best` | 7 | Tool replies | when the matching tool result occurs |
| `replies/team.toolchain_fail_line` | 8 | Tool replies | when the matching tool result occurs |
| `replies/team.toolchain_fail_none` | 5 | Tool replies | when the matching tool result occurs |
| `replies/team.trim_continue` | 12 | Tool replies | when the matching tool result occurs |
| `replies/team.trim_line` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.best_all_pin` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.best_provisional` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.by_author` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.closest_saved` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_best` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_delta` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_filed` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_heartbeat_delta` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_input` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_item` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_not_comparable` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_nudge` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.compile_verification` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_disclaimer` | 21 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_failed` | 12 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_head` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_kind_elab` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_kind_instance` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_kind_kernel` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_kind_reduce` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_kind_simp` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_kind_unify` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_line` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_none` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_not_closed` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.diagnose_part` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.duplicate` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_branches` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_goal` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_goals_more` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_goals_same` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_item` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_main_goal_open` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.error_same` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.errors_incomplete` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_combined` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_draft` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_fill` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_focus` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_merge` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_root` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.filing_splice` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.from_empty` | 26 | Tool replies | when the matching tool result occurs |
| `replies/tools.from_new_mixed` | 34 | Tool replies | when the matching tool result occurs |
| `replies/tools.from_unknown_parent` | 24 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_cases_omitted` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_hyps_omitted` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_item` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_line_range` | 14 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_map_case` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_map_untagged` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.goal_untagged` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_pending` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_inside` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_inside_step` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_pointer` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_step` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_steps` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_total` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.hb_view_total_ref` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.hole_item` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.lean_messages` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_archive` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_best` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_best_head` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_case_bodies` | 25 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_effort` | 12 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_hole` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_hole_goal` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_holes_head` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_lines_note` | 34 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_origin_from` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_origin_root` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_quiet_line` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_quiet_lines_cols` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_quiet_lines_head` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_quiet_lines_note` | 27 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_recent` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_recent_head` | 18 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_recent_salvage` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_reference` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_repeated_head` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_repeated_line` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_routes` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_shape` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_shapes` | 38 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_step` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_steps_cols` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_steps_head` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_steps_legend` | 40 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_steps_more` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_steps_untried` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_steps_untried_item` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_tactic_line` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.map_tactic_lines_head` | 22 | Tool replies | when the matching tool result occurs |
| `replies/tools.merge_hint` | 32 | Tool replies | when the matching tool result occurs |
| `replies/tools.merge_offer` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.no_goal` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.open_holes` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_broken` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_closed` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_ineligible` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_sketch` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_sketch_one` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_sketch_open` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.outcome_timeout` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.own_theorem` | 12 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau_axes` | 14 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau_costly` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau_families` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau_family` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau_push` | 19 | Tool replies | when the matching tool result occurs |
| `replies/tools.plateau_step` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.price` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_diff` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_experiment` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_experiment_ambiguous` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_experiment_missing` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_handle_no_lean` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_hole` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_node_form` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_node_source` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_outline_cols` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_outline_cut` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_outline_hint` | 19 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_outline_row` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_price_row` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_range` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_ref_clash` | 26 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_ref_unknown` | 35 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_source` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_step` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_step_after` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_step_before` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_target_clash` | 19 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_target_none` | 22 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_cols` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_head` | 26 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_measuring` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_more` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_pending` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_row` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_total` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_tree_total_floor` | 26 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_unknown_decl` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_unknown_experiment` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_unknown_handle` | 50 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_view_extra` | 16 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_view_handle` | 24 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_view_hole` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.read_view_needs_node` | 16 | Tool replies | when the matching tool result occurs |
| `replies/tools.refresh_tail` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.repeat_fact` | 16 | Tool replies | when the matching tool result occurs |
| `replies/tools.reshape_island` | 37 | Tool replies | when the matching tool result occurs |
| `replies/tools.run_stopped_note` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.same_as_author` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.same_diagnostic` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.same_goal` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_also` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_ambiguous_anchor` | 19 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_anchor` | 38 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_anchor_changed` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_form` | 26 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_hole` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_lines` | 34 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_node` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_other` | 12 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_scope` | 22 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_anchor_steps` | 41 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_best` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_cancelled` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_decl_cost` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_delta` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_experiment` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_failed` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_filed_unpromoted` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_forbidden` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_general_only` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_helper_lines` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_inconclusive` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_inconclusive_status` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_info_cols` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_info_row` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_message` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_not_promoted` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_not_promoted_anchor` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_ok` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_process_failed` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_promoted` | 8 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_repeat` | 12 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_result` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_result_body` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_steps_count` | 28 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_steps_line` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_timeout` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.scratch_unknown_names` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_absent_names` | 14 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_absent_none` | 18 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_absent_table` | 15 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_cols` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_empty_name` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_empty_text` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_empty_type` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_form` | 17 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_head` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_hint` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_miss` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_missing` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_place` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_reread` | 18 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_reread_none` | 27 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_result` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.search_row` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.section_cards` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.section_map` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.section_result` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.section_updates` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.signature_clipped` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.source_line` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.timeout` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_draft` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_empty_after_decl` | 20 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_fill` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_head` | 9 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_line` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_repeat_head` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_repeat_line` | 7 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_shape_head` | 16 | Tool replies | when the matching tool result occurs |
| `replies/tools.token_splice` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_closed` | 1 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_error` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_goals_cut` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_item` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_open` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_replaces` | 22 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_replaces_inner` | 39 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_replaces_step` | 32 | Tool replies | when the matching tool result occurs |
| `replies/tools.try_timeout` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_diff_head` | 11 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_diff_item` | 5 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_diff_none` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_disclaimer` | 48 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_failed` | 12 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_head` | 13 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_item` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_none` | 10 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_plumbing` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_retry` | 16 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_grind_apps` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_grind_matches` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_grind_splits` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_instances` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_kernel` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_reduction` | 2 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_simp_tried` | 6 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_simp_used` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_section_unifier` | 3 | Tool replies | when the matching tool result occurs |
| `replies/tools.unfolds_step` | 4 | Tool replies | when the matching tool result occurs |
| `replies/tools.warnings_more` | 5 | Tool replies | when the matching tool result occurs |
| `skill/SKILL` | 358 | Agent skill instructions | once per run |
| `skill/lean-facts` | 145 | Agent skill instructions | once per run |
| `tools/await_results.description` | 27 | Model tool definitions | every request |
| `tools/await_results.params.cursor` | 9 | Model tool definitions | every request |
| `tools/await_results.params.job_ids` | 15 | Model tool definitions | every request |
| `tools/cancel.description` | 13 | Model tool definitions | every request |
| `tools/cancel.params.job_id` | 6 | Model tool definitions | every request |
| `tools/card.description` | 76 | Model tool definitions | every request |
| `tools/card.params.asks` | 9 | Model tool definitions | every request |
| `tools/card.params.focus` | 15 | Model tool definitions | every request |
| `tools/compile.description` | 45 | Model tool definitions | every request |
| `tools/compile.params.base` | 16 | Model tool definitions | every request |
| `tools/compile.params.check` | 11 | Model tool definitions | every request |
| `tools/compile.params.drafts` | 21 | Model tool definitions | every request |
| `tools/compile.params.fill` | 7 | Model tool definitions | every request |
| `tools/compile.params.fill_hole` | 6 | Model tool definitions | every request |
| `tools/compile.params.fill_text` | 5 | Model tool definitions | every request |
| `tools/compile.params.from` | 37 | Model tool definitions | every request |
| `tools/compile.params.idea` | 9 | Model tool definitions | every request |
| `tools/compile.params.merge` | 6 | Model tool definitions | every request |
| `tools/compile.params.merge_base` | 8 | Model tool definitions | every request |
| `tools/compile.params.merge_from` | 5 | Model tool definitions | every request |
| `tools/compile.params.merge_step` | 5 | Model tool definitions | every request |
| `tools/compile.params.merge_take` | 6 | Model tool definitions | every request |
| `tools/compile.params.move` | 23 | Model tool definitions | every request |
| `tools/compile.params.node` | 3 | Model tool definitions | every request |
| `tools/compile.params.splice` | 8 | Model tool definitions | every request |
| `tools/compile.params.splice_base` | 8 | Model tool definitions | every request |
| `tools/compile.params.splice_steps` | 6 | Model tool definitions | every request |
| `tools/compile.params.splice_text` | 6 | Model tool definitions | every request |
| `tools/compile.params.when` | 23 | Model tool definitions | every request |
| `tools/delegate.description` | 69 | Model tool definitions | every request |
| `tools/delegate.params.at` | 24 | Model tool definitions | every request |
| `tools/delegate.params.at_hole` | 12 | Model tool definitions | every request |
| `tools/delegate.params.at_node` | 4 | Model tool definitions | every request |
| `tools/delegate.params.at_nodes` | 17 | Model tool definitions | every request |
| `tools/delegate.params.at_steps` | 13 | Model tool definitions | every request |
| `tools/delegate.params.idea` | 20 | Model tool definitions | every request |
| `tools/delegate.params.job_id` | 15 | Model tool definitions | every request |
| `tools/delegate.params.objective` | 29 | Model tool definitions | every request |
| `tools/delegate.params.scope` | 142 | Model tool definitions | every request |
| `tools/delegate.params.task` | 52 | Model tool definitions | every request |
| `tools/diagnose.description` | 95 | Model tool definitions | every request |
| `tools/diagnose.params.against` | 18 | Model tool definitions | every request |
| `tools/diagnose.params.measure` | 58 | Model tool definitions | every request |
| `tools/diagnose.params.node` | 9 | Model tool definitions | every request |
| `tools/goal.description` | 41 | Model tool definitions | every request |
| `tools/goal.params.hole` | 6 | Model tool definitions | every request |
| `tools/goal.params.line` | 9 | Model tool definitions | every request |
| `tools/goal.params.node` | 11 | Model tool definitions | every request |
| `tools/goal.params.try` | 10 | Model tool definitions | every request |
| `tools/ideas.description` | 108 | Model tool definitions | every request |
| `tools/ideas.params.idea` | 8 | Model tool definitions | every request |
| `tools/ideas.params.node` | 8 | Model tool definitions | every request |
| `tools/ideas.params.step` | 9 | Model tool definitions | every request |
| `tools/ideas.params.tactic` | 15 | Model tool definitions | every request |
| `tools/jobs.description` | 15 | Model tool definitions | every request |
| `tools/jobs.params.job_ids` | 9 | Model tool definitions | every request |
| `tools/patterns.description` | 111 | Model tool definitions | every request |
| `tools/patterns.params.node` | 5 | Model tool definitions | every request |
| `tools/patterns.params.position` | 17 | Model tool definitions | every request |
| `tools/patterns.params.step` | 9 | Model tool definitions | every request |
| `tools/patterns.params.text` | 10 | Model tool definitions | every request |
| `tools/read.description` | 17 | Model tool definitions | every request |
| `tools/read.params.against` | 6 | Model tool definitions | every request |
| `tools/read.params.experiment` | 23 | Model tool definitions | every request |
| `tools/read.params.handle` | 13 | Model tool definitions | every request |
| `tools/read.params.hole` | 15 | Model tool definitions | every request |
| `tools/read.params.node` | 8 | Model tool definitions | every request |
| `tools/read.params.ref` | 21 | Model tool definitions | every request |
| `tools/read.params.step` | 9 | Model tool definitions | every request |
| `tools/read.params.view` | 17 | Model tool definitions | every request |
| `tools/run.description` | 116 | Model tool definitions | every request |
| `tools/run.params.code` | 6 | Model tool definitions | every request |
| `tools/scratch.description` | 67 | Model tool definitions | every request |
| `tools/scratch.params.at` | 45 | Model tool definitions | every request |
| `tools/scratch.params.at_hole` | 14 | Model tool definitions | every request |
| `tools/scratch.params.at_lines` | 26 | Model tool definitions | every request |
| `tools/scratch.params.code` | 22 | Model tool definitions | every request |
| `tools/scratch.params.from` | 48 | Model tool definitions | every request |
| `tools/scratch.params.helpers` | 25 | Model tool definitions | every request |
| `tools/scratch.params.idea` | 9 | Model tool definitions | every request |
| `tools/scratch.params.note` | 3 | Model tool definitions | every request |
| `tools/scratch.params.replacement` | 13 | Model tool definitions | every request |
| `tools/search.description` | 12 | Model tool definitions | every request |
| `tools/search.params.after` | 6 | Model tool definitions | every request |
| `tools/search.params.kind` | 7 | Model tool definitions | every request |
| `tools/search.params.queries` | 7 | Model tool definitions | every request |
<!-- budget:end -->
