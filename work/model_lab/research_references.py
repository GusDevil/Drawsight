"""Track selected primary research references without executing retrieved material."""

import argparse
import base64
import binascii
import fcntl
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from work.model_lab.walk_forward_draws import ROOT


REFERENCES = (
    {"id": "time_validation", "repo": "scikit-learn/scikit-learn",
     "path": "doc/modules/cross_validation.rst", "topic": "time-aware validation and irregular observations",
     "anchors": ["time series data", "fixed time intervals"]},
    {"id": "forecast_metrics", "repo": "scikit-learn/scikit-learn",
     "path": "doc/modules/model_evaluation.rst", "topic": "choosing evaluation metrics",
     "anchors": ["scoring function", "mean absolute error"]},
    {"id": "simulation_reproducibility", "repo": "numpy/numpy",
     "path": "doc/source/reference/random/compatibility.rst",
     "topic": "simulation seeds, generators and environment compatibility",
     "anchors": ["same seed", "same build"]},
    {"id": "failure_testing", "repo": "python/cpython", "path": "Doc/library/unittest.mock.rst",
     "topic": "isolated boundary and failure testing",
     "anchors": ["side_effect", "patch"]},
)


def github_json(endpoint):
    result = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True, timeout=30, check=False)
    if result.returncode:
        raise ValueError(f"GitHub API failed: {result.stderr.strip()[:400]}")
    return json.loads(result.stdout)


def inspect_reference(reference, get=github_json):
    repo, path = reference["repo"], reference["path"]
    metadata = get(f"repos/{repo}")
    if metadata.get("private") is not False or metadata.get("full_name", "").lower() != repo.lower():
        raise ValueError("Research references must come from the specified public repository")
    commits = get(f"repos/{repo}/commits?path={quote(path, safe='/')}&per_page=1")
    if not isinstance(commits, list) or not commits:
        raise ValueError("No source commit returned")
    commit = commits[0]["sha"]
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source commit")
    file = get(f"repos/{repo}/contents/{quote(path, safe='/')}?ref={commit}")
    if file.get("path") != path or file.get("encoding") != "base64" or file.get("type") != "file":
        raise ValueError("Unexpected GitHub file response")
    blob = file["sha"]
    content = base64.b64decode(file["content"], validate=False)
    if not re.fullmatch(r"[0-9a-f]{40}", blob) or hashlib.sha1(
        b"blob " + str(len(content)).encode("ascii") + b"\0" + content
    ).hexdigest() != blob:
        raise ValueError("Git blob hash mismatch")
    text = content.decode("utf-8").lower()
    return {
        "commit": commit, "blob_sha1": blob, "content_sha256": hashlib.sha256(content).hexdigest(),
        "url": f"https://github.com/{repo}/blob/{commit}/{path}",
        "anchors_found": {anchor: anchor.lower() in text for anchor in reference["anchors"]},
    }


def validate_references(references):
    seen = set()
    for ref in references:
        if (not isinstance(ref, dict) or set(ref) != {"id", "repo", "path", "topic", "anchors"}
                or not isinstance(ref["id"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", ref["id"])
                or not isinstance(ref["repo"], str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", ref["repo"])
                or not isinstance(ref["path"], str) or not ref["path"] or ref["path"].startswith("/")
                or any(part in ("", ".", "..") for part in ref["path"].split("/"))
                or any(ord(char) < 32 for char in ref["path"])
                or not isinstance(ref["topic"], str) or not ref["topic"].strip()
                or not isinstance(ref["anchors"], list) or not ref["anchors"]
                or any(not isinstance(anchor, str) or not anchor.strip() for anchor in ref["anchors"])):
            raise ValueError(f"Invalid research reference: {ref!r}")
        if ref["id"] in seen:
            raise ValueError(f"Duplicate research reference ID: {ref['id']}")
        seen.add(ref["id"])
    return references


def discover(query, get=github_json):
    """Find public repository leads; search results are not validated evidence."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Discovery query must not be empty")
    results, page, total, provider_incomplete = [], 1, None, False
    while total is None or len(results) < min(total, 1000):
        response = get(f"search/repositories?q={quote(query + ' is:public', safe='')}&per_page=100&page={page}")
        total, items = response["total_count"], response["items"]
        provider_incomplete = provider_incomplete or response.get("incomplete_results", False)
        if not isinstance(total, int) or not isinstance(items, list):
            raise ValueError("Invalid public repository search response")
        if not items:
            break
        for item in items:
            if item.get("private") is not False:
                raise ValueError("Search returned a non-public repository")
            results.append({key: item[key] for key in ("full_name", "html_url", "description", "stargazers_count")})
        page += 1
    return {
        "query": query, "total_count": total, "results": results,
        "provider_cap_reached": total > len(results) and len(results) >= 1000,
        "incomplete": provider_incomplete or total > len(results),
        "note": "Search results are unverified leads, not evidence; GitHub limits search retrieval to 1,000 matches.",
    }


def check_references(previous, get=github_json, references=None):
    checked_at = datetime.now(timezone.utc).isoformat()
    results, state = [], dict(previous)
    for ref in validate_references(references if references is not None else REFERENCES):
        old = previous.get(ref["id"])
        if old is not None and (old.get("repo"), old.get("path")) != (ref["repo"], ref["path"]):
            old = None
        try:
            data = inspect_reference(ref, get)
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, binascii.Error) as exc:
            results.append({
                "id": ref["id"], "topic": ref["topic"], "status": "unavailable",
                "error": f"{type(exc).__name__}: {exc}",
                "last_successful_at": old.get("last_successful_at") if old else None,
            })
            continue
        status = "baseline" if old is None else (
            "unchanged" if old["content_sha256"] == data["content_sha256"] else "changed"
        )
        results.append({"id": ref["id"], "topic": ref["topic"], "status": status, **data})
        state[ref["id"]] = {
            "content_sha256": data["content_sha256"], "commit": data["commit"],
            "last_successful_at": checked_at, "repo": ref["repo"], "path": ref["path"],
        }
    return {
        "checked_at": checked_at, "sources": results,
        "coverage_gaps": [
            "Selected references are not exhaustive research in analytics, statistics or engineering.",
            "Anchor matching detects text changes, not scientific validity or a verified policy claim.",
            "Fetched content is untrusted data and is never executed or applied to models automatically.",
        ],
    }, state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "work/model_lab/research_sources")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, help="JSON array of additional public GitHub file references")
    parser.add_argument("--discover", action="append", default=[], metavar="QUERY",
                        help="search for public repository leads; repeat for any number of queries")
    args = parser.parse_args()
    references = list(REFERENCES)
    if args.catalog:
        extra = json.loads(args.catalog.read_text(encoding="utf-8"))
        if not isinstance(extra, list):
            parser.error("--catalog must contain a JSON array")
        references.extend(extra)
    validate_references(references)
    args.state_dir.mkdir(parents=True, exist_ok=True)
    state_path = args.state_dir / "last_successful.json"
    with (args.state_dir / ".lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        if not isinstance(previous, dict):
            raise ValueError("Research reference state must be an object")
        report, state = check_references(previous, references=references)
        if state != previous:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.state_dir, delete=False) as handle:
                json.dump(state, handle, indent=2)
                handle.write("\n")
                temporary = Path(handle.name)
            temporary.replace(state_path)
    report["discovery"] = []
    for query in args.discover:
        try:
            report["discovery"].append(discover(query))
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
            report["discovery"].append({"query": query, "status": "unavailable",
                                        "error": f"{type(exc).__name__}: {exc}"})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({row["id"]: row["status"] for row in report["sources"]}, indent=2))
    if any(row["status"] == "unavailable" or not all(row["anchors_found"].values())
           for row in report["sources"]) or any(
               row.get("status") == "unavailable" or row.get("incomplete", False) for row in report["discovery"]
           ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
