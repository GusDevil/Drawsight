"""Verify reviewed prospective protocols and evaluate their fixed category windows."""

import argparse
import base64
import hashlib
import json
import math
import re
import statistics
import subprocess
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from work.model_lab import prospective_score


REPOSITORY = "GusDevil/Drawsight"
FINGERPRINT_KEYS = {"candidate", "walk_forward_draws", "typemap"}
MIN_WINDOW_DAYS = 365
MIN_PAIRED_ROUNDS = 30
MIN_PAIR_RATE = 0.90
MIN_MAE_IMPROVEMENT = 0.05
MAX_COVERAGE_DROP = 0.02


def _gh_json(endpoint, paginate=False):
    command = ["gh", "api", "--hostname", "github.com"]
    if paginate:
        command.extend(["--paginate", "--slurp"])
    command.append(endpoint)
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def validate_protocol(protocol):
    if not isinstance(protocol, dict) or protocol.get("schema_version") != 1:
        raise ValueError("Invalid protocol schema")
    if protocol.get("repository") != REPOSITORY:
        raise ValueError("Protocol repository mismatch")
    evaluation_id = protocol.get("evaluation_id")
    category = protocol.get("category")
    if (not isinstance(evaluation_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,63}", evaluation_id) or
            not isinstance(category, str) or not category.strip()):
        raise ValueError("Invalid evaluation identity or category")
    start = date.fromisoformat(protocol["window_start"])
    end = date.fromisoformat(protocol["window_end"])
    if (end - start).days < MIN_WINDOW_DAYS:
        raise ValueError(f"Evaluation window must be at least {MIN_WINDOW_DAYS} days")
    baseline = protocol.get("baseline")
    candidate = protocol.get("candidate")
    if (not isinstance(baseline, dict) or baseline.get("id") != "production" or
            not isinstance(baseline.get("revision"), str) or
            not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", baseline["revision"])):
        raise ValueError("Invalid frozen production baseline identity")
    if (not isinstance(candidate, dict) or not isinstance(candidate.get("model_id"), str) or
            not candidate["model_id"] or not isinstance(candidate.get("code_sha256"), dict) or
            set(candidate["code_sha256"]) != FINGERPRINT_KEYS or
            any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                for value in candidate["code_sha256"].values())):
        raise ValueError("Invalid frozen candidate identity")
    evaluation_code = protocol.get("evaluation_code")
    if (not isinstance(evaluation_code, dict) or
            not isinstance(evaluation_code.get("revision"), str) or
            not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", evaluation_code["revision"]) or
            any(not isinstance(evaluation_code.get(name), str) or
                not re.fullmatch(r"[0-9a-f]{64}", evaluation_code[name])
                for name in ("scorer_sha256", "gate_sha256"))):
        raise ValueError("Invalid frozen evaluation code identity")
    thresholds = protocol.get("thresholds")
    if (not isinstance(thresholds, dict) or
            isinstance(thresholds.get("minimum_paired_rounds"), bool) or
            not isinstance(thresholds.get("minimum_paired_rounds"), int) or
            thresholds["minimum_paired_rounds"] < MIN_PAIRED_ROUNDS or
            not isinstance(thresholds.get("minimum_pair_rate"), (int, float)) or
            isinstance(thresholds["minimum_pair_rate"], bool) or
            not math.isfinite(thresholds["minimum_pair_rate"]) or
            thresholds["minimum_pair_rate"] < MIN_PAIR_RATE or thresholds["minimum_pair_rate"] > 1 or
            not isinstance(thresholds.get("minimum_mae_improvement"), (int, float)) or
            isinstance(thresholds["minimum_mae_improvement"], bool) or
            not math.isfinite(thresholds["minimum_mae_improvement"]) or
            thresholds["minimum_mae_improvement"] < MIN_MAE_IMPROVEMENT or
            thresholds["minimum_mae_improvement"] >= 1 or
            not isinstance(thresholds.get("maximum_coverage_drop"), (int, float)) or
            isinstance(thresholds["maximum_coverage_drop"], bool) or
            not math.isfinite(thresholds["maximum_coverage_drop"]) or
            thresholds["maximum_coverage_drop"] < 0 or thresholds["maximum_coverage_drop"] > MAX_COVERAGE_DROP):
        raise ValueError("Protocol thresholds are missing or weaker than the minimum safeguards")
    return start, end


def verify_reviewed_protocol(protocol_path, pull_number, fetch_json=_gh_json):
    protocol_path = Path(protocol_path)
    relative_path = protocol_path.as_posix()
    if (protocol_path.is_symlink() or not re.fullmatch(
            r"docs/model-evaluations/[A-Za-z0-9._/-]+\.json", relative_path) or
            any(part in ("", ".", "..") for part in relative_path.split("/")) or
            not protocol_path.is_file()):
        raise ValueError("Protocol must be a regular file under docs/model-evaluations")
    if any(Path(*protocol_path.parts[:index]).is_symlink()
           for index in range(1, len(protocol_path.parts))):
        raise ValueError("Protocol path may not traverse symbolic links")
    if not isinstance(pull_number, str) or not re.fullmatch(r"[1-9][0-9]*", pull_number):
        raise ValueError("Invalid pull request number")
    raw_protocol = protocol_path.read_bytes()
    protocol = json.loads(raw_protocol)
    start, _ = validate_protocol(protocol)
    expected_hash = hashlib.sha256(raw_protocol).hexdigest()

    pr_endpoint = f"repos/{REPOSITORY}/pulls/{pull_number}"
    pr = fetch_json(pr_endpoint)
    if (pr.get("state") != "closed" or pr.get("merged") is not True or
            pr.get("base", {}).get("repo", {}).get("full_name") != REPOSITORY or
            pr.get("base", {}).get("ref") != "main"):
        raise ValueError("Protocol pull request is not merged into the target repository")
    author = pr.get("user", {}).get("login")
    head_sha = pr.get("head", {}).get("sha")
    merge_sha = pr.get("merge_commit_sha")
    if (not isinstance(author, str) or not isinstance(head_sha, str) or
            not re.fullmatch(r"[0-9a-f]{40}", head_sha) or not isinstance(merge_sha, str) or
            not re.fullmatch(r"[0-9a-f]{40}", merge_sha)):
        raise ValueError("Protocol pull request has invalid author or commit identity")
    merged_at = datetime.fromisoformat(pr["merged_at"].replace("Z", "+00:00"))
    if merged_at.tzinfo is None or merged_at.astimezone(timezone.utc) >= datetime.combine(
            start, time.min, timezone.utc):
        raise ValueError("Protocol was merged after its evaluation window began")

    review_pages = fetch_json(f"{pr_endpoint}/reviews", paginate=True)
    reviews = [review for page in review_pages for review in page] if review_pages and isinstance(
        review_pages[0], list) else review_pages
    latest_reviews = {}
    for review in reviews:
        reviewer = review.get("user", {})
        login = reviewer.get("login")
        submitted_at = review.get("submitted_at")
        state = review.get("state")
        if (state not in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED") or not login or
                login.casefold() == author.casefold() or reviewer.get("type") == "Bot" or
                login.casefold().endswith("[bot]") or not submitted_at):
            continue
        reviewed_at = datetime.fromisoformat(submitted_at.replace("Z", "+00:00"))
        if reviewed_at.tzinfo is None or reviewed_at.astimezone(timezone.utc) >= merged_at.astimezone(timezone.utc):
            continue
        key = login.casefold()
        reviewed_at = reviewed_at.astimezone(timezone.utc)
        previous = latest_reviews.get(key)
        if previous is None or reviewed_at > previous[0]:
            latest_reviews[key] = (reviewed_at, state, review.get("commit_id"))
        elif reviewed_at == previous[0]:
            latest_reviews[key] = (reviewed_at, "AMBIGUOUS", None)
    valid_review = any(
        state == "APPROVED" and commit == head_sha and reviewed_at < datetime.combine(start, time.min, timezone.utc)
        for reviewed_at, state, commit in latest_reviews.values()
    )
    if not valid_review:
        raise ValueError("No independent human approval of the final protocol commit before the evaluation window")

    content = fetch_json(
        f"repos/{REPOSITORY}/contents/{relative_path}?ref={merge_sha}")
    if content.get("encoding") != "base64" or not isinstance(content.get("content"), str):
        raise ValueError("Merged pull request does not contain a readable protocol file")
    try:
        merged_protocol = base64.b64decode(re.sub(r"\s+", "", content["content"]), validate=True)
    except ValueError as exc:
        raise ValueError("Invalid protocol content returned by GitHub") from exc
    if hashlib.sha256(merged_protocol).hexdigest() != expected_hash:
        raise ValueError("Local protocol bytes do not match the reviewed merged commit")
    comparison = fetch_json(
        f"repos/{REPOSITORY}/compare/{merge_sha}...main")
    if comparison.get("status") not in ("ahead", "identical"):
        raise ValueError("Reviewed protocol merge is no longer on the target branch")
    evaluation_code = protocol["evaluation_code"]
    code_files = {
        "scorer_sha256": ("work/model_lab/prospective_score.py", Path(prospective_score.__file__)),
        "gate_sha256": ("work/model_lab/prospective_preregistration.py", Path(__file__)),
    }
    for field, (path, local_file) in code_files.items():
        expected = evaluation_code[field]
        local_hash = hashlib.sha256(local_file.read_bytes()).hexdigest()
        if local_hash != expected:
            raise ValueError(f"Local evaluation code does not match frozen {field}")
        source = fetch_json(
            f"repos/{REPOSITORY}/contents/{path}?ref={evaluation_code['revision']}")
        if source.get("encoding") != "base64" or not isinstance(source.get("content"), str):
            raise ValueError(f"Frozen evaluation source is unavailable: {path}")
        try:
            source_bytes = base64.b64decode(re.sub(r"\s+", "", source["content"]), validate=True)
        except ValueError as exc:
            raise ValueError(f"Invalid evaluation source returned by GitHub: {path}") from exc
        if hashlib.sha256(source_bytes).hexdigest() != expected:
            raise ValueError(f"Remote evaluation code does not match frozen {field}")
    return {
        "protocol": protocol,
        "protocol_sha256": expected_hash,
        "pull_request": int(pull_number),
        "merged_commit": merge_sha,
        "merged_at": merged_at.astimezone(timezone.utc).isoformat(),
        "reviewed_before_window": True,
    }


def evaluate(score_report, verified):
    protocol = verified["protocol"]
    start, end = validate_protocol(protocol)
    category = protocol["category"]
    baseline_revision = protocol["baseline"]["revision"]
    candidate_id = protocol["candidate"]["model_id"]
    expected_candidate_code = protocol["candidate"]["code_sha256"]
    expected_scorer = protocol["evaluation_code"]["scorer_sha256"]
    in_window = lambda row: start <= date.fromisoformat(row["date"]) <= end
    scored = [row for row in score_report.get("scored", [])
              if row.get("type") == category and in_window(row)]
    excluded = [row for row in score_report.get("excluded", [])
                if row.get("type") == category and in_window(row) and
                row.get("reason") != "multiple same-category rounds on one day"]
    reasons = []
    round_ids = [row.get("round") for row in scored + excluded]
    if (any(not isinstance(round_id, str) or not round_id for round_id in round_ids) or
            len(set(round_ids)) != len(round_ids)):
        reasons.append("scored and excluded round identities are missing or duplicated")
    if score_report.get("model_id") != candidate_id:
        reasons.append("scorer candidate model does not match protocol")
    if score_report.get("scorer_sha256") != expected_scorer:
        reasons.append("score report was not produced by the frozen scorer")
    try:
        observed_value = score_report["official_observed_at"]
        if not isinstance(observed_value, str):
            raise ValueError("Invalid source observation time")
        observed_at = datetime.fromisoformat(observed_value.replace("Z", "+00:00"))
        window_closed = (observed_at.tzinfo is not None and
                         observed_at.astimezone(timezone.utc) >= datetime.combine(
                             end + timedelta(days=1), time.min, timezone.utc))
    except (AttributeError, KeyError, TypeError, ValueError):
        window_closed = False
    if not window_closed:
        reasons.append("official source observation does not establish that the full window has closed")
    if not scored:
        reasons.append("no paired outcomes in the preregistered window")
    if any(row.get("baseline_revision") != baseline_revision for row in scored):
        reasons.append("scored baseline revision does not match the frozen protocol")
    if any(row.get("candidate_code_sha256") != expected_candidate_code for row in scored):
        reasons.append("scored candidate code does not match the frozen protocol")
    total = len(scored) + len(excluded)
    pair_rate = len(scored) / total if total else 0.0
    thresholds = protocol["thresholds"]
    if len(scored) < thresholds["minimum_paired_rounds"]:
        reasons.append("insufficient paired rounds")
    if pair_rate < thresholds["minimum_pair_rate"]:
        reasons.append("paired-round rate below preregistered minimum")
    errors = [value for row in scored for value in (row.get("baseline_error"), row.get("challenger_error"))]
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
           for value in errors):
        reasons.append("invalid or missing paired errors")
        baseline_mae = candidate_mae = improvement = None
    elif not scored:
        baseline_mae = candidate_mae = improvement = None
    else:
        baseline_mae = statistics.mean(abs(row["baseline_error"]) for row in scored)
        candidate_mae = statistics.mean(abs(row["challenger_error"]) for row in scored)
    if baseline_mae is None or candidate_mae is None or baseline_mae <= 0:
        reasons.append("invalid or missing paired MAE metrics")
        improvement = None
    else:
        improvement = (baseline_mae - candidate_mae) / baseline_mae
        if improvement < thresholds["minimum_mae_improvement"]:
            reasons.append("candidate MAE improvement below preregistered minimum")
    valid_baseline_intervals = all(isinstance(row.get("baseline_in_range"), bool) for row in scored)
    valid_candidate_intervals = all(isinstance(row.get("challenger_in_range"), bool) for row in scored)
    baseline_coverage = (statistics.mean(row["baseline_in_range"] for row in scored)
                         if scored and valid_baseline_intervals else None)
    candidate_coverage = (statistics.mean(row["challenger_in_range"] for row in scored)
                          if scored and valid_candidate_intervals else None)
    if (baseline_coverage is None or candidate_coverage is None or
            candidate_coverage < baseline_coverage - thresholds["maximum_coverage_drop"]):
        reasons.append("challenger interval coverage missing or below preregistered minimum")
    return {
        "schema_version": 1,
        "evaluation_id": protocol["evaluation_id"],
        "category": category,
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "protocol_sha256": verified["protocol_sha256"],
        "protocol_pull_request": verified["pull_request"],
        "paired_rounds": len(scored),
        "eligible_rounds": total,
        "paired_round_rate": pair_rate,
        "baseline_mae": baseline_mae,
        "candidate_mae": candidate_mae,
        "relative_mae_improvement": improvement,
        "baseline_interval_coverage": baseline_coverage,
        "candidate_interval_coverage": candidate_coverage,
        "status": "eligible_for_independent_review" if not reasons else "blocked",
        "reasons": reasons,
        "promotion_status": "blocked",
        "limitations": [
            "GitHub review and merge timestamps are external anchors, not proof of scientific validity.",
            "Eligibility is descriptive and is not a statistical significance test or an automatic promotion.",
            "Production switching, monitoring, rollback, and independent human review remain separate requirements.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--pull-request", required=True)
    parser.add_argument("--score-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verified = verify_reviewed_protocol(args.protocol, args.pull_request)
    report = json.loads(args.score_report.read_text(encoding="utf-8"))
    result = evaluate(report, verified)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Protocol {result['evaluation_id']}: {result['status']}; promotion remains blocked.")


if __name__ == "__main__":
    main()
