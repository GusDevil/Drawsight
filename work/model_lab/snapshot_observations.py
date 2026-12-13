"""Record versioned pool snapshots from verified, archived official observations."""

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from work.model_lab import s3_evidence_archive
from work.model_lab.prospective_candidate import verify_source_snapshot
from work.model_lab.rebuild_pool_walkforward import BANDS, whole


def latest_snapshot(rows, observed):
    if observed.tzinfo is None or observed.utcoffset() is None:
        raise ValueError("Observation time must include a timezone")
    days = {}
    for row in rows:
        value = row.get("drawDistributionAsOn")
        if not value:
            continue
        try:
            day = datetime.strptime(value, "%B %d, %Y").date()
        except (ValueError, TypeError) as error:
            raise ValueError("Invalid official pool snapshot date") from error
        days.setdefault(day, []).append(row)
    if not days:
        raise ValueError("Official feed has no dated pool snapshots")
    day = max(days)
    if day > observed.astimezone(ZoneInfo("America/Toronto")).date():
        raise ValueError("Pool snapshot date is after its observation")
    versions = set()
    for row in days[day]:
        try:
            counts = tuple(whole(str(row[field]).replace(",", "")) for _, _, _, field in BANDS)
            total = whole(str(row["dd18"]).replace(",", ""))
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ValueError("Latest pool snapshot has invalid counts") from error
        if sum(counts) != total:
            raise ValueError("Latest pool snapshot bands do not sum to its total")
        versions.add(counts)
    if len(versions) != 1:
        raise ValueError("Conflicting latest pool snapshots in official feed")
    return day.isoformat(), list(versions.pop())


def add_observation(ledger, rows, observed, receipt, run_id, attempt):
    if ledger.get("schema_version") != 1 or not isinstance(ledger.get("observations"), list):
        raise ValueError("Invalid pool snapshot ledger")
    if receipt.get("prefix") != f"official-source-evidence/machine/{run_id}-{attempt}/":
        raise ValueError("Official archive receipt identity mismatch")
    digest = receipt.get("manifest_sha256")
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid official archive manifest hash")
    day, counts = latest_snapshot(rows, observed)
    entries = ledger["observations"]
    if entries:
        previous = entries[-1]
        previous_time = datetime.fromisoformat(previous["observed_at"])
        if previous_time.tzinfo is None or previous_time.utcoffset() is None:
            raise ValueError("Ledger observation has no timezone")
        if observed < previous_time or day < previous["as_of"]:
            raise ValueError("Official snapshot observation moved backwards")
        if day == previous["as_of"] and counts == previous["counts"]:
            return False
        if observed == previous_time:
            raise ValueError("Conflicting pool snapshot observation times")
    canonical = json.dumps({"as_of": day, "counts": counts}, sort_keys=True, separators=(",", ":")).encode()
    entries.append({"as_of": day, "counts": counts, "snapshot_sha256": hashlib.sha256(canonical).hexdigest(),
                    "observed_at": observed.isoformat(), "archive_run_id": run_id, "archive_attempt": attempt,
                    "archive_manifest_sha256": digest})
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    names = ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
             "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")
    for name in names:
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
    if receipt.get("prefix") != f"official-source-evidence/machine/{args.run_id}-{args.attempt}/":
        raise ValueError("Official archive receipt identity mismatch")
    ledger = json.loads(args.ledger.read_text(encoding="utf-8")) if args.ledger.exists() else {
        "schema_version": 1, "observations": []}
    with tempfile.TemporaryDirectory(prefix="drawsight-pool-source-") as temp:
        source = Path(temp) / "source"
        s3_evidence_archive.restore(source, *(os.environ[name] for name in names[:3]), args.run_id,
                                    args.attempt, "machine", receipt["manifest_sha256"])
        observed, rows = verify_source_snapshot(source, receipt["manifest_sha256"], args.run_id, args.attempt)
        changed = add_observation(ledger, rows, observed, receipt, args.run_id, args.attempt)
    if changed:
        args.ledger.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".pool-observations-", dir=args.ledger.parent) as temp:
            target = Path(temp) / "ledger.json"
            target.write_text(json.dumps(ledger, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            os.replace(target, args.ledger)
    print("New verified pool observation recorded." if changed else "Pool snapshot unchanged.")


if __name__ == "__main__":
    main()
