"""Notes for a future adapter that reads pre-v10 run directories. Nothing here is imported or run.

Each block is a branch deleted from the core in T10d (runs are stamped `run_schema: "v10"`), copied as it was,
with one line saying which old shape it read and from which file.
"""

# L1. Synthetic check id. Pre-v8 ledger.jsonl "verification" rows have no `check_id`; the execution identity
# was synthesized from job and evaluation ids. Sites: orchestration._open_checks, orchestration.note_verification,
# recovery_proofs, campaign (three sites), all reading ledger.jsonl.
#
#     execution = row.get("check_id") or f"legacy:{job_id}:{evaluation_id}"
#     check_id = check_id or f"legacy:{job_id}:{evaluation_id}"
#     execution = item.get("check_id") or f"legacy:{item['job_id']}:{key}"        # campaign, also re-stamped the row
#     latest[(item["job_id"], execution)] = {**item, "check_id": execution}
#
# Same idea in arena/viewer_data.py (ledger.jsonl "phase" and "job" lifecycle rows without phase_id / job_id):
#
#     identifier = event.get("phase_id") or f"legacy:{event.get('phase')}"
#     identifier = event.get("job_id") or f"legacy:{event.get('phase')}:{event.get('job')}:{event.get('proof_id')}"

# L2. Spend-limit keys. run-config.json (and cost.json reports) of v7 and earlier said `soft_cap_usd` or
# `hard_cap_usd` instead of `limit_usd`. Sites: summary.configured_cap, summary.build_summary, replay._limit_usd.
#
# def configured_cap(config: dict) -> float | None:
#     return config.get("limit_usd") or config.get("soft_cap_usd") or config.get("hard_cap_usd")
#
#     cap_value = (
#         report.get("limit_usd") or configured_cap(config) or report.get("soft_cap_usd") or report.get("hard_cap_usd")
#     )
#
#     for key in ("limit_usd", "soft_cap_usd", "hard_cap_usd"):   # replay._limit_usd
#         value = config.get(key)

# L3. Pre-v8 accounting without control.jsonl: spend came from cost-ledger.jsonl "settle" rows (and Pi's cost.json),
# not from the shared control.jsonl. Sites: summary.cost_report_from_ledger / build_summary / unknown_settlements,
# cli/run.finish.
#
# def cost_report_from_ledger_runner_reconstruction(directory):          # summary.cost_report_from_ledger tail
#     session = session_spend(directory)
#     spend = ledger_spend(_jsonl(directory / "cost-ledger.jsonl"), session["usd"] if session else None)
#     config = _read_json(directory / "run-config.json")
#     return {"theorem": config.get("theorem"), "model": config.get("model"), "limit_usd": configured_cap(config),
#             "spent_usd": spend["spent_usd"], "written_by": "runner_ledger_reconstruction"}
#
#     shared_accounting = (directory / "control.jsonl").is_file()          # summary.build_summary
#     report = (cost_report_from_ledger(directory) if shared_accounting
#               else (_read_json(directory / "cost.json") or cost_report_from_ledger(directory)))
#     spent = reported_spend if shared_accounting else max(reported_spend, recon["spent_usd"])
#
#     settles = [event for event in cost_events if event.get("kind") == "settle"]   # unknown_settlements, no control.jsonl
#     resolved = {str(event["id"]) for event in settles if event.get("usage_known") is not False and event.get("id")}
#     unknown = {str(event.get("id") or f"row-{index}") for index, event in enumerate(settles)
#                if event.get("usage_known") is False and str(event.get("id") or "") not in resolved}
#     return len(unknown)
#
#     elif not report_path.exists() or report_path.stat().st_mtime < segment_started:      # cli/run.finish
#         report_path.write_text(json.dumps(cost_report_from_ledger(directory), indent=2) + "\n")
#         print("Pi wrote no cost report for this segment; reconstructed it from the cost journal", file=sys.stderr)

# L4. Historical settlement replay. Pi session_start (arena.ts) replayed every cost-ledger.jsonl "settle" row
# lacking `shared_authority: "control.jsonl"` into control.jsonl through settleProviderUsage, so a pre-v8 run
# resumed with its spend in the shared authority.
#
#     for (const item of costEvents().filter(item => item.kind === "settle" && item.shared_authority !== "control.jsonl")) {
#       if (typeof item.id !== "string") throw new Error("Historical settlement has no request identity");
#       const usage = item.usage_known !== false && typeof item.usd === "number" && Number.isFinite(item.usd) && item.usd >= 0
#         ? { cost: { total: item.usd }, legacy_journal: item } : { legacy_journal: item };
#       await settleProviderUsage(runDirectory, {
#         runId,
#         actorId: typeof item.actor_id === "string" ? item.actor_id : "sol",
#         sessionId: typeof item.session_id === "string" ? item.session_id : runId,
#         ...(typeof item.job_id === "string" ? { jobId: item.job_id } : {}),
#       }, [item.id], usage);
#     }

# L5. `orphan_stream`: the old source name of compaction settle rows in cost-ledger.jsonl (summary.COMPACTION_SOURCES).
#
# COMPACTION_SOURCES = ("compaction", "orphan_stream")

# L6. Routes legacy order. arena/routes.py route_table read ledger.jsonl "route" rows of old ledgers where the
# reference could follow attempts that had already opened its route (the branch is order-agnostic and stays; only
# the comment and an "older ledger marks it credited" remark were removed).

# L7. read_session_info: stub for per-run Lean session records (session.json) that pre-v9 run directories owned;
# the machine-wide service replaced them. cli/campaigns.recorded_pids parsed pid/pids/pgids from it.
#
# def read_session_info(directory: Path) -> dict:
#     return {}
#
#     info = read_session_info(directory)
#     pids, pgids = [], []
#     for key, bucket in (("pid", pids), ("pids", pids), ("pgids", pgids)):
#         value = info.get(key)
#         for item in value if isinstance(value, list) else [value]:
#             if item is not None:
#                 with suppress(TypeError, ValueError):
#                     bucket.append(int(item))
#     return sorted(set(pids)), sorted(set(pgids))

# Other: run_control.run_threshold / _projection fell back to the models.yaml ceiling (and an empty RunConfig) when
# run-config.json was missing or unstamped; they now raise RunSchemaError through open_run.
#
#     except (RunSchemaError, ValueError, TypeError, InvalidOperation): return ceiling
#     except RunSchemaError:  config = RunConfig(run_schema=RUN_SCHEMA)
