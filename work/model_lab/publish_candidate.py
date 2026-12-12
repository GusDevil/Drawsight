"""Publish a minimal experimental challenger from a verified private archive."""

import argparse
import hashlib
import json
import math
import os
import tempfile
from datetime import datetime
from pathlib import Path

from work.model_lab import prospective_candidate_archive
from work.model_lab.prospective_candidate import MODEL_ID


def public_report(candidate, forecast_bytes):
    forecasts = json.loads(forecast_bytes)
    if candidate.get("schema_version") != 1 or candidate.get("model_id") != MODEL_ID:
        raise ValueError("Invalid challenger identity")
    if candidate.get("input_sha256", {}).get("site_forecasts") != hashlib.sha256(forecast_bytes).hexdigest():
        raise ValueError("Challenger does not match the current forecast bytes")
    site_time = forecasts.get("generated_at_utc")
    if not isinstance(site_time, str) or candidate.get("site_generated_at") != site_time:
        raise ValueError("Challenger does not match the current forecast time")
    generated = datetime.fromisoformat(candidate["generated_at"])
    baseline_time = datetime.fromisoformat(site_time)
    if (generated.tzinfo is None or generated.utcoffset() is None or baseline_time.tzinfo is None or
            baseline_time.utcoffset() is None or generated < baseline_time):
        raise ValueError("Invalid challenger generation time")
    if not isinstance(candidate.get("categories"), dict) or not isinstance(forecasts.get("types"), dict):
        raise ValueError("Invalid forecast categories")
    categories = {}
    for kind, comparison in candidate["categories"].items():
        entry = forecasts["types"].get(kind)
        if not isinstance(entry, dict) or not isinstance(comparison, dict):
            raise ValueError("Challenger category missing from site forecast")
        baseline = (entry.get("next") or {}).get("rows") or []
        baseline_by_size = {row["size"]: row for row in baseline}
        pairs = comparison.get("by_size")
        if (not isinstance(pairs, list) or not pairs or len(baseline_by_size) != len(baseline) or
                len(pairs) != len(baseline)):
            raise ValueError("Incomplete challenger size comparisons")
        output, seen = [], set()
        for pair in pairs:
            size = pair.get("size")
            row = baseline_by_size.get(size)
            if (isinstance(size, bool) or not isinstance(size, int) or size <= 0 or size in seen or
                    row is None or any(pair.get(key) != row.get(site_key) for key, site_key in
                                       (("baseline", "cutoff"), ("baseline_low", "low"), ("baseline_high", "high")))):
                raise ValueError("Challenger size or baseline does not match site")
            seen.add(size)
            value, low, high = (pair.get(key) for key in ("challenger", "challenger_low", "challenger_high"))
            if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or
                    value < 0 or (low is None) != (high is None)):
                raise ValueError("Invalid challenger cutoff")
            if low is not None and (any(isinstance(v, bool) or not isinstance(v, (int, float)) or
                                         not math.isfinite(v) for v in (low, high)) or not 0 <= low <= value <= high):
                raise ValueError("Invalid challenger range")
            output.append({"size": size, "cutoff": value, "low": low, "high": high})
        categories[kind] = output
    return {"schema_version": 1, "generated_at": candidate["generated_at"], "site_generated_at": site_time,
            "categories": categories}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--forecasts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
    if receipt.get("status") == "deferred":
        print(f"Challenger publication deferred: {receipt['reason']}")
        return
    if receipt.get("status") != "archived":
        raise ValueError("Challenger archive receipt is not successful")
    names = ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
             "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")
    for name in names:
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    with tempfile.TemporaryDirectory(prefix="drawsight-public-candidate-") as temp:
        dest = Path(temp) / "candidate"
        result = prospective_candidate_archive.restore(
            dest, *(os.environ[name] for name in names[:3]), receipt["run_id"], receipt["attempt"],
            "machine", receipt["manifest_sha256"])
        if result["candidate_sha256"] != receipt["candidate_sha256"]:
            raise ValueError("Candidate receipt hash mismatch")
        candidate = json.loads((dest / "candidate.json").read_text(encoding="utf-8"))
        output = public_report(candidate, args.forecasts.read_bytes())
    with tempfile.TemporaryDirectory(prefix=".challenger-", dir=args.output.parent) as temp:
        temporary = Path(temp) / "challenger.json"
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(output, handle, separators=(",", ":"), allow_nan=False)
            handle.write("\n")
        os.replace(temporary, args.output)
    print(f"Published experimental comparisons for {len(output['categories'])} categories.")


if __name__ == "__main__":
    main()
