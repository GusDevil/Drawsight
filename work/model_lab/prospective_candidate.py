"""Generate a research-only next-round challenger from past observations.

The output is not an authenticated preregistration or a promotion decision.
"""

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from work.model_lab import walk_forward_draws as model
from work.model_lab.frozen_forecast_archive import FILES
from work.model_lab.source_evidence_import import import_evidence
from work.ee_model.live import typemap


MODEL_ID = "adaptive-past-cutoff-v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_forecast_snapshot(root, expected_hash):
    root = Path(root)
    if root.is_symlink() or not root.is_dir() or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError("Invalid forecast snapshot or manifest hash")
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or digest(manifest_path) != expected_hash:
        raise ValueError("Forecast manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("files")
    if (manifest.get("schema_version") != 1 or not isinstance(entries, list) or len(entries) != len(FILES) or
            any(not isinstance(e, dict) or not isinstance(e.get("path"), str) for e in entries) or
            {e["path"] for e in entries} != set(FILES)):
        raise ValueError("Invalid forecast manifest file list")
    for entry in entries:
        path = root / entry["path"]
        part = path
        while part != root:
            if part.is_symlink():
                raise ValueError("Forecast snapshot contains a symbolic link")
            part = part.parent
        if (isinstance(entry.get("bytes"), bool) or not isinstance(entry.get("bytes"), int) or
                entry["bytes"] <= 0 or not isinstance(entry.get("sha256"), str) or
                not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) or
                path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]):
            raise ValueError(f"Forecast snapshot hash or size mismatch: {entry['path']}")
    if (not isinstance(manifest.get("official_evidence_manifest_sha256"), str) or
            not re.fullmatch(r"[0-9a-f]{64}", manifest["official_evidence_manifest_sha256"])):
        raise ValueError("Forecast snapshot lacks a linked official-source manifest")
    if (not isinstance(manifest.get("source_revision"), str) or
            not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", manifest["source_revision"])):
        raise ValueError("Invalid forecast source revision")
    run_id, attempt = manifest.get("run_id"), manifest.get("attempt")
    if (not isinstance(run_id, str) or not re.fullmatch(r"[0-9]+", run_id) or
            not isinstance(attempt, str) or not re.fullmatch(r"[0-9]+", attempt) or
            manifest.get("official_evidence_prefix") != f"official-source-evidence/machine/{run_id}-{attempt}/"):
        raise ValueError("Invalid forecast archive identity")
    return manifest


def verify_source_snapshot(root, expected_hash, run_id, attempt):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid source snapshot directory")
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or digest(manifest_path) != expected_hash:
        raise ValueError("Official source manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("files")
    if (manifest.get("schema_version") != 1 or manifest.get("kind") != "machine" or
            manifest.get("run_id") != run_id or manifest.get("attempt") != attempt or
            not isinstance(entries, list) or not entries):
        raise ValueError("Invalid official source manifest identity")
    names = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid official source manifest entry")
        name, size, sha = entry.get("path"), entry.get("bytes"), entry.get("sha256")
        if (not isinstance(name, str) or
                not re.fullmatch(r"(?:observations/[0-9a-f]{32}\.json|snapshots/[0-9a-f]{64})", name) or
                name in names or isinstance(size, bool) or not isinstance(size, int) or size <= 0 or
                not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha)):
            raise ValueError("Invalid official source manifest entry")
        names.add(name)
        path = root / name
        if path.is_symlink() or path.parent.is_symlink() or path.stat().st_size != size or digest(path) != sha:
            raise ValueError(f"Official source hash or size mismatch: {name}")
    with tempfile.TemporaryDirectory(prefix="drawsight-candidate-source-") as temp:
        verified = Path(temp) / "verified"
        import_evidence(root, verified)
        actual = {p.relative_to(verified).as_posix() for folder in ("observations", "snapshots")
                  for p in (verified / folder).glob("*")}
        if actual != names:
            raise ValueError("Official source manifest contains unreferenced files")
        observations = []
        for path in (verified / "observations").glob("*.json"):
            report = json.loads(path.read_text(encoding="utf-8"))
            observations.extend(row for row in report["sources"] if row["id"] == "ircc_rounds_complete"
                                and row["status"] in ("baseline", "changed", "unchanged"))
        if len(observations) != 1:
            raise ValueError("Expected one successful official round-feed observation")
        observed = datetime.fromisoformat(observations[0]["observed_at"])
        if observed.tzinfo is None or observed.utcoffset() is None:
            raise ValueError("Official source observation has no timezone")
        feed = json.loads((verified / "snapshots" / observations[0]["sha256"]).read_text(encoding="utf-8-sig"))
    return observed, feed["rounds"]


def verify_round_history(rounds, official):
    def integer(value):
        try:
            number = float(str(value).replace(",", ""))
        except ValueError as exc:
            raise ValueError("Invalid official round number, size or cutoff") from exc
        if not math.isfinite(number) or not number.is_integer() or number <= 0:
            raise ValueError("Invalid official round number, size or cutoff")
        return int(number)

    facts = Counter()
    for row in official:
        number = re.fullmatch(r"([0-9]+)[a-z]?", str(row["drawNumber"]))
        if not number:
            raise ValueError("Invalid official round identifier")
        facts[(str(integer(number.group(1))), row["drawDate"], typemap.round_type(row["drawName"]),
               integer(row["drawSize"]), integer(row["drawCRS"]))] += 1
    inputs = Counter((str(integer(row["round"])), row["date"].isoformat(), row["type"], row["size"], row["cutoff"])
                     for row in rounds)
    if facts != inputs:
        raise ValueError("Round history does not match the captured official feed")


def predict(rounds, site, generated_at):
    if generated_at.tzinfo is None or generated_at.utcoffset() is None:
        raise ValueError("Generation time must include a timezone")
    generated_at = generated_at.astimezone(timezone.utc)
    if not isinstance(site, dict) or not isinstance(site.get("types"), dict):
        raise ValueError("Invalid site forecasts")
    precise_time = site.get("generated_at_utc")
    site_time = datetime.fromisoformat(precise_time if precise_time is not None else site["made_at"])
    if precise_time is not None and (site_time.tzinfo is None or site_time.utcoffset() is None):
        raise ValueError("Precise site forecast time must include a timezone")
    if site_time.tzinfo is None:
        zone = ZoneInfo("America/Toronto")
        first = site_time.replace(tzinfo=zone, fold=0)
        second = site_time.replace(tzinfo=zone, fold=1)
        if first.utcoffset() != second.utcoffset():
            raise ValueError("Site forecast time is ambiguous or nonexistent")
        site_time = first
    site_time = site_time.astimezone(timezone.utc)
    if site_time > generated_at:
        raise ValueError("Site forecast is newer than the challenger")
    if site_time.date() != generated_at.date():
        raise ValueError("Site forecast and challenger must be generated on the same UTC day")
    if any(row["date"] >= generated_at.date() for row in rounds):
        raise ValueError("Round history contains a same-day or future outcome")

    rounds = sorted(rounds, key=lambda row: (row["date"], row["round"], row["type"]))
    previous_predictions, _ = model.walk_forward(rounds)
    history, previous = defaultdict(list), defaultdict(list)
    for row in rounds:
        history[row["type"]].append(row)
    for row in previous_predictions:
        previous[row["type"]].append(row)

    paired, excluded = {}, {}
    for kind, entry in site["types"].items():
        next_round = entry.get("next") or {}
        rows = next_round.get("rows") or []
        if not rows or not history[kind]:
            excluded[kind] = "no site forecast or prior category round"
            continue
        errors = previous[kind][-model.ERROR_WINDOW:]
        if len(errors) < model.MIN_COMPARISONS:
            selected = "last"
        else:
            selected = min(model.METHODS, key=lambda method: statistics.mean(
                abs(row["cutoff"]["candidates"][method] - row["cutoff"]["actual"]) for row in errors
            ))
        cutoff = model.candidates(history[kind], "cutoff")[selected]
        residuals = [abs(row["cutoff"]["adaptive"] - row["cutoff"]["actual"]) for row in previous[kind]]
        radius = model.calibrated_radius(residuals)
        sizes, seen = [], set()
        for row in rows:
            size, baseline, low, high = row.get("size"), row.get("cutoff"), row.get("low"), row.get("high")
            if (isinstance(size, bool) or not isinstance(size, int) or size <= 0 or size in seen or
                    isinstance(baseline, bool) or not isinstance(baseline, (int, float)) or
                    not math.isfinite(baseline) or any(
                        isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                        for v in (low, high)) or not low <= baseline <= high):
                raise ValueError(f"Invalid or duplicate site forecast size for {kind}")
            seen.add(size)
            sizes.append({"size": size, "baseline": baseline, "challenger": cutoff,
                          "baseline_low": low, "baseline_high": high,
                          "challenger_low": max(0, cutoff - radius) if radius is not None else None,
                          "challenger_high": cutoff + radius if radius is not None else None})
        # A mean of past cutoffs does not depend on the future invitation count.
        size_policy = "log_interpolate_within_grid_v1"
        if next_round.get("source") == "mean_last3":
            expected = round(statistics.mean(row["cutoff"] for row in history[kind][-3:]), 1)
            fields = ("baseline", "baseline_low", "baseline_high")
            if (all(abs(pair["baseline"] - expected) < 0.051 for pair in sizes) and
                    all(all(pair[field] == sizes[0][field] for field in fields) for pair in sizes)):
                size_policy = "mean_last3_size_independent_v1"
        paired[kind] = {
            "baseline_source": next_round.get("source"),
            "size_policy": size_policy,
            "challenger_method": selected,
            "prior_comparisons": len(errors),
            "calibration_rounds": len(residuals),
            "latest_input_date": history[kind][-1]["date"].isoformat(),
            "by_size": sizes,
        }
    return {
        "schema_version": 1,
        "generated_at": generated_at.isoformat(),
        "site_generated_at": site_time.isoformat(),
        "model_id": MODEL_ID,
        "categories": paired,
        "excluded": excluded,
        "limitations": [
            "Research only; this output does not authorize promotion.",
            "The challenger predicts the next category cutoff without using its actual date or invitation size.",
            "Size comparisons use the frozen category policy: exact, size-independent, or log interpolation within saved sizes; never extrapolation.",
            "Intervals use earlier adaptive residuals and do not guarantee coverage.",
            "Input hashes and runner times do not independently authenticate input vintages or preregistration time.",
        ],
    }


def run(forecast_dir, source_dir, manifest_hash, generated_at):
    manifest = verify_forecast_snapshot(forecast_dir, manifest_hash)
    recorded_at = datetime.fromisoformat(manifest["recorded_at"])
    if recorded_at.tzinfo is None or recorded_at.utcoffset() is None or recorded_at > generated_at:
        raise ValueError("Invalid forecast archive time")
    if recorded_at.astimezone(timezone.utc).date() != generated_at.astimezone(timezone.utc).date():
        raise ValueError("Forecast archive and challenger must be generated on the same UTC day")
    rounds_path = forecast_dir / "work/ee_model/data/ircc_rounds.csv"
    site_path = forecast_dir / "site/data/forecasts.json"
    observed_at, official = verify_source_snapshot(
        source_dir, manifest["official_evidence_manifest_sha256"], manifest["run_id"], manifest["attempt"])
    if observed_at > recorded_at:
        raise ValueError("Official feed was observed after the forecast archive")
    rounds = model.load_rounds(rounds_path)
    verify_round_history(rounds, official)
    result = predict(rounds, json.loads(site_path.read_text(encoding="utf-8")), generated_at)
    site_time = datetime.fromisoformat(result["site_generated_at"])
    if observed_at > site_time or site_time > recorded_at:
        raise ValueError("Official observation, site forecast and archive are out of order")
    result["input_sha256"] = {"rounds": digest(rounds_path), "site_forecasts": digest(site_path)}
    result["code_sha256"] = {
        "candidate": digest(Path(__file__)), "walk_forward_draws": digest(Path(model.__file__)),
        "typemap": digest(Path(typemap.__file__)),
    }
    result["python_version"] = sys.version
    result["forecast_archive"] = {
        "manifest_sha256": manifest_hash, "source_revision": manifest["source_revision"],
        "run_id": manifest["run_id"], "attempt": manifest["attempt"],
        "official_evidence_manifest_sha256": manifest["official_evidence_manifest_sha256"],
        "official_observed_at": observed_at.isoformat(), "recorded_at": recorded_at.isoformat(),
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forecast-dir", type=Path, required=True, help="restored forecast archive")
    parser.add_argument("--source-dir", type=Path, required=True, help="linked, restored official-source archive")
    parser.add_argument("--manifest-sha256", required=True, help="manifest hash from its machine receipt")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.forecast_dir, args.source_dir, args.manifest_sha256, datetime.now(timezone.utc))
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Generated research comparisons for {len(result['categories'])} categories.")


if __name__ == "__main__":
    main()
