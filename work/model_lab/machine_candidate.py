"""Archive a research challenger using the current machine's verified evidence."""

import argparse
import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from work.model_lab import frozen_forecast_archive, prospective_candidate_archive, s3_evidence_archive
from work.model_lab.walk_forward_draws import load_rounds


def build(forecast_receipt, source_receipt, bucket, endpoint, region, run_id, attempt, now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Current time must include a timezone")
    prospective_candidate_archive.validate_identity(run_id, attempt, "machine")
    forecast_hash = forecast_receipt.get("manifest_sha256")
    source_hash = source_receipt.get("manifest_sha256")
    if (forecast_receipt.get("prefix") != f"prospective-forecast-evidence/machine/{run_id}-{attempt}/" or
            source_receipt.get("prefix") != f"official-source-evidence/machine/{run_id}-{attempt}/" or
            not isinstance(forecast_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", forecast_hash) or
            not isinstance(source_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", source_hash)):
        raise ValueError("Invalid machine evidence receipts")
    with tempfile.TemporaryDirectory(prefix="drawsight-machine-candidate-") as temp:
        forecast_dir, source_dir = Path(temp) / "forecast", Path(temp) / "source"
        frozen_forecast_archive.restore(forecast_dir, bucket, endpoint, region, run_id, attempt, forecast_hash)
        s3_evidence_archive.restore(source_dir, bucket, endpoint, region, run_id, attempt, "machine", source_hash)
        manifest = json.loads((forecast_dir / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("official_evidence_manifest_sha256") != source_hash:
            raise ValueError("Forecast and official source archives are not linked")
        rounds = load_rounds(forecast_dir / "work/ee_model/data/ircc_rounds.csv")
        if rounds[-1]["date"] >= now.astimezone(timezone.utc).date():
            return {"status": "deferred", "reason": "The latest round is on or after the current UTC day.",
                    "run_id": run_id, "attempt": attempt}
        receipt = prospective_candidate_archive.archive(
            forecast_dir, source_dir, forecast_hash, bucket, endpoint, region, run_id, attempt, "machine")
        return {"status": "archived", "run_id": run_id, "attempt": attempt, **receipt}


def main():
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forecast-receipt", type=Path, required=True)
    parser.add_argument("--source-receipt", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    names = ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
             "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")
    for name in names:
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    result = build(json.loads(args.forecast_receipt.read_text(encoding="utf-8")),
                   json.loads(args.source_receipt.read_text(encoding="utf-8")),
                   *(os.environ[name] for name in names[:3]), args.run_id, args.attempt)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
