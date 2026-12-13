"""Index archived experimental forecasts and compare them with later official rounds."""

import argparse
import json
import os
import re
import tempfile
from datetime import date, datetime, time, timezone
from pathlib import Path

from work.ee_model.live.typemap import round_type
from work.model_lab import prospective_candidate_archive, prospective_score, s3_evidence_archive
from work.model_lab.prospective_candidate import verify_source_snapshot


def receipt_fields(receipt):
    run_id, attempt = receipt.get("run_id"), receipt.get("attempt")
    manifest, candidate = receipt.get("manifest_sha256"), receipt.get("candidate_sha256")
    if (receipt.get("status") != "archived" or not isinstance(run_id, str) or not run_id.isascii()
            or not run_id.isdigit() or not isinstance(attempt, str) or not attempt.isascii()
            or not attempt.isdigit() or receipt.get("prefix") != f"prospective-candidate-evidence/machine/{run_id}-{attempt}/"
            or not isinstance(manifest, str) or not re.fullmatch(r"[0-9a-f]{64}", manifest)
            or not isinstance(candidate, str) or not re.fullmatch(r"[0-9a-f]{64}", candidate)):
        raise ValueError("Invalid candidate receipt")
    return run_id, attempt, manifest, candidate


def verified_candidate(receipt, location):
    run_id, attempt, expected_manifest, expected_candidate = receipt_fields(receipt)
    with tempfile.TemporaryDirectory(prefix="drawsight-scored-candidate-") as temp:
        target = Path(temp) / "candidate"
        result = prospective_candidate_archive.restore(target, *location, run_id, attempt, "machine", expected_manifest)
        if result["candidate_sha256"] != expected_candidate:
            raise ValueError("Candidate receipt hash mismatch")
        candidate = json.loads((target / "candidate.json").read_text(encoding="utf-8"))
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    generated = prospective_score.timestamp(candidate["generated_at"])
    archived = prospective_score.timestamp(manifest["recorded_at"])
    if archived < generated:
        raise ValueError("Candidate was archived before it was generated")
    return candidate, manifest


def add_entry(index, receipt, public, load, observed):
    if index.get("schema_version") != 1 or not isinstance(index.get("entries"), list):
        raise ValueError("Invalid challenger index")
    run_id, attempt, _, _ = receipt_fields(receipt)
    existing = [entry for entry in index["entries"] if entry["receipt"]["run_id"] == run_id
                and entry["receipt"]["attempt"] == attempt]
    if existing:
        if len(existing) != 1 or existing[0]["receipt"] != receipt:
            raise ValueError("Conflicting indexed challenger receipt")
        return index
    candidate, manifest = load(receipt)
    if (public.get("schema_version") != 1 or public.get("generated_at") != candidate.get("generated_at")
            or public.get("site_generated_at") != candidate.get("site_generated_at")):
        raise ValueError("Public challenger does not match the archived candidate")
    expected = {kind: [{"size": pair["size"], "cutoff": pair["challenger"],
                        "low": pair.get("challenger_low"), "high": pair.get("challenger_high")}
                       for pair in comparison["by_size"]]
                for kind, comparison in candidate["categories"].items()}
    if public.get("categories") != expected:
        raise ValueError("Published challenger values do not match the archived candidate")
    if observed.tzinfo is None or observed.utcoffset() is None or observed < prospective_score.timestamp(manifest["recorded_at"]):
        raise ValueError("Invalid publication observation time")
    index["entries"].append({"receipt": receipt, "generated_at": candidate["generated_at"],
                             "archived_at": manifest["recorded_at"], "observed_at": observed.isoformat()})
    return index


def score_rounds(index, official, observed, load):
    if index.get("schema_version") != 1 or not isinstance(index.get("entries"), list):
        raise ValueError("Invalid challenger index")
    entries = []
    for entry in index["entries"]:
        receipt_fields(entry["receipt"])
        generated = prospective_score.timestamp(entry["generated_at"])
        archived = prospective_score.timestamp(entry["archived_at"])
        available = prospective_score.timestamp(entry["observed_at"])
        if archived < generated or available < archived:
            raise ValueError("Invalid challenger archive timing")
        entries.append((available, entry))
    if len({at for at, _ in entries}) != len(entries):
        raise ValueError("Ambiguous challenger archive times")
    if not entries:
        return {"schema_version": 1, "first_forecast_at": None, "rounds": []}
    entries.sort(key=lambda pair: pair[0])
    start = entries[0][0].date()
    days = {}
    seen = set()
    for row in official:
        draw_day = date.fromisoformat(row["drawDate"])
        if draw_day < start:
            continue
        ident = str(row["drawNumber"])
        if ident in seen:
            raise ValueError("Duplicate official round")
        seen.add(ident)
        days.setdefault(draw_day, []).append(row)
    cache, results = {}, []
    for day, rows in sorted(days.items()):
        cutoff = datetime.combine(day, time.min, timezone.utc)
        if observed < cutoff:
            raise ValueError("Official outcome observed before its draw date")
        earlier = [entry for at, entry in entries if at < cutoff]
        selected = earlier[-1] if earlier else None
        for row in rows:
            ident = str(row["drawNumber"])
            base = {"round": ident, "date": day.isoformat(), "type": round_type(row["drawName"]),
                    "size": prospective_score.number(row["drawSize"]), "actual": prospective_score.number(row["drawCRS"])}
            if selected is None:
                results.append({**base, "status": "excluded", "reason": "No challenger archived before the draw date."})
                continue
            receipt = selected["receipt"]
            key = (receipt["run_id"], receipt["attempt"])
            if key not in cache:
                candidate, manifest = load(receipt)
                if (candidate["generated_at"] != selected["generated_at"] or
                        manifest["recorded_at"] != selected["archived_at"]):
                    raise ValueError("Indexed challenger timestamps do not match its archive")
                cache[key] = candidate
            candidate = cache[key]
            if base["type"] not in candidate["categories"]:
                results.append({**base, "status": "excluded", "reason": "The latest challenger did not cover this category."})
                continue
            scored = prospective_score.score([candidate], rows, observed, day)
            match = next((item for item in scored["scored"] if item["round"] == ident), None)
            if match is None:
                excluded = next((item for item in scored["excluded"] if item["round"] == ident), None)
                if excluded is None:
                    raise ValueError("Official round was not scored or excluded")
                results.append({**base, "status": "excluded", "reason": excluded["reason"]})
                continue
            pair = next(item for item in candidate["categories"][base["type"]]["by_size"] if item["size"] == base["size"])
            results.append({**base, "status": "scored", "generated_at": match["generated_at"],
                            "baseline": match["baseline"], "baseline_error": match["baseline_error"],
                            "challenger": match["challenger"], "challenger_error": match["challenger_error"],
                            "challenger_low": pair.get("challenger_low"), "challenger_high": pair.get("challenger_high"),
                            "challenger_in_range": match["challenger_in_range"]})
    return {"schema_version": 1, "first_forecast_at": entries[0][1]["generated_at"], "rounds": results}


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".challenger-record-", dir=path.parent) as temp:
        temporary = Path(temp) / "data.json"
        temporary.write_text(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
        os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("index", "score"))
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--public", type=Path)
    parser.add_argument("--source-receipt", type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--attempt")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    names = ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
             "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")
    for name in names:
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    location = tuple(os.environ[name] for name in names[:3])
    index = json.loads(args.index.read_text(encoding="utf-8")) if args.index.exists() else {"schema_version": 1, "entries": []}
    load = lambda receipt: verified_candidate(receipt, location)
    if args.action == "index":
        if not args.receipt or not args.public:
            parser.error("index requires --receipt and --public")
        if not args.receipt.is_file() or not args.public.is_file():
            print("No published challenger is available to index.")
            return
        receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
        if receipt.get("status") == "deferred":
            print("The latest challenger was deferred and cannot be indexed.")
            return
        public = json.loads(args.public.read_text(encoding="utf-8"))
        atomic_json(args.index, add_entry(index, receipt, public, load, datetime.now(timezone.utc)))
        return
    if not args.source_receipt or not args.run_id or not args.attempt or not args.output:
        parser.error("score requires --source-receipt, --run-id, --attempt and --output")
    source = json.loads(args.source_receipt.read_text(encoding="utf-8"))
    if source.get("prefix") != f"official-source-evidence/machine/{args.run_id}-{args.attempt}/":
        raise ValueError("Official source receipt identity mismatch")
    with tempfile.TemporaryDirectory(prefix="drawsight-scoring-source-") as temp:
        target = Path(temp) / "source"
        s3_evidence_archive.restore(target, *location, args.run_id, args.attempt, "machine", source["manifest_sha256"])
        observed, official = verify_source_snapshot(target, source["manifest_sha256"], args.run_id, args.attempt)
        result = score_rounds(index, official, observed, load)
    atomic_json(args.output, result)
    print(f"Recorded {len(result['rounds'])} challenger outcomes or exclusions.")


if __name__ == "__main__":
    main()
