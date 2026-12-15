"""Run an auditable research cycle without changing production or promoting models."""

import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

from work.model_lab.candidate_attribute_evidence import ATTRIBUTE_SOURCES
from work.model_lab.walk_forward_draws import ROOT


AGE_SOURCE_ID = "ircc_candidates_age_csv"
CANDIDATE_ANALYSES = {
    AGE_SOURCE_ID: ("work.model_lab.candidate_age_evidence", "--age-sha256"),
    **{source_id: ("work.model_lab.candidate_attribute_evidence", "--sha256")
       for source_id in ATTRIBUTE_SOURCES},
}
SUCCESSFUL_SOURCE_STATUSES = {"baseline", "changed", "unchanged"}


CODE_FILES = (
    "work/model_lab/research_cycle.py", "work/model_lab/source_monitor.py",
    "work/model_lab/candidate_age_evidence.py", "work/model_lab/candidate_attribute_evidence.py",
    "work/model_lab/source_evidence_import.py",
    "work/model_lab/walk_forward_draws.py", "work/model_lab/expert_meeting.py",
    "work/model_lab/pool_band_walk_forward.py", "work/model_lab/collaborative_walk_forward.py",
    "work/model_lab/research_references.py", "work/model_lab/research_advancement.py",
    "work/model_lab/category_reliability.py", "work/model_lab/size_challenger.py", "work/model_lab/pnp_walk_forward.py",
    "work/model_lab/snapshot_vintage_audit.py", "work/model_lab/third_party_vintage_audit.py",
    "work/model_lab/integration_audit.py",
    "work/model_lab/synthetic_evidence.py",
    "work/model_lab/rebuild_pool_walkforward.py", "work/model_lab/snapshot_publication.py",
    "work/model_lab/daily_timing.py", "work/model_lab/reconstruct_pool.py",
    "work/model_lab/pool_replay.py", "work/model_lab/lmi_policy.py",
    "work/bt/backtest2026.py", "work/sandbox/src/engine.py", "work/sandbox/src/run.py",
    "work/sandbox/src/tables.py", "work/sandbox/src/final_bt.py",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_stage(name, command, folder, artifact=None):
    started = datetime.now(timezone.utc).isoformat()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    log = folder / f"{name}.log"
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    stage = {
        "started_at": started, "finished_at": datetime.now(timezone.utc).isoformat(),
        "command": command, "exit_code": result.returncode, "log": log.name,
        "status": "ok" if result.returncode == 0 else "failed",
    }
    if result.returncode == 0 and artifact is not None:
        if not artifact.is_file():
            stage.update(status="failed", error="Expected artifact was not created")
        else:
            try:
                json.loads(artifact.read_text(encoding="utf-8"))
            except (UnicodeError, json.JSONDecodeError) as exc:
                stage.update(status="failed", error=f"Invalid JSON artifact: {exc}")
            else:
                stage["artifact"] = str(artifact.relative_to(folder))
                stage["artifact_sha256"] = digest(artifact)
    return stage


@contextmanager
def isolated_candidate_capture(source_dir, source_report):
    source_ids = set(CANDIDATE_ANALYSES) | {"ircc_candidates_catalog"}
    rows = [row for row in source_report.get("sources", []) if row.get("id") in source_ids]
    with tempfile.TemporaryDirectory(prefix="drawsight-candidate-capture-") as temp:
        capture_dir = Path(temp)
        observations = capture_dir / "observations"
        snapshots = capture_dir / "snapshots"
        observations.mkdir()
        snapshots.mkdir()
        report_path = observations / f"{uuid.uuid4().hex}.json"
        report_path.write_text(json.dumps({"sources": rows}, indent=2) + "\n", encoding="utf-8")
        for row in rows:
            if row.get("status") not in SUCCESSFUL_SOURCE_STATUSES:
                continue
            source_hash = row.get("sha256")
            if not isinstance(source_hash, str) or len(source_hash) != 64 or any(
                    character not in "0123456789abcdef" for character in source_hash):
                raise ValueError(f"Invalid source content hash: {row.get('id')}")
            blob = source_dir / "snapshots" / source_hash
            if blob.is_symlink():
                raise ValueError(f"Candidate source snapshot is a symbolic link: {source_hash}")
            data = blob.read_bytes()
            if hashlib.sha256(data).hexdigest() != source_hash:
                raise ValueError(f"Candidate source snapshot hash mismatch: {source_hash}")
            (snapshots / source_hash).write_bytes(data)
        yield capture_dir


def summarize_candidate_sources(source_dir, source_report, folder, python):
    source_rows = {}
    for row in source_report.get("sources", []):
        source_id = row.get("id")
        if source_id in CANDIDATE_ANALYSES or source_id == "ircc_candidates_catalog":
            if source_id in source_rows:
                report = {"schema_version": 1, "sources": {},
                          "error": f"Duplicate source observation: {source_id}"}
                artifact = folder / "candidate_attributes.json"
                artifact.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
                return ({"status": "failed", "error": report["error"],
                         "artifact": artifact.name, "artifact_sha256": digest(artifact)}, report)
            source_rows[source_id] = row

    catalog = source_rows.get("ircc_candidates_catalog", {})
    outcomes = {}
    child_failed = False
    try:
        with isolated_candidate_capture(source_dir, source_report) as capture_dir:
            for source_id, (module, hash_argument) in sorted(CANDIDATE_ANALYSES.items()):
                source = source_rows.get(source_id)
                if source is None or source.get("status") not in SUCCESSFUL_SOURCE_STATUSES:
                    outcomes[source_id] = {
                        "status": "unavailable",
                        "reason": (source.get("error") if source else None) or
                                  "No successful source observation was captured in this cycle.",
                    }
                    continue
                if source_id == AGE_SOURCE_ID and catalog.get("status") not in SUCCESSFUL_SOURCE_STATUSES:
                    outcomes[source_id] = {
                        "status": "blocked",
                        "reason": catalog.get("error") or
                                  "The required official candidate-dataset catalog was not captured.",
                    }
                    continue
                source_hash = source.get("sha256")
                if not isinstance(source_hash, str) or len(source_hash) != 64 or any(
                        character not in "0123456789abcdef" for character in source_hash):
                    outcomes[source_id] = {"status": "failed", "reason": "Invalid source content hash."}
                    child_failed = True
                    continue
                artifact = folder / f"candidate_{source_id}.json"
                stage_name = f"candidate_{source_id}"
                command = [python, "-m", module, "--source-dir", str(capture_dir)]
                if module.endswith("candidate_attribute_evidence"):
                    command.extend(["--source-id", source_id])
                command.extend([hash_argument, source_hash, "--output", str(artifact)])
                stage = run_stage(stage_name, command, folder, artifact)
                if stage["status"] == "ok":
                    outcomes[source_id] = {
                        "status": "ok", "artifact": stage["artifact"],
                        "sha256": stage["artifact_sha256"], "log": stage["log"],
                    }
                else:
                    child_failed = True
                    outcomes[source_id] = {
                        "status": "failed", "reason": stage.get("error", "Analysis failed."),
                        "log": stage.get("log"),
                    }
    except (OSError, ValueError) as exc:
        child_failed = True
        for source_id in CANDIDATE_ANALYSES:
            source = source_rows.get(source_id)
            if source is not None and source.get("status") in SUCCESSFUL_SOURCE_STATUSES:
                outcomes[source_id] = {"status": "failed", "reason": str(exc)}
            else:
                outcomes[source_id] = {
                    "status": "unavailable",
                    "reason": (source.get("error") if source else None) or
                              "No successful source observation was captured in this cycle.",
                }

    missing = any(value["status"] != "ok" for value in outcomes.values())
    report = {
        "schema_version": 1,
        "source_report_sha256": digest(folder / "sources.json"),
        "sources": outcomes,
        "limitations": [
            "These are descriptive invited-candidate aggregates, not active-pool distributions.",
            "Suppressed, rounded and unreported cells remain uncertain; no missing values are imputed.",
            "Capture timestamps and hashes do not establish historical publication vintages.",
            "Results do not update production inputs, forecasts or weights and do not authorize promotion.",
        ],
    }
    artifact = folder / "candidate_attributes.json"
    artifact.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    status = "failed" if child_failed else ("degraded" if missing else "ok")
    stage = {
        "status": status, "artifact": artifact.name, "artifact_sha256": digest(artifact),
    }
    if child_failed:
        stage["error"] = "One or more captured candidate datasets failed analysis."
    elif missing:
        stage["reason"] = "One or more candidate datasets were unavailable or lacked required metadata."
    return stage, report


def review_findings(collaborative, pool, sources, reconstruction=None, references=None, advancement=None,
                    additional_reconstructions=(), candidate_attributes=None):
    """Produce review prompts, not automatic model-selection decisions."""
    findings = []
    if sources is None:
        findings.append({"kind": "evidence_gap", "detail": "Official sources were not checked in this cycle."})
    else:
        unavailable = [r["id"] for r in sources["sources"] if r["status"] == "unavailable"]
        changed = [r["id"] for r in sources["sources"] if r["status"] == "changed"]
        if unavailable:
            findings.append({"kind": "evidence_gap", "detail": "Official sources unavailable",
                             "sources": unavailable})
        if changed:
            findings.append({"kind": "source_review", "detail": "Source changes require independent verification before use",
                             "sources": changed})
        findings.append({"kind": "evidence_gap", "detail": "Official source coverage is incomplete",
                         "coverage_gaps": sources["known_coverage_gaps"]})
    if candidate_attributes:
        analyzed = [source_id for source_id, value in candidate_attributes["sources"].items()
                    if value["status"] == "ok"]
        missing = [source_id for source_id, value in candidate_attributes["sources"].items()
                   if value["status"] != "ok"]
        findings.append({
            "kind": "candidate_attribute_evidence",
            "analyzed_sources": analyzed,
            "coverage_gaps": missing,
            "detail": "Summaries describe invited candidates, not the active pool, and are research-only.",
        })
    if collaborative:
        if sources:
            for source in sources["sources"]:
                feed = source.get("rounds")
                if feed and feed["latest_draw_date"] != collaborative["latest_input_date"]:
                    findings.append({
                        "kind": "data_mismatch",
                        "detail": "Review official and local latest dates before ingesting changes.",
                        "source_latest": feed["latest_draw_date"],
                        "local_latest": collaborative["latest_input_date"],
                    })
        for start, summary in collaborative["summaries"].items():
            if summary["overall"] is None:
                continue
            metrics = summary["overall"]
            findings.append({
                "kind": "category_comparison", "start": start, "rounds": metrics["n"],
                "cutoff_mae": metrics["cutoff_committee_mae"],
                "size_mae": {"previous_size": metrics["size_last_mae"], "shared_size": metrics["size_shared_mae"]},
                "detail": "Explore differences on common samples; do not promote from retrospective scores.",
            })
            for kind, values in summary["by_type"].items():
                if values["n"] >= 5 and values["cutoff_committee_mae"]["shared_size"] > values["cutoff_committee_mae"]["last_size"]:
                    findings.append({
                        "kind": "category_regression_review", "start": start, "category": kind,
                        "rounds": values["n"], "cutoff_mae": values["cutoff_committee_mae"],
                        "detail": "Investigate the shared-size regression; this is exploratory, not a significance test.",
                    })
        findings.append({
            "kind": "coverage_gap", "detail": "Draws without earlier same-type history were excluded",
            "excluded_count": len(collaborative["excluded"]),
        })
    if pool:
        for start, metrics in pool["summaries"].items():
            if metrics:
                findings.append({
                    "kind": "pool_comparison", "start": start, "snapshots": metrics["snapshots"],
                    "band_mae": metrics["mean_band_mae"], "total_mae": metrics["total_pool_mae"],
                    "detail": "Compare total and band errors together; neither validates individual profiles.",
                })
    for candidate in ([reconstruction] if reconstruction else []) + list(additional_reconstructions):
        snapshots = candidate["snapshots"]
        if snapshots:
            latest = snapshots[-1]
            bands = latest["bands"]
            findings.append({
                "kind": "retrospective_reconciliation",
                "as_of": latest["as_of"], "seed": candidate["seed"],
                "actual_total": latest["actual_total"], "before_total": latest["before_total"],
                "after_total": latest["after_total"],
                "before_mean_band_absolute_error": sum(abs(b["before"] - b["actual"]) for b in bands) / len(bands),
                "after_mean_band_absolute_error": sum(abs(b["after"] - b["actual"]) for b in bands) / len(bands),
                "detail": "Reconciliation uses retrospective data; agreement does not validate hidden individuals.",
            })
    if references:
        needs_review = [
            r["id"] for r in references["sources"]
            if r["status"] in ("changed", "unavailable") or not all(r.get("anchors_found", {}).values())
        ]
        if needs_review:
            findings.append({
                "kind": "research_reference_review", "sources": needs_review,
                "detail": "Review changed, unavailable or altered research references before applying ideas.",
            })
        findings.append({"kind": "research_coverage_gap", "coverage_gaps": references["coverage_gaps"]})
    else:
        findings.append({"kind": "research_coverage_gap", "detail": "External research references were not checked."})
    if advancement:
        findings.append({
            "kind": "advancement_challenger", "summaries": advancement["summaries"],
            "temporal_audit": advancement["temporal_audit"], "review_status": advancement["review_status"],
            "detail": "Historical selection is exploratory; future holdout and independent verification are required. "
                      "Escalate unresolved evidence or failed safety checks.",
        })
    return findings


def run_cycle(rounds, output_root, source_state, offline=False, confirmed_through=None,
              evidence=None, reconstruct_as_of=None, seed=7, extra_seeds=(),
              research_catalog=None, research_queries=(), third_party_archive=None):
    started = datetime.now(timezone.utc)
    run_id = started.strftime("%Y%m%dT%H%M%S.%fZ") + "-" + uuid.uuid4().hex[:8]
    folder = output_root / run_id
    folder.mkdir(parents=True, exist_ok=False)
    rounds = rounds.resolve()
    input_hash = digest(rounds)
    code_hashes = {path: digest(ROOT / path) for path in CODE_FILES}
    catalog_hash = digest(research_catalog) if research_catalog else None
    python = sys.executable
    stages = {}

    def execute(name, module, args, artifact=None):
        stage = run_stage(name, [python, "-m", module, *map(str, args)], folder, artifact)
        stages[name] = stage
        if stage["status"] != "ok" or artifact is None:
            return None
        return json.loads(artifact.read_text(encoding="utf-8"))

    sources = None
    references = None
    candidate_attributes = None
    if offline:
        stages["sources"] = {"status": "skipped", "reason": "explicit offline mode"}
        stages["research_references"] = {"status": "skipped", "reason": "explicit offline mode"}
    else:
        source_dir = source_state.resolve()
        source_dir.mkdir(parents=True, exist_ok=True)
        artifact = source_dir / "latest_report.json"
        with (source_dir / ".research_cycle.lock").open("a", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            source_stage = run_stage(
                "sources", [python, "-m", "work.model_lab.source_monitor", "--state-dir", str(source_dir)],
                folder,
            )
            if artifact.is_file():
                try:
                    candidate = json.loads(artifact.read_text(encoding="utf-8"))
                    checked_at = datetime.fromisoformat(candidate["checked_at"])
                    if checked_at >= datetime.fromisoformat(source_stage["started_at"]):
                        sources = candidate
                        saved_report = folder / "sources.json"
                        saved_report.write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")
                        source_stage["artifact"] = saved_report.name
                        source_stage["artifact_sha256"] = digest(saved_report)
                except (KeyError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
                    source_stage.update(status="failed", error=f"Invalid source report: {exc}")
        stages["sources"] = source_stage
        if sources is not None:
            if source_stage["exit_code"] == 1 and any(r["status"] == "unavailable" for r in sources["sources"]):
                source_stage["status"] = "degraded"
        elif source_stage["status"] == "ok":
            source_stage.update(status="failed", error="A fresh source report was not created")
        artifact = folder / "research_references.json"
        reference_args = [python, "-m", "work.model_lab.research_references", "--state-dir",
                          str(source_dir / "research_references"), "--output", str(artifact)]
        if research_catalog:
            reference_args.extend(["--catalog", str(research_catalog)])
        for query in research_queries:
            reference_args.extend(["--discover", query])
        reference_stage = run_stage(
            "research_references",
            reference_args,
            folder, artifact,
        )
        stages["research_references"] = reference_stage
        if artifact.is_file():
            try:
                references = json.loads(artifact.read_text(encoding="utf-8"))
                if reference_stage["exit_code"] == 1 and (
                    any(r["status"] == "unavailable" or not all(r.get("anchors_found", {}).values())
                        for r in references["sources"])
                    or any(r.get("status") == "unavailable" or r.get("incomplete", False)
                           for r in references.get("discovery", []))
                ):
                    reference_stage["status"] = "degraded"
                    reference_stage["artifact"] = artifact.name
                    reference_stage["artifact_sha256"] = digest(artifact)
            except (UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
                reference_stage.update(status="failed", error=f"Invalid research-reference report: {exc}")

    if offline:
        stages["candidate_attributes"] = {"status": "skipped", "reason": "explicit offline mode"}
    elif sources is None:
        stages["candidate_attributes"] = {
            "status": "blocked", "reason": "a fresh verified source report is unavailable",
        }
    else:
        stages["candidate_attributes"], candidate_attributes = summarize_candidate_sources(
            source_state.resolve(), sources, folder, python,
        )

    benchmarks = [
        ("draws", "work.model_lab.walk_forward_draws"),
        ("history_experts", "work.model_lab.expert_meeting"),
        ("pool_bands", "work.model_lab.pool_band_walk_forward"),
        ("pnp_walk_forward", "work.model_lab.pnp_walk_forward"),
    ]
    reports = {}
    for name, module in benchmarks:
        artifact = folder / f"{name}.json"
        reports[name] = execute(name, module, ["--rounds", rounds, "--output", artifact], artifact)

    if reports["pool_bands"] is None:
        stages["snapshot_vintage"] = {"status": "blocked", "reason": "pool-band stage failed"}
    else:
        artifact = folder / "snapshot_vintage.json"
        reports["snapshot_vintage"] = execute(
            "snapshot_vintage", "work.model_lab.snapshot_vintage_audit",
            ["--pool-report", folder / "pool_bands.json", "--rounds", rounds,
             "--source-state", source_state.resolve(), "--output", artifact], artifact,
        )
        vintage = reports["snapshot_vintage"]
        if vintage is not None and (not vintage["targets_checked"] or
                                    vintage["targets_with_all_inputs_archived"] < vintage["targets_checked"]):
            stages["snapshot_vintage"]["status"] = "degraded"
            stages["snapshot_vintage"]["reason"] = "one or more pool inputs lack prior archived observations"

    if third_party_archive is not None:
        if reports["pool_bands"] is None:
            stages["third_party_vintage"] = {"status": "blocked", "reason": "pool-band stage failed"}
        else:
            artifact = folder / "third_party_vintage.json"
            reports["third_party_vintage"] = execute(
                "third_party_vintage", "work.model_lab.third_party_vintage_audit",
                ["--archive", third_party_archive.resolve(), "--pool-report", folder / "pool_bands.json",
                 "--rounds", rounds, "--output", artifact], artifact,
            )

    cec_artifact = folder / "cec_pool.json"
    cec = execute("cec_pool", "work.model_lab.rebuild_pool_walkforward",
                  ["--rounds", rounds, "--output", cec_artifact], cec_artifact)
    if cec is None:
        stages["collaboration"] = {"status": "blocked", "reason": "CEC pool stage failed"}
        collaborative = None
    else:
        artifact = folder / "collaboration.json"
        collaborative = execute("collaboration", "work.model_lab.collaborative_walk_forward",
                                ["--rounds", rounds, "--cec-report", cec_artifact, "--output", artifact], artifact)
    if collaborative is None:
        stages["advancement"] = {"status": "blocked", "reason": "collaboration stage failed"}
        stages["category_reliability"] = {"status": "blocked", "reason": "collaboration stage failed"}
        stages["size_challenger"] = {"status": "blocked", "reason": "collaboration stage failed"}
    else:
        artifact = folder / "advancement.json"
        reports["advancement"] = execute(
            "advancement", "work.model_lab.research_advancement",
            ["--rounds", rounds, "--collaboration", folder / "collaboration.json", "--output", artifact], artifact,
        )
        artifact = folder / "category_reliability.json"
        reports["category_reliability"] = execute(
            "category_reliability", "work.model_lab.category_reliability",
            ["--rounds", rounds, "--collaboration", folder / "collaboration.json", "--output", artifact], artifact,
        )
        artifact = folder / "size_challenger.json"
        reports["size_challenger"] = execute(
            "size_challenger", "work.model_lab.size_challenger",
            ["--rounds", rounds, "--collaboration", folder / "collaboration.json", "--output", artifact], artifact,
        )

    if confirmed_through is None:
        stages["timing"] = {"status": "skipped", "reason": "no independently supported complete-through date supplied"}
    else:
        artifact = folder / "timing.json"
        reports["timing"] = execute(
            "timing", "work.model_lab.daily_timing",
            ["--rounds", rounds, "--confirmed-through", confirmed_through, "--evidence", evidence,
             "--output", artifact], artifact,
        )

    reconstruction = None
    additional_reconstructions = []
    if reconstruct_as_of is None:
        stages["reconstruction"] = {"status": "skipped", "reason": "no reconstruction scenario requested"}
    else:
        if rounds != (ROOT / "work/ee_model/data/ircc_rounds.csv").resolve():
            stages["reconstruction"] = {"status": "blocked", "reason": "reconstruction requires repository history"}
        else:
            dest = folder / "reconstruction"
            artifact = dest / f"reconstruction_seed_{seed}.json"
            reconstruction = execute(
                "reconstruction", "work.model_lab.reconstruct_pool",
                ["--lmi-challenger", "--end", reconstruct_as_of, "--seed", seed, "--output-dir", dest],
                artifact,
            )
            for extra in extra_seeds:
                extra_artifact = dest / f"reconstruction_seed_{extra}.json"
                result = execute(
                    f"reconstruction_seed_{extra}", "work.model_lab.reconstruct_pool",
                    ["--lmi-challenger", "--end", reconstruct_as_of, "--seed", extra, "--output-dir", dest],
                    extra_artifact,
                )
                if result is not None:
                    additional_reconstructions.append(result)

    reconstruction_stages = [name for name in stages if name.startswith("reconstruction")]
    if reconstruction is not None and all(stages[name]["status"] == "ok" for name in reconstruction_stages):
        artifact = folder / "synthetic_evidence.json"
        reports["synthetic_evidence"] = execute(
            "synthetic_evidence", "work.model_lab.synthetic_evidence",
            ["--reconstruction-dir", folder / "reconstruction", "--rounds", rounds, "--output", artifact],
            artifact,
        )
    elif reconstruct_as_of is None:
        stages["synthetic_evidence"] = {"status": "skipped", "reason": "no reconstruction scenario requested"}
    else:
        stages["synthetic_evidence"] = {"status": "blocked", "reason": "one or more reconstructions failed"}

    integration_dependencies = ("draws", "history_experts", "pool_bands", "cec_pool", "collaboration",
                                "advancement", "category_reliability", "size_challenger")
    reconstruction_stages = [name for name in stages if name.startswith("reconstruction")]
    if (all(stages[name]["status"] == "ok" for name in integration_dependencies)
            and all(stages[name]["status"] in ("ok", "skipped") for name in reconstruction_stages)):
        artifact = folder / "integration_audit.json"
        reports["integration_audit"] = execute(
            "integration_audit", "work.model_lab.integration_audit",
            ["--cycle-dir", folder, "--rounds", rounds, "--output", artifact], artifact,
        )
    else:
        stages["integration_audit"] = {"status": "blocked", "reason": "one or more input stages failed"}

    final_hash = digest(rounds)
    if final_hash != input_hash:
        stages["input_integrity"] = {"status": "failed", "reason": "round history changed during the cycle"}
    changed_code = [path for path, checksum in code_hashes.items() if digest(ROOT / path) != checksum]
    if changed_code:
        stages["code_integrity"] = {
            "status": "failed", "reason": "research code changed during the cycle", "files": changed_code,
        }
    if research_catalog and digest(research_catalog) != catalog_hash:
        stages["catalog_integrity"] = {"status": "failed", "reason": "research catalog changed during the cycle"}
    for name, report in [*reports.items(), ("cec_pool", cec), ("collaboration", collaborative)]:
        if report is not None and report.get("input_sha256") != input_hash:
            stages[name]["status"] = "failed"
            stages[name]["error"] = "Artifact input hash does not match the cycle history"
    integrity_ok = final_hash == input_hash and not changed_code and "catalog_integrity" not in stages
    findings = review_findings(
        collaborative if integrity_ok and stages["collaboration"]["status"] == "ok" else None,
        reports.get("pool_bands") if integrity_ok and stages["pool_bands"]["status"] == "ok" else None,
        sources if stages["sources"]["status"] in ("ok", "degraded") else None,
        reconstruction if integrity_ok and stages["reconstruction"]["status"] == "ok" else None,
        references if stages["research_references"]["status"] in ("ok", "degraded") else None,
        reports.get("advancement") if integrity_ok and stages["advancement"]["status"] == "ok" else None,
        additional_reconstructions if integrity_ok else (),
        candidate_attributes if stages["candidate_attributes"]["status"] in ("ok", "degraded") else None,
    )
    failed = any(s["status"] in ("failed", "blocked") for s in stages.values())
    degraded = any(s["status"] in ("degraded", "skipped") for s in stages.values())
    package_versions = {}
    for package in ("numpy", "pandas"):
        try:
            package_versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            package_versions[package] = None
    report = {
        "run_id": run_id, "started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
        "status": "failed" if failed else ("incomplete" if degraded else "completed"),
        "history_path": str(rounds), "input_sha256": input_hash, "final_input_sha256": final_hash,
        "code_sha256": code_hashes, "python_version": sys.version, "python_executable": sys.executable,
        "package_versions": package_versions, "research_catalog_sha256": catalog_hash,
        "stages": stages, "findings": findings,
        "guardrails": [
            "Research only: never deploy, update production, or promote a model automatically.",
            "Source checks do not automatically ingest facts or verify source completeness.",
            "Point-in-time snapshot vintages, publication dates and policy assumptions remain unverified.",
            "Reconstruction is retrospective and its reconciled pool is not an independent forecast.",
            "The scheduled research workflow collects evidence only; it does not change production models or forecasts.",
        ],
    }
    (folder / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return folder, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output-root", type=Path, default=ROOT / "work/model_lab/cycles")
    parser.add_argument("--source-state", type=Path, default=ROOT / "work/model_lab/source_monitor")
    parser.add_argument("--offline", action="store_true", help="skip official source checks and mark the cycle incomplete")
    parser.add_argument("--confirmed-through", type=date.fromisoformat)
    parser.add_argument("--evidence", help="source and retrieval time supporting the confirmed-through date")
    parser.add_argument("--reconstruct-as-of", type=date.fromisoformat)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--extra-seed", type=int, action="append", default=[],
                        help="additional sequential reconstruction seed; may be supplied more than once")
    parser.add_argument("--research-catalog", type=Path, help="additional research-reference catalog")
    parser.add_argument("--research-query", action="append", default=[], metavar="QUERY",
                        help="discover public research leads; may be supplied more than once")
    parser.add_argument("--third-party-archive", type=Path,
                        help="local clone for separately labeled historical-vintage comparisons")
    args = parser.parse_args()
    if (args.confirmed_through is None) != (not args.evidence):
        parser.error("--confirmed-through and --evidence must be provided together")
    seeds = [args.seed, *args.extra_seed]
    if any(seed < 0 for seed in seeds) or len(set(seeds)) != len(seeds):
        parser.error("reconstruction seeds must be distinct and non-negative")
    if args.extra_seed and not args.reconstruct_as_of:
        parser.error("--extra-seed requires --reconstruct-as-of")
    if args.reconstruct_as_of and args.reconstruct_as_of > date.today():
        parser.error("--reconstruct-as-of cannot be in the future")
    folder, report = run_cycle(args.rounds, args.output_root, args.source_state, args.offline,
                               args.confirmed_through, args.evidence, args.reconstruct_as_of, args.seed,
                               args.extra_seed, args.research_catalog, args.research_query, args.third_party_archive)
    print(f"{report['status']}: {folder / 'report.json'}")
    if report["status"] == "failed":
        sys.exit(1)
    if report["status"] == "incomplete":
        sys.exit(2)


if __name__ == "__main__":
    main()
